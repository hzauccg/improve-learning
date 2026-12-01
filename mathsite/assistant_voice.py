"""Authenticated, bounded speech input. Only confirmed chat messages become learning evidence."""
import os
import time

from flask import Blueprint, current_app, g, jsonify, request

from . import openai_client
from .db import get_db

bp = Blueprint('assistant_voice', __name__, url_prefix='/ai')
MAX_AUDIO = 4 * 1024 * 1024
SCHEMA = '''
CREATE TABLE IF NOT EXISTS ai_voice_attempts (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 started_at REAL NOT NULL, finished INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ai_voice_owner ON ai_voice_attempts(user_id, started_at);
'''
ERRORS = {
    'not_configured': '语音转写尚未配置，请先使用键盘听写或文字输入。',
    'authentication': '语音服务配置需要管理员检查，请先使用文字输入。',
    'rate_limit': '语音服务暂时繁忙，请稍后重试。',
    'connection': '语音转写连接中断，请重试或使用键盘听写。',
    'invalid_audio': '无法读取这段录音，请使用 M4A、MP4、WAV、MP3、WebM、OGG 或 FLAC 文件。',
    'empty_audio': '没有识别到说话内容，请靠近麦克风重新录音。',
    'too_long': '转写文字超过 4000 字，请将问题分成较短的录音。',
}


def init_app(app):
    app.config.setdefault('AI_TRANSCRIBE_MODEL', os.environ.get('MATH_AI_TRANSCRIBE_MODEL', 'gpt-transcribe'))
    app.register_blueprint(bp)


def audio_format(data):
    # Do not trust a client-supplied MIME or filename, and never execute/decode uploads locally.
    if data.startswith(b'\x1aE\xdf\xa3'): return 'webm'
    if data[4:8] == b'ftyp': return 'mp4'
    if data.startswith(b'RIFF') and data[8:12] == b'WAVE': return 'wav'
    if data.startswith(b'OggS'): return 'ogg'
    if data.startswith(b'fLaC'): return 'flac'
    if data.startswith(b'ID3') or (len(data) > 1 and data[0] == 255 and data[1] & 224 == 224): return 'mp3'
    return None


@bp.errorhandler(413)
def too_large(_):
    return jsonify(error='录音过大，请选择不超过 4 MB 的短录音。'), 413


@bp.post('/transcriptions')
def transcribe():
    from .assistant import resolve_context
    if not g.user:
        return jsonify(error='请先登录，再使用语音输入。'), 401
    resolve_context(request.form.get('context'))
    upload = request.files.get('audio')
    if upload is None:
        return jsonify(error='请选择录音文件。'), 400
    data = upload.read(MAX_AUDIO + 1)
    if len(data) > MAX_AUDIO:
        return too_large(None)
    extension = audio_format(data)
    if not extension or len(data) < 32:
        return jsonify(error=ERRORS['invalid_audio']), 400
    now = time.time()
    with get_db() as db:
        # Atomic across workers. Completed counters expire after one day; no audio/text is stored here.
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM ai_voice_attempts WHERE started_at<?', (now-86400,))
        counts = db.execute('''SELECT COUNT(*) AS daily, SUM(started_at>?) AS recent,
            SUM(finished=0 AND started_at>?) AS active FROM ai_voice_attempts WHERE user_id=?''',
            (now-300, now-90, g.user['id'])).fetchone()
        active = db.execute('SELECT COUNT(*) FROM ai_voice_attempts WHERE finished=0 AND started_at>?', (now-90,)).fetchone()[0]
        if counts['daily'] >= 60 or (counts['recent'] or 0) >= 10 or counts['active'] or active >= 2:
            return jsonify(error='语音转写请求较多，请稍后再试。你仍可使用文字输入。'), 429
        attempt = db.execute('INSERT INTO ai_voice_attempts(user_id,started_at) VALUES(?,?)', (g.user['id'], now)).lastrowid
    try:
        text = openai_client.transcribe_audio(data, extension, model=current_app.config['AI_TRANSCRIBE_MODEL'])
        return jsonify(text=text)
    except openai_client.AIError as error:
        return jsonify(error=ERRORS.get(error.code, '语音转写暂未完成，请重试或使用键盘听写。')), 502
    finally:
        with db:
            db.execute('UPDATE ai_voice_attempts SET finished=1 WHERE id=?', (attempt,))
