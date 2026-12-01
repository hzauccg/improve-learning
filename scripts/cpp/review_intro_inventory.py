"""Audit complete source inventories and sandbox all runnable examples/references."""
import concurrent.futures,copy,hashlib,json,re,sys,threading
from rebuild_intro import *
from mathsite.cpp_runner import evaluate,output_matches
AUDIT=obj(dict(approved={'type':'boolean'},issues=arr(S)))
REPAIR=obj(dict(examples=arr(EXAMPLE),exercises=arr(obj(dict(index=I,task=TASK))),new_exercises=arr(TASK),remove_exercises=arr(I),knowledge=arr(KNOWLEDGE),edition_notes=arr(S)))
if BOOK=='basic':
 REPAIR['properties']['demonstration']=VARIANT;REPAIR['required'].append('demonstration')

LOCK=threading.Semaphore(2)
def run(code,stdin='',cases=None,input_files=None):
 with LOCK:return evaluate(code,stdin,cases,input_files=input_files,capture_files=cases is None)
def same(a,b):return a.split()==b.split()
def verify(data):
 issues=[];evidence=[]
 if data.get('demonstration'):
  v=data['demonstration'];r=run(v['code'],v['stdin']);v['verification']=r;v['stdout']=r.get('stdout','')
  if r['status']!='ok':issues.append('补充演示无法运行：'+json.dumps(r,ensure_ascii=False)[:1200])
  elif not same(v['stdout'],v['expected_output']):evidence.append(dict(example='demonstration',claimed=v['expected_output'],actual=v['stdout']))
 for e in data['examples']:
  if not e['variants'] and 'int main' in e['prompt']:issues.append('例'+e['id']+'缺少variants：题面里的完整代码也必须列为可核验变体')
  for vi,v in enumerate(e['variants']):
   if v['mode']=='undefined_demo':
    v['verification']=dict(status='not_run',explanation='未自动执行：交互依赖、未定义行为或不能以固定输入安全结束，具体原因见说明。');continue
   names=re.findall(r'(?:ifstream\s+\w+\s*\(\s*|(?:fopen|freopen)\(\s*)"([^"/]+\.in)"',v['code'])
   inputs={name:v['stdin'] for name in names}
   r=run(v['code'],v['stdin'],input_files=inputs);v['verification']=r
   if inputs:v['input_files']=inputs
   if r.get('files'):v['files']=r['files']
   if v['mode']=='compile_error':
    if r['status']!='compile_error':issues.append(f"例{e['id']} variant{vi} 声称编译失败，实际为{r['status']}。诊断：{r.get('compile',{}).get('stderr','')[:1200]}")
   elif r['status']!='ok':issues.append(f"例{e['id']} variant{vi} 无法完成演示：{json.dumps(r,ensure_ascii=False)[:1800]}")
   elif not same(r['stdout'],v['expected_output']):
    evidence.append(dict(example=e['id'],variant=vi,claimed=v['expected_output'],actual=r['stdout']))
   v['stdout']=r.get('stdout','');v['exit_code']=r.get('exit_code');v['diagnostics']=r.get('compile',{}).get('stderr','')
 for ti,t in enumerate(data['exercises']):
  if t['assessment']=='automatic':
   if not t['reference_code'] or not t['cases']:issues.append(f'任务{ti} 缺少参考程序或测试');continue
   r=run(t['reference_code'],cases=t['cases']);t['verification']=r
   if r['status']!='passed':
    details=[]
    for case in t['cases'][:8]:
     actual=run(t['reference_code'],case['input']);details.append(dict(input=case['input'],expected=case['output'],actual=actual.get('stdout'),status=actual['status']))
    issues.append(f'任务{ti} 参考程序未通过测试：'+json.dumps(dict(result=r,cases=details),ensure_ascii=False)[:3500])
  elif t['cases']:issues.append(f'任务{ti} 观察题不应附自动判分测试')
 return issues,evidence
INSTRUCTIONS='''文件例题核验会在独立临时目录预先准备 input_files，verification.files / variants.files 是实际生成的文件内容，stdout 为空不代表没有输出。必须核对目标文件的内容，不能将文件任务当成只需标准输出的模拟。审核用户提供教材小节与提取的清单。逐页比较：所有知识点（附录也包括）、每个编号例题及原书的多种实现、全部练习题号/子问、每个实验/思考是否齐全，不能删掉读程序题或星号题。子题可以拆为独立在线任务，只要内容全。不要把普通讲解中的修辞问句视作必须另出题。必须严格原题条件/数据，数字表格、代码、输入输出、自定义条件不能误写。例题不是练习：视频会讲例题，但正式练习不能带答案。检查参考解与cases是否数学正确、边界完整且满足原题范围；多解题不能用一个任意答案排斥其他合法解。stdio格式、整数溢出/未定义行为、数组边界、浮点误差、排序重复值、位运算移位范围尤其注意。代码通过测试只是证据，仍要检查原题匹配。output_differences是实际运行与提取声明差异：若属于实现相关、随机、浮点打印或提示文字，允许修正声明为实际输出并注明平台/样例；若算法或演算错误，明确指出。不要要求吻合原书错误/过时语义，应保留知识目标并显式解释修正。undefined_demo不运行是正确处理；必须讲明无确定结果而非捏造输出。所有实质问题明确具体例号/任务索引，缺题给原文定位；无问题approved=true。'''
def review(source):
 p=INVENTORY/(source['id']+'.json');marker=p.with_suffix('.review.json')
 if not p.exists():return source['id']+' pending inventory'
 if marker.exists():
  m=json.loads(marker.read_text())
  if m.get('approved') and m.get('sha256')==digest(p) and m.get('excerpt_sha256')==source['excerpt_sha256']:return source['id']+' inventory verified cached'
 d=json.loads(p.read_text())
 schema=copy.deepcopy(INVENTORY_SCHEMA);expected=example_ids(source['text']);schema['properties']['examples']['items']['properties']['id']=ENUM(*expected) if expected else S;schema['properties']['examples'].update(minItems=len(expected),maxItems=len(expected))
 for attempt in range(4):
  problems=[]
  if [e['id'] for e in d['examples']]!=expected:problems.append('例题编号必须严格为'+repr(expected))
  runtime,diffs=verify(d);problems+=runtime
  audit=request(json.dumps(dict(source=source,inventory=d,output_differences=diffs),ensure_ascii=False),AUDIT,INSTRUCTIONS+' 阅读程序题只需完整代码和输入，output可以要求学生预测，不能在题面泄露答案。正文里字间距造成的空格不影响知识目标，不必要求完全照抄提示字符串里的排版空格。',reasoning_effort='medium',max_output_tokens=20000,timeout=900)
  problems+=audit['issues'];write(WORK/(source['id']+f'.inventory-audit-{attempt}.json'),dict(audit=audit,runtime=runtime,differences=diffs))
  if audit['approved'] and not problems:
   for e in d['examples']:
    for v in e['variants']:
     if v.get('verification',{}).get('status')=='ok':
      if not same(v['stdout'],v['expected_output']):v['note']+=' 本站实测输出见下方；显示差异已结合教材及程序核对。'
      v['expected_output']=v['stdout']
   d['excerpt_sha256']=source['excerpt_sha256'];write(p,d);write(marker,dict(approved=True,sha256=digest(p),excerpt_sha256=source['excerpt_sha256'],code_verified=True));return source['id']+f" inventory approved: {len(d['examples'])} examples, {len(d['exercises'])} tasks"
  print(source['id'],'inventory repairs',attempt+1,problems,flush=True)
  repair_schema=copy.deepcopy(REPAIR)
  if expected:repair_schema['properties']['examples']['items']['properties']['id']=ENUM(*expected)
  else:repair_schema['properties']['examples']['maxItems']=0
  patch=request(json.dumps(dict(source=source,previous=d,exercises_by_index={str(i):t for i,t in enumerate(d['exercises'])},required_fixes=problems),ensure_ascii=False),repair_schema,INVENTORY_INSTRUCTIONS+'\n只返回局部修订。examples/knowledge为需新增或替换的完整条目，按id合并；不改的不要返回。exercises为需替换的0基index及完整task，严格按exercises_by_index中的键，不按原书题号或自行数数；new_exercises仅确实遗漏的新题。remove_exercises仅确实重复/不属于本节的条目索引。edition_notes只追加新说明。不要重新生成无问题的条目。所有参考答案只放私有reference_code/cases，读程序题的output仅要求学生预测，不直接公布答案。',reasoning_effort='medium',max_output_tokens=30000,timeout=900)
  if patch.get('demonstration'):d['demonstration']=patch['demonstration']
  for key in ('examples','knowledge'):
   index={v['id']:i for i,v in enumerate(d[key])}
   for item in patch[key]:
    if item['id'] in index:d[key][index[item['id']]]=item
    else:d[key].append(item)
  d['examples'].sort(key=lambda e:expected.index(e['id']) if e['id'] in expected else len(expected))
  for item in patch['exercises']:
   if item['index'] not in range(len(d['exercises'])):raise ValueError('Invalid task patch index')
   d['exercises'][item['index']]=item['task']
  for i in sorted(set(patch['remove_exercises']),reverse=True):
   if i not in range(len(d['exercises'])):raise ValueError('Invalid removed task index')
   del d['exercises'][i]
  d['exercises']+=patch['new_exercises'];d['edition_notes']+=patch['edition_notes']
  d.update(section=source['id'],chapter=source['chapter'],number=source['number'],title=source['title'],source_sha256=source['source_sha256'],excerpt_sha256=source['excerpt_sha256']);write(p,d)
 raise RuntimeError(source['id']+' inventory still needs review')
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--ids',nargs='*');parser.add_argument('--workers',type=int,default=3);args=parser.parse_args()
 rows=[s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and (not args.ids or s['id'] in args.ids)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  futures={pool.submit(review,s):s['id'] for s in rows}
  failed=[]
  for f in concurrent.futures.as_completed(futures):
   try:print(f.result(),flush=True)
   except Exception as e:failed.append(futures[f]);print('FAILED',futures[f],type(e).__name__,str(e),flush=True)

 if failed:raise SystemExit('Failed sections: '+', '.join(failed))
