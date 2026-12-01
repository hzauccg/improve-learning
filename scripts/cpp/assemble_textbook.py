"""Assemble audited basic-book content; retain all other books unchanged."""
import copy,json,re
from author_intro import BOOK,ROOT,OUT,WORK,INVENTORY,digest,write,task_ids
from mathsite.cpp_content import BOOKS
from source_plan import sources
from textbook_source import example_ids

def assemble():
    if BOOK!='basic':raise SystemExit('Set CCF_TEXTBOOK_BOOK=basic; intro retains its legacy ID-preserving assembler.')
    book=next(b for b in BOOKS if b['id']==BOOK);source={s['id']:s for s in sources() if s['book']==BOOK};chapters=[]
    for chapter in book['chapters']:
        result=dict(chapter=chapter['id'],title=chapter['title'],version='textbook-basic-v1',book_sha256=book['sha256'],coverage=[],examples=[],exercises=[],knowledge=[],edition_notes=[])
        for i,section in enumerate(chapter['sections'],1):
            id=chapter['id']+'-s'+str(i).zfill(2);p=INVENTORY/(id+'.json');marker=p.with_suffix('.review.json')
            proof=json.loads(marker.read_text());d=json.loads(p.read_text())
            if not proof.get('approved') or proof.get('sha256')!=digest(p) or proof.get('excerpt_sha256')!=source[id]['excerpt_sha256']:raise ValueError('Unverified inventory: '+id)
            if [e['id'] for e in d['examples']]!=example_ids(source[id]['text']):raise ValueError('Source example mismatch: '+id)
            ids=task_ids(d);skills={k['id']:'cpp:'+id+':'+k['id'] for k in d['knowledge']}
            result['knowledge'] += [{**k,'id':skills[k['id']],'section':id} for k in d['knowledge']]
            result['coverage'].append(dict(section=id,title=section['id']+' '+section['title'],pages=str(section['page'])+' 起',knowledge=[k['title'] for k in d['knowledge']],examples=[e['id'] for e in d['examples']],exercises=ids))
            for e in d['examples']:
                item=copy.deepcopy(e);first=next(iter(item['variants']),dict(code='',stdin='',stdout='',note='概念例题：按本例关系逐步分析。'))
                item.update(section=id,code=first['code'],stdin=first['stdin'],stdout=first.get('stdout',''),note=first['note'])
                item['variants']=[{k:v for k,v in variant.items() if k not in ('verification','diagnostics')} for variant in e['variants']]
                result['examples'].append(item)
            for n,t in enumerate(d['exercises']):
                if not t['skills'] or any(s not in skills for s in t['skills']):raise ValueError(id+' unknown task skills')
                if t['assessment']=='automatic' and t.get('verification',{}).get('status')!='passed':raise ValueError(id+' unverified reference')
                task=copy.deepcopy({k:v for k,v in t.items() if k not in ('reference_code','verification','skills')})
                if t['assessment']=='automatic' and '柱状图' in t['prompt']:
                    from mathsite.cpp_runner import evaluate
                    for case in task['cases']:case['layout']=True
                    if evaluate(t['reference_code'],cases=task['cases'])['status']!='passed':raise ValueError(id+' histogram columns need verification')
                import hashlib
                sig=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:10]
                task.update(id=ids[n],chapter=chapter['id'],section=id,version='textbook-basic-v1-'+sig,number=n+1,origin=f"CCF《基础篇》第{chapter['number']}章 · {section['id']} · 第{t['page']}页 · {t['source_label']}",reflection_required=True,hide_sample=True,knowledge_ids=[skills[s] for s in t['skills']])
                result['exercises'].append(task)
            result['edition_notes']+=d['edition_notes']
        result['exercises'].sort(key=lambda t:(t['section'],t['page'],t['number']))
        chapters.append(result)
    tasks=[t['id'] for c in chapters for t in c['exercises']];assert len(set(tasks))==len(tasks)
    write(ROOT/'mathsite/data/cpp-textbook-basic.json',dict(book=BOOK,title=book['title'],source_sha256=book['sha256'],chapters=chapters))
    catalog_path=ROOT/'mathsite/data/cpp-books.json';catalog=json.loads(catalog_path.read_text());entry=next(b for b in catalog if b['id']==BOOK)
    for ch,content in zip(entry['chapters'],chapters):
        examples=[dict(kind='example',label=e['label'],title=e['title'],page=e['page'],pdf_page=e['page']+8) for e in content['examples']]
        ch['sources']=sorted(examples+[s for s in ch['sources'] if s['kind']!='example'],key=lambda s:s['page'])
    write(catalog_path,catalog)
    print('Assembled',len(chapters),'chapters,',sum(len(c['examples']) for c in chapters),'examples,',len(tasks),'tasks')
if __name__=='__main__':assemble()
