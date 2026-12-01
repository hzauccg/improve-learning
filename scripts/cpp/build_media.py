"""Cached OpenAI narration + deterministic animated MP4 production, outside Git."""
import concurrent.futures,hashlib,json,os,subprocess,sys,tempfile,time,urllib.request,urllib.error,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
from mathsite.openai_client import api_key
from api_errors import CreditBalanceError,check_credit
from mathsite.cpp_content import BOOKS
WORK=ROOT/'var/cpp-course';OUT=WORK/'sections';AUDIO=WORK/'audio';JOBS=WORK/'jobs';MEDIA=ROOT/'var/media/cpp'
for p in (AUDIO,JOBS,MEDIA):p.mkdir(parents=True,exist_ok=True)
SETTINGS=dict(model='gpt-4o-mini-tts',voice='marin',response_format='wav',instructions='请用自然清晰的标准普通话，作为耐心的C++编程老师，准确逐字朗读，不增加开场、不改写、不回答问题。语速适中，关键条件略放慢。代码中的标识符读清楚，C++读作C加加。不要背景音乐。')
RENDER=Path('/private/tmp/cpp-video-render')
CODE_RENDER=Path('/private/tmp/cpp-code-video-render')
TIMELINE_VERSION='actual-pcm-frames-v2'
def signature_for(path,raw=None):
    raw=path.read_bytes() if raw is None else raw
    code_mode=json.loads(raw).get('presentation')=='code-walkthrough-v1'
    renderer='render-code-video.swift' if code_mode else 'render-video.swift'
    version='spoken-code-frames-v1' if code_mode else TIMELINE_VERSION
    return hashlib.sha256(raw+(ROOT/'scripts/cpp'/renderer).read_bytes()+json.dumps(SETTINGS).encode()+version.encode()).hexdigest()
def read_audio(path):
    with wave.open(str(path)) as w:
        shape=(w.getnchannels(),w.getsampwidth(),w.getframerate())
        data=w.readframes(w.getnframes())
    # Speech WAV responses may use a streaming sentinel in the RIFF/data length.
    # Derive duration from actual decoded PCM bytes, never that placeholder header.
    duration=len(data)/(shape[0]*shape[1]*shape[2])
    if not duration>0:raise ValueError('Empty audio')
    return shape,data,duration
def speech(text):
    body=json.dumps(dict(SETTINGS,input=text),ensure_ascii=False).encode();sig=hashlib.sha256(body).hexdigest();path=AUDIO/(sig+'.wav')
    if path.exists():
        try:
            with wave.open(str(path)) as w:assert w.getnframes()>0
            return path
        except Exception:path.unlink()
    for attempt in range(4):
        try:
            req=urllib.request.Request('https://api.openai.com/v1/audio/speech',data=body,headers={'Authorization':'Bearer '+api_key(path='~/.bash_profile'),'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=240) as r:data=r.read()
            tmp=path.with_suffix('.tmp');tmp.write_bytes(data)
            with wave.open(str(tmp)) as w:assert w.getnframes()>0
            tmp.replace(path);return path
        except urllib.error.HTTPError as e:
            try:error=json.load(e).get('error',{})
            except (ValueError,AttributeError):error={}
            check_credit(error)
            if attempt==3 or e.code in (400,401,403):raise RuntimeError('Speech HTTP '+str(e.code)+' '+str(error.get('code','upstream'))) from None
            time.sleep(2**attempt)
        except Exception as e:
            if attempt==3:raise RuntimeError('speech '+type(e).__name__) from None
            time.sleep(2**attempt)
def prepare(id):
    path=OUT/(id+'.json');marker=OUT/(id+'.review.json')
    for _ in range(720):
        if path.exists() and marker.exists():
            raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();review=json.loads(marker.read_text())
            if review.get('approved') and review['sha256']==digest:break
        time.sleep(5)
    else:raise RuntimeError(id+' missing approved script')
    lesson=json.loads(raw);signature=signature_for(path,raw)
    filename=id+'-'+signature[:12]+'.mp4';cache=JOBS/(id+'.media.json')
    if cache.exists():
        old=json.loads(cache.read_text())
        if old.get('signature')==signature and (MEDIA/filename).exists():return old
    timings=[];chunks=[];params=None;position=0
    code_mode=lesson.get('presentation')=='code-walkthrough-v1'
    for beat in lesson['beats']:
        start=position;frame_starts=[]
        segments=[f['narration'] for f in beat['frames']] if code_mode else [beat['narration']]
        for segment_index,segment in enumerate(segments):
            frame_starts.append(position)
            audio=speech(segment)
            shape,data,duration=read_audio(audio);assert params is None or params==shape;params=shape
            chunks.append(data);position+=duration
            if segment_index<len(segments)-1:
                chunks.append(b'\0'*round(params[0]*params[1]*params[2]*.25));position+=.25
        timing=dict(start=start,end=position)
        if code_mode:timing['frames']=frame_starts
        timings.append(timing);chunks.append(b'\0'*round(params[0]*params[1]*params[2]*.7));position+=.7
    joined=JOBS/(id+'.wav')
    with wave.open(str(joined),'wb') as w:w.setnchannels(params[0]);w.setsampwidth(params[1]);w.setframerate(params[2]);w.writeframes(b''.join(chunks))
    job=dict(title=lesson['number']+' '+lesson['title'],beats=lesson['beats'],timings=timings,audio=str(joined),output=str(MEDIA/filename),silent=str(JOBS/(id+'-silent.mp4')))
    jobpath=JOBS/(id+'.json');jobpath.write_text(json.dumps(job,ensure_ascii=False))
    return dict(id=id,signature=signature,file=filename,job=str(jobpath),timings=timings,script_sha256=digest,**({'renderer':'code'} if code_mode else {}))
def render(info):
    if 'duration' in info:return info
    run=subprocess.run([str(CODE_RENDER if info.get('renderer')=='code' else RENDER),info['job']],capture_output=True,text=True,timeout=1800)
    if run.returncode:
        Path(info['job']).with_suffix('.render-error.log').write_text(run.stderr)
        raise RuntimeError(info['id']+' render failed; see '+str(Path(info['job']).with_suffix('.render-error.log')))
    path=MEDIA/info['file'];info.update(duration=float(run.stdout.strip()),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (JOBS/(info['id']+'.media.json')).write_text(json.dumps(info,ensure_ascii=False,indent=2))
    (JOBS/(info['id']+'-silent.mp4')).unlink(missing_ok=True)
    print(info['id'],'rendered',round(info['duration'],1),'seconds',flush=True);return info
if __name__=='__main__':
    ids=[c['id']+'-s'+str(i+1).zfill(2) for b in BOOKS for c in b['chapters'] for i,_ in enumerate(c['sections'])]
    selected=set(sys.argv[1:]);ids=[id for id in ids if not selected or id in selected]
    renders=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as audio_pool,concurrent.futures.ThreadPoolExecutor(max_workers=2) as video_pool:
        futures={audio_pool.submit(prepare,id):id for id in ids}
        for f in concurrent.futures.as_completed(futures):
            try:renders.append(video_pool.submit(render,f.result()));print(futures[f],'audio ready',flush=True)
            except Exception as e:print(futures[f],'ERROR',str(e),flush=True)
        for f in concurrent.futures.as_completed(renders):
            try:f.result()
            except Exception as e:print('ERROR',str(e),flush=True)
