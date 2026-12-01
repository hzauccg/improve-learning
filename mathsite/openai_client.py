"""Small Responses API transport. Secrets never enter prompts, SQLite or logs."""
import json
import os
from pathlib import Path
import re
import secrets
import socket
import urllib.error
import urllib.request


class AIError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def api_key(environ=None, path=None):
    env = os.environ if environ is None else environ
    if env.get('OPENAI_API_KEY', '').strip():
        return env['OPENAI_API_KEY'].strip()
    profile = Path(path or env.get('MATH_OPENAI_KEY_FILE', '~/.zshrc')).expanduser()
    try:
        lines = profile.read_text().splitlines()
    except (OSError, UnicodeError):
        return ''
    # Read a literal assignment only: never execute/source a user's shell profile.
    pattern = r'''\s*(?:export\s+)?OPENAI_API_KEY\s*=\s*(?:'([^']*)'|"([^"$`\\]*)"|([^\s;'"$`\\]+))\s*;?\s*(?:#.*)?'''
    key = ''
    for line in lines:
        match = re.fullmatch(pattern, line)
        if match:
            key = next((v for v in match.groups() if v is not None), '').strip()
    return key


def transcribe_audio(audio, extension, model='gpt-transcribe', timeout=45):
    """Transcribe an in-memory recording; never send lesson content or credentials as audio metadata."""
    key = api_key()
    if not key:
        raise AIError('not_configured')
    if extension not in ('webm', 'mp4', 'wav', 'mp3', 'ogg', 'flac'):
        raise AIError('invalid_audio')
    boundary = 'learning-audio-' + secrets.token_hex(24)
    fields = {'model': model, 'prompt': '学生用中文提问，可能夹杂数学符号、英文字母和 C++ 编程术语。'}
    parts = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="question.{extension}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(),
        audio, f'\r\n--{boundary}--\r\n'.encode()])
    req = urllib.request.Request('https://api.openai.com/v1/audio/transcriptions', data=b''.join(parts),
        headers={'Authorization': 'Bearer '+key, 'Content-Type': 'multipart/form-data; boundary='+boundary}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        raise AIError({400:'invalid_audio',401:'authentication',403:'authentication',429:'rate_limit'}.get(error.code,'upstream')) from None
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
        raise AIError('connection') from None
    except (ValueError, TypeError):
        raise AIError('invalid_response') from None
    text = data.get('text') if isinstance(data, dict) else None
    if not isinstance(text, str):
        raise AIError('invalid_response')
    text = text.strip()
    if not text:
        raise AIError('empty_audio')
    if len(text) > 4000:
        raise AIError('too_long')
    return text


def structured_response(model, instructions, messages, schema, name='math_tutor', timeout=35):
    key = api_key()
    if not key:
        raise AIError('not_configured')
    payload = {'model': model, 'instructions': instructions, 'input': messages,
               'store': False, 'max_output_tokens': 2400,
               'text': {'format': {'type': 'json_schema', 'name': name, 'strict': True, 'schema': schema}}}
    if model.startswith('gpt-5.4'):
        payload['reasoning']={'effort':'low'}
    body = json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request('https://api.openai.com/v1/responses', data=body,
        headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        # Do not expose upstream bodies (which can echo input or account details).
        raise AIError({401:'authentication',403:'authentication',429:'rate_limit'}.get(error.code,'upstream')) from None
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
        raise AIError('connection') from None
    except (ValueError, TypeError):
        raise AIError('invalid_response') from None
    if data.get('status') != 'completed':
        raise AIError('incomplete')
    pieces = [part for item in data.get('output',[]) if item.get('type')=='message' for part in item.get('content',[])]
    if any(p.get('type')=='refusal' for p in pieces):
        raise AIError('refused')
    try:
        result = json.loads(''.join(p.get('text','') for p in pieces if p.get('type')=='output_text'))
        if not isinstance(result,dict): raise ValueError()
    except (ValueError,TypeError):
        raise AIError('invalid_response') from None
    return result, {'response_id':data.get('id'), 'model':data.get('model',model), 'usage':data.get('usage',{})}
