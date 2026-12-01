"""Assemble only verified scripts and matching media; fail if any section is absent."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
from mathsite.cpp_content import BOOKS
from author_course import validate
from source_plan import sources
from build_media import signature_for
excerpts={s['id']:s['excerpt_sha256'] for s in sources()}
parser=argparse.ArgumentParser();parser.add_argument('--preview',action='store_true');args=parser.parse_args()
course=dict(version='cpp-video-v1',narration={'provider':'OpenAI','model':'gpt-4o-mini-tts','voice':'marin','ai_generated':True},sections={},clips={});missing=[]
for b in BOOKS:
 for ch in b['chapters']:
  for i,_ in enumerate(ch['sections']):
   id=ch['id']+'-s'+str(i+1).zfill(2);p=ROOT/'var/cpp-course/sections'/(id+'.json');m=p.with_suffix('.review.json');q=p.with_suffix('.questions.json');v=ROOT/'var/cpp-course/jobs'/(id+'.media.json')
   if not all(x.exists() for x in (p,m,v)):missing.append(id);continue
   lesson=json.loads(p.read_text());review=json.loads(m.read_text());clip=json.loads(v.read_text());digest=hashlib.sha256(p.read_bytes()).hexdigest()
   question_review=json.loads(q.read_text()) if q.exists() else {}
   if not args.preview and (not question_review.get('approved') or question_review.get('sha256')!=digest):missing.append(id+' questions not verified');continue
   if not review.get('approved') or not review.get('code_verified') or review['sha256']!=digest or review.get('excerpt_sha256')!=excerpts[id] or clip['script_sha256']!=digest or clip.get('signature')!=signature_for(p):missing.append(id+' stale');continue
   path=ROOT/'var/media/cpp'/clip['file']
   if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=clip['sha256']:missing.append(id+' invalid media');continue
   validate(lesson)
   if len(clip['timings'])!=len(lesson['beats']) or clip['duration']<clip['timings'][-1]['end']:
    missing.append(id+' invalid timeline');continue
   for g in lesson['checkpoints']:assert clip['timings'][g['after']]['end']+.25<clip['timings'][g['after']+1]['start']
   lesson['fingerprint']=hashlib.sha256((digest+clip['sha256']).encode()).hexdigest()[:24]
   course['sections'][id]=lesson;course['clips'][id]={k:clip[k] for k in ('file','duration','bytes','sha256','timings','script_sha256')}
if missing and not args.preview:raise SystemExit('Not ready: '+', '.join(missing))
out=ROOT/('var/cpp-course/preview-course.json' if args.preview else 'mathsite/data/cpp-course.json')
out.write_text(json.dumps(course,ensure_ascii=False,indent=2))
print('Published',len(course['sections']),'sections;',round(sum(c['duration'] for c in course['clips'].values())/60,1),'minutes; missing',len(missing))
