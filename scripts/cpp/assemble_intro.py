"""Publish the complete, audited textbook inventory; preserve chapter-one task IDs."""
import copy,json,sys
from author_intro import *
from mathsite.cpp_content import BOOKS
book=next(b for b in BOOKS if b['id']=='intro');chapters=[json.loads((ROOT/'mathsite/data/cpp-textbook-intro01.json').read_text())]
for chapter in book['chapters'][1:]:
 result=dict(chapter=chapter['id'],title=chapter['title'],version='textbook-intro-v1',book_sha256=book['sha256'],coverage=[],examples=[],exercises=[],knowledge=[],edition_notes=[])
 for i,section in enumerate(chapter['sections'],1):
  id=chapter['id']+'-s'+str(i).zfill(2);p=INVENTORY/(id+'.json');review=p.with_suffix('.review.json')
  if not review.exists() or json.loads(review.read_text()).get('sha256')!=digest(p):raise SystemExit('Unverified inventory: '+id)
  d=json.loads(p.read_text());ids=task_ids(d);skills={k['id']:'cpp:'+id+':'+k['id'] for k in d['knowledge']}
  result['knowledge'] += [{**k,'id':skills[k['id']],'section':id} for k in d['knowledge']]
  coverage=dict(section=id,title=section['id']+' '+section['title'],pages=str(section['page'])+' 起',knowledge=[k['title'] for k in d['knowledge']],examples=[e['id'] for e in d['examples']],exercises=ids)
  result['coverage'].append(coverage)
  for e in d['examples']:
   first=e['variants'][0] if e['variants'] else dict(code='',stdin='',stdout='',note='表达式推导题');item={k:v for k,v in e.items() if k!='variants'};item.update(section=id,code=first['code'],stdin=first['stdin'],stdout=first.get('stdout',''),note=first['note'])
   item['variants']=[{k:v for k,v in variant.items() if k not in ('verification','diagnostics')} for variant in e['variants']]
   result['examples'].append(item)
  for index,t in enumerate(d['exercises']):
   if any(s not in skills for s in t['skills']):raise ValueError(id+' unknown task skills '+repr(t['skills']))
   if t['assessment']=='automatic' and t.get('verification',{}).get('status')!='passed':raise ValueError(id+' unverified reference')
   task={k:v for k,v in t.items() if k not in ('reference_code','verification','skills')}
   signature=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:10]
   task.update(id=ids[index],chapter=chapter['id'],section=id,version='textbook-intro-v1-'+signature,number=index+1,origin=f"CCF《入门篇》第{chapter['number']}章 · {section['id']} · 第{t['page']}页 · {t['source_label']}",reflection_required=True,hide_sample=True,knowledge_ids=[skills[s] for s in t['skills']])
   result['exercises'].append(task)
  result['edition_notes']+=d['edition_notes']
 result['exercises'].sort(key=lambda t:(t['section'],t['page'],int(re.search(r'[（(](\d+)',t['source_label'])[1]) if re.search(r'[（(](\d+)',t['source_label']) else 999,t['number']))
 chapters.append(result)
all_examples=[e['id'] for c in chapters for e in c['examples']]
expected=[f'{ch}.{i}' for ch,total in [(1,8),(2,32),(3,29),(4,39),(5,32)] for i in range(1,total+1)]
assert all_examples==expected,(set(expected)-set(all_examples),set(all_examples)-set(expected))
all_tasks=[t['id'] for c in chapters for t in c['exercises']];assert len(all_tasks)==len(set(all_tasks))
path=ROOT/'mathsite/data/cpp-textbook-intro.json';write(path,dict(book='intro',title=book['title'],source_sha256=book['sha256'],chapters=chapters))
print('Published intro inventory:',len(all_examples),'examples,',len(all_tasks),'tasks; chapter one retained')
catalog_path=ROOT/'mathsite/data/cpp-books.json';catalog=json.loads(catalog_path.read_text())
for entry,chapter in zip(catalog[0]['chapters'],chapters):
 examples=[dict(kind='example',label=e['label'],title=e['title'],page=e['page'],pdf_page=e['page']+8) for e in chapter['examples']]
 entry['sources']=sorted(examples+[s for s in entry['sources'] if s['kind']!='example'],key=lambda s:s['page'])
write(catalog_path,catalog)
