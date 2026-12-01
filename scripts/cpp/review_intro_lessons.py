"""Independent full-coverage lesson and question reviews before media production."""
import concurrent.futures,copy,hashlib,json,sys
from author_intro import *
CHECK=obj(dict(approved={'type':'boolean'},issues=arr(S)))
PATCH=obj(dict(beats=arr(obj(dict(index=I,beat=B))),checkpoints=arr(GATE)))
REVIEW='''审核CCF教材视频讲解。inventory已按原书核对且例题经过隔离编译运行。核对每项knowledge是否真正讲清而非仅列标题，每个原例及不同实现是否讲到题意、算法依据、关键语句、演算过程和实际结果。代码节选/输出节选可以分帧，不要求一帧塞满完整程序。逐帧检查高亮行号相对于该帧listing、旁白说的操作与values/console相符、算术/循环状态/数组下标准确。循环或数组不可跳过所有中间过程。后续将单独审核选择题，此次不要审核未提供的题目。未定义行为不能捏造确定输出，平台相关行为须区分标准。练习/实验对应的知识条目只需给必要前置、起步提示和自查方向，不要求在视频中公布完整算法或参考答案；只有原书编号例题要求完整解法。不得以覆盖不足为由把课后题完整答案搬进视频。只报告实质问题并明确beat_index与frame索引；无需挑风格或要求不同于书本的新例子。'''
QREVIEW='''独立解答选择题并检查唯一正确选项（correct为0基）、逐项反馈和必要前置。before_question仅含暂停前实际内容，未来解释没有提供。新条件下迁移推理是有效的，不能把以前例子的答案或题干已知值误判为泄题；仅在完全同样数据/代码的待求结论已给出时标泄题。检查无未定义行为/实现相关导致的歧义。指出具体错误和首个偏差，无问题则approved=true。'''
def compact_beat(b):return {k:v for k,v in b.items() if k!='frames'}|{'frames':[{k:v for k,v in f.items() if k not in ('nodes','edges')} for f in b['frames']]}
def review(source):
 p=OUT/(source['id']+'.json');invp=INVENTORY/(source['id']+'.json');auth=WORK/(source['id']+'.author.json')
 if not auth.exists() or not p.exists():return source['id']+' pending authorship'
 inv=json.loads(invp.read_text());d=normalize(json.loads(p.read_text()),source,inv);marker=p.with_suffix('.review.json');qmarker=p.with_suffix('.questions.json')
 if marker.exists() and qmarker.exists() and json.loads(marker.read_text()).get('sha256')==digest(p) and json.loads(marker.read_text()).get('inventory_sha256')==digest(invp) and json.loads(qmarker.read_text()).get('sha256')==digest(p):return source['id']+' lesson review cached'
 for attempt in range(4):
  coverage_check(d,inv)
  check=request(json.dumps(dict(inventory=public_inventory(inv),lecture={str(i):compact_beat(b) for i,b in enumerate(d['beats'])}),ensure_ascii=False),CHECK,REVIEW,reasoning_effort='medium',max_output_tokens=22000,timeout=900)
  checks=[];issues=list(check['issues'])
  if check['approved'] and not issues:
   for i,q in enumerate(d['checkpoints']):
    r=request(json.dumps(dict(question=q,before_question={str(j):compact_beat(d['beats'][j]) for j in range(q['after']+1)}),ensure_ascii=False),CHECK,QREVIEW,reasoning_effort='low',max_output_tokens=10000,timeout=600)
    checks.append(dict(r,gate=i));issues += ['checkpoint '+str(i)+': '+m for m in r['issues']]
  write(WORK/(source['id']+f'.lesson-audit-{attempt}.json'),dict(content=check,questions=checks))
  if check['approved'] and len(checks)==len(d['checkpoints']) and all(r['approved'] for r in checks) and not issues:
   write(p,d);sha=digest(p)
   write(marker,dict(approved=True,sha256=sha,excerpt_sha256=source['excerpt_sha256'],inventory_sha256=digest(invp),code_verified=True,verification='Inventory source audit and sandbox verification of every runnable example; independent full lecture and each question review.'))
   write(qmarker,dict(sha256=sha,approved=True,checks=checks));return source['id']+' lecture and '+str(len(checks))+' gates approved'
  print(source['id'],'lesson repair',attempt+1,issues,flush=True)
  patch=request(json.dumps(dict(inventory=public_inventory(inv),lecture=d,issues=issues),ensure_ascii=False),PATCH,'修正列出的实质问题，只返回需要替换的beats及其0基index；未改的不要返回。每个替换beat必须完整保留该处知识/例题覆盖并使用2–4个实际演算帧，旁白跟随画面，listing最多10行、每行70字符，active相对于当前listing从1开始。不要添加格式说明、占位语或元数据到教学旁白。如果选择题需改，checkpoints返回完整题组，否则空数组。不要改无问题内容。知识点ID、例号、variant_refs须指向当前真正讲解的内容；允许纠正误标，但全课覆盖不得丢失。若原帧某段太长可拆成4帧，不能只删除讲解。',reasoning_effort='medium',max_output_tokens=40000,timeout=900)
  for entry in patch['beats']:
   if entry['index'] not in range(len(d['beats'])):raise ValueError('Invalid patched index')
   # Tags must follow the actual content. The whole-lesson coverage check below
   # catches omissions without preserving an incorrectly assigned old tag.
   d['beats'][entry['index']]=entry['beat']
  if patch['checkpoints']:d['checkpoints']=patch['checkpoints']
  fix_highlights(d['beats']);d=normalize(d,source,inv);coverage_check(d,inv);write(p,d)
 raise RuntimeError(source['id']+' lecture requires further review')
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--ids',nargs='*');parser.add_argument('--workers',type=int,default=4);args=parser.parse_args()
 rows=[s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and (not args.ids or s['id'] in args.ids)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(review,s):s['id'] for s in rows}
  failed=[]
  for f in concurrent.futures.as_completed(jobs):
   try:print(f.result(),flush=True)
   except Exception as e:failed.append(jobs[f]);print('FAILED',jobs[f],type(e).__name__,str(e),flush=True)

 if failed:raise SystemExit('Failed sections: '+', '.join(failed))
