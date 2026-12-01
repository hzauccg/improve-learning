#!/usr/bin/env python3
"""macOS user service, additive database init, online backup, media verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import sqlite3
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get('MATH_DATA_DIR',str(Path.home()/'learning-data'))).expanduser()
MEDIA=Path(os.environ.get('MATH_MEDIA_DIR',str(DATA/'media/pythagorean'))).expanduser()
LABEL='local.improve-learning'
PORT=int(os.environ.get('MATH_PORT','8088'))

def media_check():
    manifest=json.loads((ROOT/'docs/初中数学/lessons/pythagorean/data/video-manifest.json').read_text())
    bad=[]
    for id,clip in manifest['clips'].items():
        path=MEDIA/Path(clip['file']).name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=clip['sha256']:
            bad.append(id)
    if bad: raise SystemExit('Missing or mismatched media: '+', '.join(bad))
    print('Verified all 24 external videos')

def cpp_check():
    sys.path.insert(0,str(ROOT))
    from mathsite.cpp_content import BOOKS
    from mathsite.cpp_runner import evaluate
    folder=Path(os.environ.get('CPP_BOOK_DIR',str(DATA/'books/cpp')))
    for book in BOOKS:
        path=folder/book['file']
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=book['sha256']:
            raise SystemExit('Missing or mismatched CCF textbook: '+book['file'])
    result=evaluate('#include <iostream>\nint main(){std::cout << 42;}')
    if result.get('status')!='ok' or result.get('stdout')!='42':
        raise SystemExit('C++ sandbox preflight failed: '+json.dumps(result))
    print('Verified 3 external CCF textbooks and sandboxed C++17 compilation/run')
    from mathsite.cpp_lessons import COURSE
    if len(COURSE['sections'])!=133 or len(COURSE['clips'])!=133:
        raise SystemExit('Expected complete 133-section C++ video course')
    media=Path(os.environ.get('CPP_MEDIA_DIR',str(DATA/'media/cpp')))
    for id,clip in COURSE['clips'].items():
        path=media/clip['file']
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=clip['sha256']:
            raise SystemExit('Missing or mismatched C++ video: '+id)
    print('Verified all 133 external C++ videos')


def backup():
    path=DATA/'learning.sqlite3'
    if not path.exists(): return
    target=DATA/'backups'/('learning-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3')
    target.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as source, sqlite3.connect(target) as dest:
        source.backup(dest)
    target.chmod(0o600)
    print('Database backup:',target)

def install():
    media_check()
    cpp_check()
    DATA.mkdir(parents=True,exist_ok=True);DATA.chmod(0o700)
    (DATA/'logs').mkdir(exist_ok=True)
    backup()
    # Creating the application performs additive, versioned schema migrations.
    sys.path.insert(0,str(ROOT))
    os.environ['MATH_DATA_DIR']=str(DATA)
    os.environ['MATH_MEDIA_DIR']=str(MEDIA)
    from mathsite import create_app
    create_app()
    plist=Path.home()/'Library/LaunchAgents'/f'{LABEL}.plist'
    plist.parent.mkdir(parents=True,exist_ok=True)
    values={'Label':LABEL,'ProgramArguments':[sys.executable,'-m','mathsite.server'],
        'WorkingDirectory':str(ROOT),'RunAtLoad':True,'KeepAlive':True,'ThrottleInterval':10,
        'EnvironmentVariables':{'MATH_DATA_DIR':str(DATA),'MATH_MEDIA_DIR':str(MEDIA),'MATH_PORT':str(PORT),'MATH_HOST':'0.0.0.0','PYTHONUNBUFFERED':'1'},
        'StandardOutPath':str(DATA/'logs/server.log'),'StandardErrorPath':str(DATA/'logs/error.log')}
    if os.environ.get('MATH_HTTPS')=='1': values['EnvironmentVariables']['MATH_HTTPS']='1'
    for name in ('MATH_AI_MODEL','MATH_AI_TRANSCRIBE_MODEL','MATH_OPENAI_KEY_FILE','CPP_BOOK_DIR','CPP_MEDIA_DIR'):
        if os.environ.get(name): values['EnvironmentVariables'][name]=os.environ[name]
    domain=f'gui/{os.getuid()}'
    subprocess.run(['launchctl','print',domain],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    previous=plistlib.loads(plist.read_bytes()) if plist.exists() else None
    target=f'{domain}/{LABEL}'
    loaded=subprocess.run(['launchctl','print',target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    plist.write_bytes(plistlib.dumps(values))
    if loaded and previous==values:
        # Ordinary code updates keep the same service definition. Restart in place;
        # bootout followed immediately by bootstrap races launchd's asynchronous teardown.
        subprocess.run(['launchctl','kickstart','-k',target],check=True)
    else:
        if loaded:
            subprocess.run(['launchctl','bootout',target],check=True)
        for attempt in range(15):
            result=subprocess.run(['launchctl','bootstrap',domain,str(plist)],capture_output=True,text=True)
            if result.returncode==0: break
            if attempt==14:
                raise SystemExit('Service registration failed: '+result.stderr)
            time.sleep(1)
    for _ in range(30):
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/healthz',timeout=2) as response:
                if json.load(response)['status']=='ok':
                    print(f'Ready: http://train.local:{PORT}');return
        except Exception:
            time.sleep(1)
    raise SystemExit('Health check failed; inspect '+str(DATA/'logs/error.log'))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['install','backup','check-media']);args=parser.parse_args()
    {'install':install,'backup':backup,'check-media':media_check}[args.action]()
