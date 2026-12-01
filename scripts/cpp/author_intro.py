"""Full textbook lessons: code/state walkthroughs for every rule and original example."""
import concurrent.futures,copy,hashlib,json,sys
from rebuild_intro import *
F=obj(dict(caption=S,listing=S,listing_label=S,active=arr(I),values=arr(S),console=S,narration=S))
F['properties']['listing']={'type':'array','items':{'type':'string','maxLength':70,'pattern':r'^[^\r\n]*$'},'minItems':1,'maxItems':10}
F['properties']['narration']={'type':'string','minLength':60,'maxLength':200}
F['properties']['values'].update(minItems=1,maxItems=4,items={'type':'string','maxLength':36})
F['properties']['caption']={'type':'string','maxLength':60}
B=obj(dict(title=S,screen=S,anchor=S,example_ids=arr(S),knowledge_ids=arr(S),variant_refs=arr(S),frames=arr(F)))
B['properties']['screen']={'type':'string','maxLength':150}
B['properties']['title']={'type':'string','maxLength':24}
B['properties']['frames'].update(minItems=2,maxItems=4)
SCHEMA=obj(dict(prerequisite=S,hook=S,beats=arr(B),checkpoints=arr(GATE),takeaway=S,pitfalls=arr(S)))
INSTRUCTIONS='''你是面向初中生的严谨C++启蒙老师，按已核验的CCF入门教材清单制作完整视频脚本。严格按本节课本知识顺序与原例题，不用原创例子替代，不只讲标题或开头。学生不需要翻书。此前已经授权教材用于原创讲解，不要返回空数组。
必须覆盖inventory.knowledge每项、examples每例及其不同实现/对照；knowledge_ids与example_ids、variant_refs用于逐项核对。variant_refs格式例如2.7#0（0基变体号）。不要将练习的参考答案拿进讲解；正式exercises只提示如何开始/检查，不给完整解法。自己新增演示必须明确标注“补充演示”，不是书中原例。
每例至少两个讲解步骤（简短的纯类型/输出对照例可1步但须多帧讲完）：题意与算法动机→完整思路→关键代码与逐步状态→真实输出和边界。同例多算法必须比较依据与适用条件。每个原书例题的实际输入、状态变化和最终结果要出现，不能仅写例号。循环/数组演算至少跟踪前2轮和终止条件，不能仅跳到最终答案。排序展示元素交换与比较下标；矩阵、棋盘、统计桶用listing的等宽格子表展示具体状态。语言规则先给必要事实，再引导推理，不要求学生凭空猜语法。解释每行关键语句为什么这样写。附录B/C知识也需讲解，并明确平台相关边界。未定义行为不得声称有确定运行结果，compile_error要解释第一处原因。
beats根据覆盖所需完整展开，通常12–28段，最多60段，不把多例塞成概述。每段2–4帧，每帧旁白60–110个中文字，围绕当前高亮及状态说明理由；语音中文字自然读出代码含义，别机械朗读全部源码。title最多18字，screen最多90字。listing不带行号，最多10行，每行显示宽度≤48个英文字符（中文算2个），长程序分段，label明确“例X.Y·完整程序/核心节选/第几轮”，完整代码会列在视频后。active是当前listing的1基行号，不是原程序行号。values 1–4条，每条尽量≤14中文字，console最多3行每行≤26英文字宽，长输出标明“节选/显示折行”。没有运行时不要伪装已输出；真实值取inventory的verification/stdout，随机与平台结果说明范围。至少两帧代码高亮/状态/输出发生实质变化，不能只有标题变。
每个knowledge.id至少被某beat的knowledge_ids引用，全部examples.id及variant_refs都要覆盖。还需单独讲清原理不能只为了引用而空列标签。
checkpoints 2–6道，根据关键转折安排，after为0基beat索引，严格递增并在最后一段之前。每题3选项、唯一正确correct索引与逐项feedback。问题要根据已教规则和题干给定新条件预测，而不是抄定义。不要在暂停前公布相同代码/数据的待求答案，未来讲解则应解释刚才卡点。给新数据时明确是预测变式，不修改原例。题干完全自包含。反馈具体指出首个偏差、条件/运算顺序或边界，不能只说正确或错误。代码/题干上的换行用真实换行，避免双重转义。
规则有实现相关性时准确区分：C++17不保证有符号溢出回绕；char有符号性、long double大小等依平台；对负数的右移在C++17为实现定义；未初始化读取不能据一次运行确定；数组越界不可依赖。源码有旧式gets时说明不安全并用有边界读入改写；原题求和结果大时用足够类型并说明。无论是否编译成功，都要解释算法而非把测试通过叫证明。'''
def public_inventory(d):
 result=copy.deepcopy(d)
 for t in result['exercises']:
  t.pop('reference_code',None);t.pop('cases',None);t.pop('verification',None)
 for e in result['examples']:
  for v in e['variants']:
   proof=v.pop('verification',{});v['verified_status']=proof.get('status');v.pop('diagnostics',None)
 return result

def task_ids(inventory):
 counts={'练习':0,'实验与思考':0};ids=[]
 for task in inventory['exercises']:
  category=task['category'];counts[category]+=1
  ids.append(inventory['section']+('-exercise-' if category=='练习' else '-activity-')+str(counts[category]).zfill(2))
 return ids

def normalize(d,source,inventory):
 for beat in d['beats']:
  for frame in beat['frames']:
   if isinstance(frame['listing'],list):frame['listing']='\n'.join(frame['listing'])
 d.update({k:v for k,v in source.items() if k!='text'})
 d.update(version='cpp-video-v1',presentation='code-walkthrough-v1',textbook_book=source['book'],textbook_chapter=source['chapter'],objectives=[k['title'] for k in inventory['knowledge']],examples=copy.deepcopy(inventory['examples']),coverage=dict(section=source['id'],title=source['number']+' '+source['title'],pages=str(source['page'])+' 起',knowledge=[k['title'] for k in inventory['knowledge']],examples=[e['id'] for e in inventory['examples']],exercises=task_ids(inventory)),edition_notes=inventory['edition_notes'])
 for e in d['examples']:
  first=e['variants'][0] if e['variants'] else dict(code='',stdin='',stdout='',note='表达式推导题，按题意逐步转换与演算。')
  e.update(section=source['id'],code=first['code'],stdin=first['stdin'],stdout=first.get('stdout',first.get('expected_output','')),note=first['note'])
  for v in e['variants']:
   proof=v.pop('verification',{});v['verified_status']=proof.get('status');v.pop('diagnostics',None)
 for beat in d['beats']:
  beat['narration']=''.join(f['narration'] for f in beat['frames'])
  for i,f in enumerate(beat['frames']):f.update(nodes=[dict(id='step',label=f'状态{i+1}',x=(18,50,82,18)[i],y=50,tone='blue')],edges=[])
 safe=[v for e in inventory['examples'] for v in e['variants'] if v['mode']=='run' and v.get('verification',{}).get('status')=='ok']
 if not safe and inventory.get('demonstration',{}).get('verification',{}).get('status')=='ok':safe=[inventory['demonstration']]
 if not safe:raise ValueError('No verified runnable example')
 d.update(code=safe[-1]['code'],stdin=safe[-1]['stdin'],stdout=safe[-1]['stdout'])
 return d

def coverage_check(d,inventory):
 validate(d)
 for field,expected in [('example_ids',{e['id'] for e in inventory['examples']}),('knowledge_ids',{k['id'] for k in inventory['knowledge']}),('variant_refs',{e['id']+'#'+str(i) for e in inventory['examples'] for i,_ in enumerate(e['variants'])})]:
  actual={v for beat in d['beats'] for v in beat[field]}
  if actual!=expected:raise ValueError(field+' missing '+repr(expected-actual)+' unknown '+repr(actual-expected))
 for bi,b in enumerate(d['beats']):
  if len({json.dumps({k:f[k] for k in ('listing','active','values','console')},sort_keys=True) for f in b['frames']})<2:raise ValueError('Static actual code/state in beat '+str(bi))

def fix_highlights(beats):
 for beat in beats:
  for frame in beat['frames']:
   if isinstance(frame['listing'],list):frame['listing']='\n'.join(frame['listing'])
 frames={f'b{bi}_f{fi}':f for bi,b in enumerate(beats) for fi,f in enumerate(b['frames']) if any(not 1<=a<=len(f['listing'].splitlines()) for a in f['active'])}
 if not frames:return
 fields={key:{'type':'array','items':{'type':'integer','enum':list(range(1,len(f['listing'].splitlines())+1))},'minItems':1} for key,f in frames.items()}
 result=request(json.dumps(frames,ensure_ascii=False),obj(fields),'仅修正代码高亮。逐帧根据当前旁白和执行状态选择当前listing的行号，从1开始，不能引用完整程序其他帧的行号。返回字段对应行号数组。',max_output_tokens=3000)
 for key,active in result.items():frames[key]['active']=active

def author_monolithic(source):
 p=INVENTORY/(source['id']+'.json');review=p.with_suffix('.review.json')
 if not review.exists() or json.loads(review.read_text()).get('sha256')!=digest(p):return source['id']+' pending inventory approval'
 inv=json.loads(p.read_text());out=OUT/(source['id']+'.json');private=WORK/(source['id']+'.author.json')
 schema=copy.deepcopy(SCHEMA)
 schema['properties']['beats'].update(minItems=max(12,2*len(inv['examples'])+2),maxItems=60)
 schema['properties']['checkpoints'].update(minItems=2,maxItems=6)
 fields=schema['properties']['beats']['items']['properties']
 fields['example_ids']['items']=ENUM(*[e['id'] for e in inv['examples']])
 fields['knowledge_ids']['items']=ENUM(*[k['id'] for k in inv['knowledge']])
 fields['variant_refs']['items']=ENUM(*[e['id']+'#'+str(i) for e in inv['examples'] for i,_ in enumerate(e['variants'])])
 if private.exists() and json.loads(private.read_text()).get('inventory_sha256')==digest(p) and out.exists() and json.loads(private.read_text()).get('script_sha256')==digest(out):return source['id']+' authored cached'
 previous=None;error=None
 invalid=WORK/(source['id']+'.author-invalid.json')
 if invalid.exists():previous=json.loads(invalid.read_text());error='修正所有超过10行的listing（只能保留明确标注的核心节选），active必须对应节选行号；所有after必须小于最后一个beat索引，且严格递增；知识点及例题完整保留。'
 for attempt in range(4):
  material=dict(section={k:v for k,v in source.items() if k!='text'},inventory=public_inventory(inv))
  if previous:material.update(previous=previous,required_fix=error)
  d=request(json.dumps(material,ensure_ascii=False),schema,INSTRUCTIONS,reasoning_effort='low',max_output_tokens=60000,timeout=900)
  d=normalize(d,source,inv)
  try:
   coverage_check(d,inv);write(out,d);write(private,dict(inventory_sha256=digest(p),script_sha256=digest(out)));return source['id']+f" authored {len(d['beats'])} steps, {len(d['checkpoints'])} gates, {sum(len(b['narration']) for b in d['beats'])} spoken chars"
  except ValueError as e:
   error=str(e);previous=d;write(WORK/(source['id']+'.author-invalid.json'),d);print(source['id'],'author fix',attempt+1,error,flush=True)
 raise RuntimeError(source['id']+' author needs repair')
def author(source):
 p=INVENTORY/(source['id']+'.json');approval=p.with_suffix('.review.json')
 if not approval.exists() or json.loads(approval.read_text()).get('sha256')!=digest(p):return source['id']+' pending inventory approval'
 inv=json.loads(p.read_text());out=OUT/(source['id']+'.json');auth=WORK/(source['id']+'.author.json')
 if auth.exists() and out.exists() and json.loads(auth.read_text()).get('inventory_sha256')==digest(p) and json.loads(out.read_text()).get('textbook_book')==source['book'] and (BOOK!='basic' or json.loads(auth.read_text()).get('author_version')==2):return source['id']+' authored cached'
 assigned={e['id']:[] for e in inv['examples']};tail=[]
 for k in inv['knowledge']:
  target=next((e for e in inv['examples'] if e['page']>=k['page']),None)
  if target:assigned[target['id']].append(k)
  else:tail.append(k)
 units=[dict(example=e,knowledge=assigned[e['id']]) for e in public_inventory(inv)['examples']]
 if tail:
  if BOOK=='basic' and units:units[-1]['knowledge']+=tail
  else:units.append(dict(example=None,knowledge=tail))
 folder=WORK/'units'/source['id'];folder.mkdir(parents=True,exist_ok=True)
 def unit_author(pair):
  index,unit=pair;material=dict(format_version='plain-listing-v3',section=source['number']+' '+source['title'],unit=unit,earlier_examples=[e['id'] for e in inv['examples'][:index]],edition_notes=inv['edition_notes'])
  if BOOK=='basic':material.update(format_version='grounded-basic-v4',demonstration=inv.get('demonstration') if unit['example'] is None else None)
  signature=hashlib.sha256(json.dumps(material,sort_keys=True,ensure_ascii=False).encode()).hexdigest();cache=folder/(str(index).zfill(2)+'.json')
  if cache.exists():
   previous=json.loads(cache.read_text())
   if previous.get('signature')==signature:return previous['beats']
  schema=obj(dict(beats=arr(copy.deepcopy(B))));schema['properties']['beats'].update(minItems=5 if len(units)==1 else 2,maxItems=8)
  fields=schema['properties']['beats']['items']['properties'];ex=unit['example'];exids=[ex['id']] if ex else [];kids=[k['id'] for k in unit['knowledge']];vrefs=[ex['id']+'#'+str(i) for i,_ in enumerate(ex['variants'])] if ex else []
  for key,values in [('example_ids',exids),('knowledge_ids',kids),('variant_refs',vrefs)]:
   if values:fields[key]['items']=ENUM(*values)
   else:fields[key]['maxItems']=0
  errors=''
  for attempt in range(4):
   prompt='''只编写这个教学单元的2–8个beats，不编写整节。所有给定knowledge和本例全部variants都要展开讲解。若只有知识没有例题，用具体安全的小例或类型表说明，标注补充演示。每个原例至少讲清题意、解法依据、关键代码、两步以上中间状态与真实输出，方法不同时逐一比较。使用已核验的stdout，不擅自改原数据。每beat的frames至少2最多4，旁白每帧60–120字，要真正解释当前演算与理由。同一beat的实际高亮或数值必须变化。listing为逐行字符串数组，不带行号，1至10项，每项是一行且不含内嵌换行，每行≤70字符，长程序只展示标明核心节选的必要部分；active从当前listing的1起，不是原代码行号。未运行/输出节选/平台相关结果须明确标注。题意里的表格、数列、棋盘要用listing等宽表或状态具体演示。未定义/不终止的原代码只分析，不虚构固定输出；同时解释给定安全修正版。knowledge_ids/example_ids/variant_refs必须覆盖给定清单；不要引用没有提供的编号。所有语句必须准确：逐运算符判断类型，不把后面的浮点数说成能补回前面整数除法；整数溢出/越界不能据一次运行猜结果。不要用“详细见原书”。不要讲正式课后练习的答案。'''
   if BOOK=='basic':prompt+=' 知识清单提到的本例已有完整variants与stdout，必须按给定具体代码推演，不能声称未提供代码或用假设的规则替代。若单元没有原例，demonstration是已核验的补充演示，可明确标注后使用。'
   if len(units)==1:prompt+=' 本节仅此单元，至少5个beats，分别展开背景、推理、演示与边界。'
   if errors:material.update(previous=generated,required_fixes=errors)
   generated=request(json.dumps(material,ensure_ascii=False),schema,prompt,reasoning_effort='low',max_output_tokens=18000,timeout=900)
   beats=generated['beats'];fix_highlights(beats);errors=[]
   for key,wanted in [('example_ids',exids),('knowledge_ids',kids),('variant_refs',vrefs)]:
    actual={v for b in beats for v in b[key]}
    if actual!=set(wanted):errors.append(key+'必须完整覆盖'+repr(wanted)+'，当前'+repr(actual))
   for bi,b in enumerate(beats):
    for fi,f in enumerate(b['frames']):
     if len(f['listing'].splitlines())>10 or any(len(line)>70 for line in f['listing'].splitlines()):errors.append(f'beat{bi} frame{fi} listing最多10行、每行70字符')
     if not all(1<=a<=len(f['listing'].splitlines()) for a in f['active']):errors.append(f'beat{bi} frame{fi} active超出listing行数')
     if not 1<=len(f['values'])<=4 or any(len(v)>36 for v in f['values']):errors.append(f'beat{bi} frame{fi} values须1–4项，每项≤36字符')
    if len({json.dumps({k:f[k] for k in ('listing','active','values','console')},sort_keys=True) for f in b['frames']})<2:errors.append(f'beat{bi}实际画面不能静止')
   if not errors:write(cache,dict(signature=signature,beats=beats));print(source['id'],'unit',index+1,'/',len(units),'ready',flush=True);return beats
  raise ValueError(source['id']+' unit '+str(index)+' '+repr(errors))
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:parts=list(pool.map(unit_author,enumerate(units)))
 beats=[b for group in parts for b in group]
 qschema=obj(dict(prerequisite=S,hook=S,takeaway=S,pitfalls=arr(S),checkpoints=arr(copy.deepcopy(GATE))))
 qschema['properties']['checkpoints'].update(minItems=2,maxItems=6);qschema['properties']['checkpoints']['items']['properties']['after']={'type':'integer','enum':list(range(len(beats)-1))}
 meta=None;error=''
 for attempt in range(4):
  material=dict(section=source['number']+' '+source['title'],lecture={str(i):b for i,b in enumerate(beats)})
  if meta:material.update(previous=meta,required_fix=error)
  meta=request(json.dumps(material,ensure_ascii=False),qschema,'为此完整课本讲解安排2–6个启发式暂停选择题，并给本节前置、引入、总结和易错提醒。每题3个选项且唯一正确，逐项反馈有理由。after为0基讲解步骤索引，严格递增、不能位于最后一步。先独立算正确结果，再选correct。题干提供必要条件，围绕已学规则预测新数值/新条件/短代码，不复述定义，不问暂停前已经原样公布的相同结论。使用明确ASCII约定、有效范围、安全整数，不引入未定义行为。只返回本节元数据和题目，不重写讲解。',reasoning_effort='medium',max_output_tokens=12000,timeout=900)
  d=normalize(dict(meta,beats=beats),source,inv)
  try:coverage_check(d,inv);break
  except ValueError as e:error=str(e)
 else:raise ValueError(error)
 write(out,d);write(auth,dict(inventory_sha256=digest(p),script_sha256=digest(out),method='per-example-units',author_version=2 if BOOK=='basic' else 1))
 return source['id']+f" authored {len(beats)} steps, {len(meta['checkpoints'])} gates, {sum(len(b['narration']) for b in d['beats'])} spoken chars"

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--ids',nargs='*');parser.add_argument('--workers',type=int,default=4);args=parser.parse_args()
 rows=[s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and (not args.ids or s['id'] in args.ids)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(author,s):s['id'] for s in rows}
  failed=[]
  for f in concurrent.futures.as_completed(jobs):
   try:print(f.result(),flush=True)
   except Exception as e:failed.append(jobs[f]);print('FAILED',jobs[f],type(e).__name__,str(e),flush=True)

 if failed:raise SystemExit('Failed sections: '+', '.join(failed))
