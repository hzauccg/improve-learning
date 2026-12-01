"""Bounded macOS Seatbelt runner. Never falls back to unsandboxed execution."""
import json
import os
from pathlib import Path
import platform
import re
import selectors
import signal
import subprocess
import sys
import tempfile
import time
import psutil

TOOLCHAIN=Path('/Library/Developer/CommandLineTools')
HELPER=Path(__file__).with_name('cpp_limits.py')
MAX_OUTPUT=65536

def available():
    return platform.system()=='Darwin' and Path('/usr/bin/sandbox-exec').is_file() and (TOOLCHAIN/'usr/bin/clang++').is_file()

def profile(folder,compile=False):
    def q(value): return json.dumps(str(value))
    reads=['/System/Library','/System/Volumes/Preboot/Cryptexes/OS','/usr/lib',folder]
    if compile: reads.append(str(TOOLCHAIN))
    return '\n'.join(['(version 1)','(deny default)',
        '(allow file-read-metadata)',
        '(allow file-read* (literal "/") (literal "/dev/null") (literal "/dev/urandom") '+ ' '.join('(subpath '+q(p)+')' for p in reads)+')',
        '(allow file-write* (subpath '+q(folder if compile else Path(folder)/'scratch')+') (literal "/dev/null"))',
        '(allow file-map-executable)','(allow sysctl-read)',
        '(allow process-exec '+ ('(subpath '+q(TOOLCHAIN/'usr/bin')+')' if compile else '(literal '+q(Path(folder)/'program')+')')+')',
        '(allow process-fork)' if compile else '',
        '(allow process-info* (target self))',
        '(allow mach-lookup (global-name "com.apple.system.logger"))' if compile else ''])

def bounded(command,folder,input_text='',wall=3,memory=256):
    # Limits are installed in a fresh trusted helper, not preexec_fn in Flask threads.
    env={'PATH':'/usr/bin:/bin','HOME':str(folder),'TMPDIR':str(folder),'LANG':'en_US.UTF-8'}
    proc=subprocess.Popen([sys.executable,str(HELPER),str(15 if wall>5 else 2),*command],cwd=folder,env=env,
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,close_fds=True)
    output=[bytearray(),bytearray()];status='ok';start=time.monotonic();sel=selectors.DefaultSelector()
    # stdin is bounded to 16 KB and written nonblockingly alongside output.
    pending=memoryview(input_text.encode());os.set_blocking(proc.stdin.fileno(),False)
    if pending: sel.register(proc.stdin,selectors.EVENT_WRITE,2)
    else:proc.stdin.close()
    for index,stream in enumerate((proc.stdout,proc.stderr)):
        os.set_blocking(stream.fileno(),False);sel.register(stream,selectors.EVENT_READ,index)
    try:
        while sel.get_map():
            if time.monotonic()-start>wall:status='timeout';break
            try:
                parent=psutil.Process(proc.pid);members=[parent,*parent.children(recursive=True)]
                if sum(p.memory_info().rss for p in members if p.is_running())>memory*1024**2:status='memory_limit';break
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
            files=list(Path(folder).rglob('*'));disk_bytes=0
            for path in files:
                try:disk_bytes+=path.lstat().st_size
                except FileNotFoundError:pass
            if len(files)>128 or disk_bytes>32*1024*1024:
                status='file_limit';break
            for key,_ in sel.select(.04):
                if key.data==2:
                    try:pending=pending[os.write(key.fd,pending):]
                    except BrokenPipeError:pending=memoryview(b'')
                    if not pending:sel.unregister(key.fileobj);key.fileobj.close()
                else:
                    try:chunk=os.read(key.fd,8192)
                    except BlockingIOError:continue
                    if not chunk:sel.unregister(key.fileobj)
                    else:
                        output[key.data].extend(chunk)
                        if sum(map(len,output))>MAX_OUTPUT:status='output_limit';break
            if status!='ok':break
    finally:
        if proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        proc.wait();sel.close()
        for stream in (proc.stdin,proc.stdout,proc.stderr):stream.close()
    if status=='ok' and proc.returncode:status='timeout' if proc.returncode==-signal.SIGXCPU else 'runtime_error'
    return dict(status=status,stdout=bytes(output[0][:MAX_OUTPUT]).decode(errors='replace'),stderr=bytes(output[1][:MAX_OUTPUT]).decode(errors='replace'),exit_code=proc.returncode,ms=round((time.monotonic()-start)*1000))

def output_matches(actual,case):
    if case.get('layout'):
        # ASCII diagrams encode meaning in column positions. Ignore only trailing
        # padding/newlines, not leading spaces or the spaces between columns.
        def lines(text):return [line.rstrip() for line in text.replace('\r\n','\n').rstrip('\n').split('\n')]
        return lines(actual)==lines(case['output'])
    if not case.get('numeric'):return actual.split()==case['output'].split()
    import math
    try:
        given=[float(n) for n in actual.split()];expected=[float(n) for n in case['output'].split()]
        return len(given)==len(expected) and all(math.isfinite(a) and math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-6) for a,b in zip(given,expected))
    except (ValueError,OverflowError):return False

def evaluate(code,stdin='',cases=None,*,input_files=None,capture_files=False):
    if not available():return {'status':'unavailable','message':'编译隔离环境不可用，请联系管理员。代码已保存。'}
    with tempfile.TemporaryDirectory(prefix='learning-cpp-',dir='/private/tmp') as raw:
        folder=Path(raw).resolve();(folder/'scratch').mkdir();(folder/'main.cpp').write_text(code)
        (folder/'compile.sb').write_text(profile(folder,True));(folder/'run.sb').write_text(profile(folder))
        compile=bounded(['/usr/bin/sandbox-exec','-f',str(folder/'compile.sb'),str(TOOLCHAIN/'usr/bin/clang++'),
            '-std=c++17','-O1','-Wall','-Wextra','-fno-color-diagnostics','-ferror-limit=8','-isysroot',str(TOOLCHAIN/'SDKs/MacOSX.sdk'),'main.cpp','-o','program'],folder,wall=15,memory=768)
        diagnostics=[dict(line=int(m[0]),column=int(m[1]),level=m[2],message=m[3]) for m in re.findall(r'main\.cpp:(\d+):(\d+): (warning|error|fatal error): (.*)',compile['stderr'])]
        if compile['status']!='ok':
            return dict(status='compile_error' if diagnostics else 'compile_failure',compile=compile,diagnostics=diagnostics)
        command=['/usr/bin/sandbox-exec','-f',str(folder/'run.sb'),str(folder/'program')]
        if cases is None:
            for name,content in (input_files or {}).items():
                if not name or Path(name).name!=name or name in ('.','..'):
                    raise ValueError('Example input file must have a simple filename')
                (folder/'scratch'/name).write_text(content)
            result=dict(bounded(command,folder/'scratch',stdin),compile=compile,diagnostics=diagnostics)
            if capture_files:
                import stat
                remaining=MAX_OUTPUT;files={}
                for path in sorted((folder/'scratch').iterdir()):
                    if not stat.S_ISREG(path.lstat().st_mode):continue
                    if remaining<=0 or len(files)>=20:break
                    with path.open('rb') as file:data=file.read(remaining)
                    remaining-=len(data)
                    files[path.name]=data.decode(errors='replace')
                result['files']=files
            return result
        results=[]
        for i,case in enumerate(cases):
            import shutil
            shutil.rmtree(folder/'scratch');(folder/'scratch').mkdir()
            result=bounded(command,folder/'scratch',case['input'])
            passed=result['status']=='ok' and output_matches(result['stdout'],case)
            results.append(dict(index=i+1,label=case['label'],passed=passed,status=result['status'] if result['status']!='ok' else ('passed' if passed else 'wrong_answer'),ms=result['ms']))
        return dict(status='passed' if all(r['passed'] for r in results) else 'failed',tests=results,passed=sum(r['passed'] for r in results),total=len(results),compile=compile,diagnostics=diagnostics)
