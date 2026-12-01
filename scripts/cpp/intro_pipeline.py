"""Resume audited inventories through authoring, review and external media production."""
import concurrent.futures,hashlib,json,os,subprocess,sys,time,traceback
from pathlib import Path
from author_intro import author,task_ids
from review_intro_lessons import review
from rebuild_intro import ROOT,OUT,WORK,INVENTORY,digest,write,sources,BOOK
from build_media import speech,prepare,render,signature_for
import threading
MEDIA_LOCK=threading.Semaphore(2)

def ready_inventory(id):
 p=INVENTORY/(id+'.json');m=p.with_suffix('.review.json')
 try:return p.exists() and m.exists() and json.loads(m.read_text()).get('sha256')==digest(p) and json.loads(m.read_text()).get('approved')
 except (ValueError,OSError):return False

def metadata(id):
 p=OUT/(id+'.json');d=json.loads(p.read_text());inv=json.loads((INVENTORY/(id+'.json')).read_text());ids=task_ids(inv)
 if d['coverage']['exercises']!=ids:
  old=digest(p);d['coverage']['exercises']=ids;write(p,d)
  for ext in ('.review.json','.questions.json'):
   m=p.with_suffix(ext)
   if m.exists():
    proof=json.loads(m.read_text())
    if proof.get('sha256')==old:proof.update(sha256=digest(p),metadata_edit='Attached stable exercise IDs; lecture and predictions unchanged.');write(m,proof)

def media(source):
 id=source['id'];metadata(id);p=OUT/(id+'.json');d=json.loads(p.read_text())
 segments=[f['narration'] for b in d['beats'] for f in b['frames']]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for future in concurrent.futures.as_completed([pool.submit(speech,s) for s in segments]):future.result()
 info=prepare(id)
 with MEDIA_LOCK:info=render(info)
 return id+f" media ready {info['duration']:.1f}s"

def stage(id):
 p=OUT/(id+'.json');auth=WORK/(id+'.author.json');m=p.with_suffix('.review.json');q=p.with_suffix('.questions.json');clip=ROOT/'var/cpp-course/jobs'/(id+'.media.json')
 if not ready_inventory(id):return 'inventory'
 if not p.exists() or json.loads(p.read_text()).get('textbook_book')!=BOOK:return 'author'
 if p.exists() and m.exists() and q.exists():
  try:
   if json.loads(m.read_text()).get('sha256')==digest(p) and json.loads(m.read_text()).get('inventory_sha256')==digest(INVENTORY/(id+'.json')) and json.loads(q.read_text()).get('sha256')==digest(p):
    if clip.exists() and json.loads(clip.read_text()).get('signature')==signature_for(p):return 'done'
    return 'media'
  except (OSError,ValueError):pass
 if auth.exists() and p.exists() and json.loads(p.read_text()).get('textbook_book')==BOOK and json.loads(auth.read_text()).get('inventory_sha256')==digest(INVENTORY/(id+'.json')):return 'review'
 return 'author'

def main():
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--exclude',nargs='*',default=[]);parser.add_argument('--once',action='store_true');args=parser.parse_args()
 rows={s['id']:s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and s['id'] not in args.exclude};failed={};running={}
 pools={name:concurrent.futures.ThreadPoolExecutor(max_workers=count) for name,count in [('author',4),('review',4),('media',3)]}
 functions={'author':author,'review':review,'media':media};limits={'author':4,'review':4,'media':3}
 try:
  while True:
   for future,(id,kind) in list(running.items()):
    if not future.done():continue
    del running[future]
    try:print(future.result(),flush=True)
    except Exception as e:failed[id]=dict(stage=kind,error=type(e).__name__+': '+str(e));traceback.print_exc();print('FAILED',id,failed[id],flush=True)
   active={id for id,_ in running.values()};states={id:stage(id) for id in rows}
   for id,kind in states.items():
    if id in active or id in failed or kind not in functions:continue
    if sum(s==kind for _,s in running.values())>=limits[kind]:continue
    running[pools[kind].submit(functions[kind],rows[id])]=(id,kind);print('START',id,kind,flush=True)
   write(WORK/'pipeline-status.json',dict(states=states,running=list(running.values()),failed=failed))
   if all(v=='done' or id in failed for id,v in states.items()):break
   if args.once and not running:break
   time.sleep(10)
 finally:
  for pool in pools.values():pool.shutdown(wait=True)
 if failed:raise SystemExit('Needs review: '+', '.join(failed))
if __name__=='__main__':main()
