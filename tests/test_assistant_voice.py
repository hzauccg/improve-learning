import io
import json
import time
import urllib.error
from email.parser import BytesParser
from email.policy import default

import pytest

from mathsite import openai_client
from mathsite.assistant_voice import MAX_AUDIO
from test_site import app, csrf, register, db, start
from test_assistant import config, open_chat, send, provider

WAV = b'RIFF' + b'\0'*4 + b'WAVEfmt ' + b'\0'*40


def upload(c, token, audio=WAV, **extra):
    return c.post('/ai/transcriptions', data={
        'csrf': csrf(c), 'context': token, 'audio': (io.BytesIO(audio), 'private-name.wav'), **extra})


@pytest.fixture
def transcriber(monkeypatch):
    calls = []
    def fake(audio, extension, **kwargs):
        calls.append((audio, extension, kwargs))
        return '我不理解斜边为什么是 c。'
    monkeypatch.setattr(openai_client, 'transcribe_audio', fake)
    return calls


def test_voice_requires_login_csrf_and_owned_context(app, transcriber):
    c = app.test_client()
    assert upload(c, 'invalid').status_code == 401
    register(c)
    token = config(c, '/learn/s03')['token']
    assert upload(c, token, csrf='wrong').status_code == 400
    assert upload(c, token+'forged').status_code == 400
    other = app.test_client();register(other, 'other_voice_student')
    assert upload(other, token).status_code == 404
    assert not transcriber


def test_transcript_is_not_learning_evidence_until_confirmed(app, transcriber, provider):
    c = app.test_client();register(c);sid = start(c)
    path = '/practice/'+sid;token = config(c, path)['token']
    response = upload(c, token)
    assert response.status_code == 200
    assert response.json['text'].startswith('我不理解')
    with db(app) as con:
        assert con.execute('SELECT COUNT(*) FROM ai_messages').fetchone()[0] == 0
        assert con.execute('SELECT finished FROM ai_voice_attempts').fetchone()[0] == 1
    chat = open_chat(c, path)
    assert send(c, chat, message=response.json['text']).status_code == 202
    assert '当前服务器模式：practice' in provider[0]['instructions']
    with db(app) as con:
        row = con.execute("SELECT content FROM ai_messages WHERE role='user'").fetchone()
        assert row['content'] == response.json['text']


def test_audio_limits_and_formats(app, transcriber):
    c = app.test_client();register(c);token = config(c, '/learn/s03')['token']
    for audio, status in [(b'',400),(b'<html>'+b'x'*80,400),(WAV+b'x'*MAX_AUDIO,413),(b'x'*(7*1024*1024),413)]:
        response = upload(c, token, audio)
        assert response.status_code == status
        assert response.is_json
    assert not transcriber
    for header, extension in [(WAV,'wav'),(b'\0\0\0\x20ftypM4A ','mp4'),(b'\x1aE\xdf\xa3','webm'),(b'OggS','ogg'),(b'ID3','mp3'),(b'fLaC','flac')]:
        assert upload(c, token, header+b'x'*40).status_code == 200
        assert transcriber[-1][1] == extension


def test_rate_limits_and_failed_attempt_release(app, transcriber, monkeypatch):
    c = app.test_client();register(c);token = config(c, '/learn/s03')['token']
    original = openai_client.transcribe_audio
    def fail(*args, **kwargs):raise openai_client.AIError('connection')
    monkeypatch.setattr(openai_client, 'transcribe_audio', fail)
    assert upload(c, token).status_code == 502
    monkeypatch.setattr(openai_client, 'transcribe_audio', original)
    with db(app) as con:
        uid = con.execute('SELECT id FROM users').fetchone()[0]
        assert con.execute('SELECT finished FROM ai_voice_attempts').fetchone()[0] == 1
        con.execute('INSERT INTO ai_voice_attempts(user_id,started_at) VALUES(?,?)',(uid,time.time()))
    assert upload(c, token).status_code == 429
    with db(app) as con:
        con.execute('UPDATE ai_voice_attempts SET started_at=?',(time.time()-100,))
    assert upload(c, token).status_code == 200  # expired worker lease releases capacity
    for _ in range(7):assert upload(c, token).status_code == 200
    assert upload(c, token).status_code == 429


def test_transcription_transport_only_sends_audio_and_generic_context(monkeypatch):
    monkeypatch.setattr(openai_client, 'api_key', lambda:'test-secret')
    def fake(req, timeout):
        assert req.full_url == 'https://api.openai.com/v1/audio/transcriptions'
        parsed = BytesParser(policy=default).parsebytes(('Content-Type: '+req.get_header('Content-type')+'\r\n\r\n').encode()+req.data)
        parts = {p.get_param('name',header='content-disposition'):p for p in parsed.iter_parts()}
        assert set(parts) == {'model','prompt','file'}
        assert parts['file'].get_payload(decode=True) == WAV
        assert parts['file'].get_filename() == 'question.wav'
        assert parts['model'].get_payload(decode=True) == b'gpt-transcribe'
        assert b'test-secret' not in req.data
        return io.BytesIO(json.dumps({'text':' 勾股定理 '}).encode())
    monkeypatch.setattr(openai_client.urllib.request, 'urlopen', fake)
    assert openai_client.transcribe_audio(WAV,'wav') == '勾股定理'


@pytest.mark.parametrize('payload,code', [({},'invalid_response'),([], 'invalid_response'),({'text':''},'empty_audio'),({'text':'x'*4001},'too_long')])
def test_invalid_transcription_results(monkeypatch, payload, code):
    monkeypatch.setattr(openai_client, 'api_key', lambda:'test-secret')
    monkeypatch.setattr(openai_client.urllib.request, 'urlopen', lambda *a,**k:io.BytesIO(json.dumps(payload).encode()))
    with pytest.raises(openai_client.AIError) as error:openai_client.transcribe_audio(WAV,'wav')
    assert error.value.code == code


def test_upstream_error_does_not_expose_details(monkeypatch):
    monkeypatch.setattr(openai_client, 'api_key', lambda:'test-secret')
    def fail(*a, **kw):raise urllib.error.HTTPError('url',401,'secret upstream body',{},None)
    monkeypatch.setattr(openai_client.urllib.request, 'urlopen', fail)
    with pytest.raises(openai_client.AIError) as error:openai_client.transcribe_audio(WAV,'wav')
    assert str(error.value) == 'authentication'
