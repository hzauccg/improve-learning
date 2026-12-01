"""Resume source extraction, audits, lessons and media for a complete textbook.

Set CCF_TEXTBOOK_BOOK=basic (default remains intro for the legacy commands).
Content is never published by this worker; assemble only after all audits pass.
"""
import argparse,concurrent.futures,json,time,traceback
from rebuild_intro import BOOK,ROOT,OUT,WORK,INVENTORY,digest,write,sources,inventories
from review_intro_inventory import review as inventory_review
from author_intro import author
from review_intro_lessons import review as lesson_review
from intro_pipeline import media
from build_media import signature_for
from api_errors import CreditBalanceError

def signed(path, source=None):
    try:
        data=json.loads(path.read_text());target=path.with_suffix('').with_suffix('.json')
        return data.get('approved') and data.get('sha256')==digest(target) and (source is None or data.get('excerpt_sha256')==source['excerpt_sha256'])
    except (OSError,ValueError):return False

def stage(source):
    id=source['id'];p=INVENTORY/(id+'.json');lesson=OUT/(id+'.json')
    if not p.exists():return 'inventory'
    if not signed(p.with_suffix('.review.json'),source):return 'inventory_review'
    auth=WORK/(id+'.author.json')
    try:
        if not auth.exists() or not lesson.exists() or json.loads(auth.read_text()).get('inventory_sha256')!=digest(p) or json.loads(lesson.read_text()).get('textbook_book')!=BOOK or (BOOK=='basic' and json.loads(auth.read_text()).get('author_version')!=2):return 'author'
        review=lesson.with_suffix('.review.json')
        if not signed(review,source) or json.loads(review.read_text()).get('inventory_sha256')!=digest(p) or not signed(lesson.with_suffix('.questions.json')):return 'lesson_review'
        clip=ROOT/'var/cpp-course/jobs'/(id+'.media.json')
        info=json.loads(clip.read_text())
        if info.get('signature')==signature_for(lesson) and (ROOT/'var/media/cpp'/info['file']).exists():return 'done'
    except (OSError,ValueError):return 'media'
    return 'media'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--ids',nargs='*');parser.add_argument('--retry-failed',action='store_true');args=parser.parse_args()
    rows={s['id']:s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and (not args.ids or s['id'] in args.ids)}
    functions={'inventory':inventories,'inventory_review':inventory_review,'author':author,'lesson_review':lesson_review,'media':media}
    limits={'inventory':6,'inventory_review':6,'author':4,'lesson_review':4,'media':4}
    pools={k:concurrent.futures.ThreadPoolExecutor(max_workers=v) for k,v in limits.items()};running={};failed={};credit_exhausted=False
    try:
        while True:
            for f,(id,kind) in list(running.items()):
                if not f.done():continue
                del running[f]
                try:print(f.result(),flush=True)
                except Exception as e:
                    if isinstance(e,CreditBalanceError):credit_exhausted=True
                    failed[id]=dict(stage=kind,error=type(e).__name__+': '+str(e));traceback.print_exc();print('FAILED',id,failed[id],flush=True)
            active={id for id,_ in running.values()};states={id:stage(s) for id,s in rows.items()}
            for id,kind in states.items():
                if credit_exhausted or id in active or id in failed or kind not in functions:continue
                if sum(k==kind for _,k in running.values())>=limits[kind]:continue
                running[pools[kind].submit(functions[kind],rows[id])]=(id,kind);print('START',id,kind,flush=True)
            write(WORK/('pipeline-'+('-'.join(args.ids) if args.ids else 'status')+'.json'),dict(book=BOOK,states=states,running=list(running.values()),failed=failed,credit_exhausted=credit_exhausted))
            if not running and (credit_exhausted or all(s=='done' or id in failed for id,s in states.items())):break
            time.sleep(3)
    finally:
        for pool in pools.values():pool.shutdown(wait=True)
    if credit_exhausted:raise SystemExit('OpenAI credits exhausted. Cached progress is safe; resume after replenishing credits.')
    if failed:raise SystemExit('Needs review: '+', '.join(failed))
if __name__=='__main__':main()
