"""Resumable textbook-aligned introductory course production (approved source transfer).

Raw source, private reference solutions, audits, audio and videos remain in var/.
Run inventory before authoring; never publish an unreviewed extraction.
"""
import argparse,concurrent.futures,copy,hashlib,json,re,sys,time,os
from pathlib import Path
from author_course import ROOT,OUT,request,obj,arr,S,I,GATE,validate
from source_plan import sources
from api_errors import CreditBalanceError
from textbook_source import example_ids
BOOK=os.environ.get('CCF_TEXTBOOK_BOOK','intro')
if BOOK not in ('intro','basic'):raise ValueError('Unsupported textbook')
WORK=ROOT/('var/cpp-course/'+BOOK+'-rebuild');INVENTORY=WORK/'inventory';INVENTORY.mkdir(parents=True,exist_ok=True)
ENUM=lambda *choices:{'type':'string','enum':list(choices)}
KNOWLEDGE=obj(dict(id=S,title=S,explanation=S,anchor=S,page=I))
CASE=obj(dict(input=S,output=S,label=S,numeric={'type':'boolean'}))
VARIANT=obj(dict(name=S,code=S,stdin=S,expected_output=S,mode=ENUM('run','compile_error','undefined_demo'),note=S))
EXAMPLE=obj(dict(id=S,label=S,title=S,page=I,prompt=S,reasoning=S,variants=arr(VARIANT)))
EXAMPLE['properties']['variants']['minItems']=1
TASK=obj(dict(category=ENUM('练习','实验与思考'),source_label=S,title=S,page=I,prompt=S,input=S,output=S,starter=S,assessment=ENUM('automatic','observation'),review_guide=S,cases=arr(CASE),reference_code=S,skills=arr(S)))
INVENTORY_SCHEMA=obj(dict(knowledge=arr(KNOWLEDGE),examples=arr(EXAMPLE),exercises=arr(TASK),edition_notes=arr(S)))
INVENTORY_INSTRUCTIONS='''依据用户提供的CCF入门篇本节原文，制作完整且逐项可核对的教学清单。严格保留原书知识点、例题、练习、实验、思考，不用原创题替换。只处理source标记的本节和附录，不增加相邻小节。expected_examples是必须全部出现的原例号，带星号、脚注例同样包含。
knowledge逐条覆盖原书规则/类型/语法/算法/边界，explanation用自己的话说明含义与依据，不只列标题，标出教材anchor与印刷page。附录B/C必须完整解释，旧平台位宽不能说成所有平台保证。
examples每例给完整题意、条件、输入输出和必要表格/图的文字坐标描述。保留源代码的数据、算法步骤、字符串和运算式；仅格式整理、补标准头文件、修复OCR或明确的教材错误。reasoning解释思路和关键步骤；variants逐个收录原书本例的不同实现/算法/有意对照，不能把多个程序合成一句“同理”。每variant代码为完整C++17程序，stdin用原书样例（没有时给小而有代表性的实际输入并在note注明演示数据），expected_output按所给代码真实计算。打印提示字符串保留；原书截图与代码冲突以代码为准，note解释。
故意语法错误的示例mode=compile_error，undefined_demo用于未初始化读取、未定义溢出、越界、危险或不终止的原例，不运行也不捏造唯一输出，expected_output写“无可移植的确定输出”并给解释。至少为这类例子附一个run的安全修正版（note明确修正，不伪称原代码）。实现相关结果如sizeof、字符编码、负数右移，note标明平台相关；安全代码运行允许expected_output按本站Clang/macOS环境int4,long8,指针8，不能把某次实测当标准规定。
exercises收录全部章内/节末“练习”每个题号（子问保留在同一题）、所有明确“实验”“思考”的独立任务。源代码阅读、填空、解释输出、合法性判断、自己举例都必须收录，不要只挑编程题。prompt必须自包含，包括读程序题的完整给定代码、选择项、图表数据、样例、限制；学生无需翻PDF。图可用清楚的坐标、表格文字还原；复杂版面在source_label注明对应页。page是印刷页。原题样例可保留，不能泄露正式解答。review_guide指出检查点而不给数值答案或整段解法。
客观编程题用automatic，cases给至少3组有效输入输出（固定值题1组），包含边界，原题没约束时input明确本站核验范围且不得改变题意；reference_code为正确完整独立解法，仅用于私有核验。输出无需提示文字时在output说明只输出数字/要求结果，不输出自造提示。numeric=true仅用于浮点数值输出，其他false。允许多个答案的题若无法用唯一输出公平核验，或随机/观察/开放题，设observation、cases空、reference_code空，用具体review_guide。原书故意去头文件/改变循环/比较输出的实验不能以报错判错。
starter不给出解法，编程题提供必要头文件main骨架；观察修改题给完整原程序用于修改。阅读判断题可用空main并提示把解答写在思考栏，不能虚构必须写程序。tasks.skills引用knowledge.id，至少一个。
保留原题全部条件、数据与次序，修正OCR需在edition_notes说明。不要用“详见原书”代替题目或知识。只返回JSON。'''

if BOOK=='basic':
 EXAMPLE['properties']['variants']['minItems']=0
 INVENTORY_SCHEMA['properties']['demonstration']=VARIANT
 INVENTORY_SCHEMA['required'].append('demonstration')
 INVENTORY_INSTRUCTIONS=INVENTORY_INSTRUCTIONS.replace('CCF入门篇','CCF基础篇')+"""
基础篇补充要求：只收录原文实际存在的练习；许多小节没有练习，允许exercises=[]，不要原创填充。章末总练习归在该章最后一节，skills应包含所涉及的本章知识，不误称都是末节知识。概念例题无原程序（如6.1–6.3数据结构举例）允许variants=[]，保持题意并讲清结构，不伪造原书程序。
另给demonstration一个完整安全的可运行补充程序，明确note='补充演示，非教材原例'；用具体输入/输出展示本节思想，只标准输入输出、不依赖文件。它仅用于无可运行原例时的在线探索，不替代原例。
文件章节原例可以在本次程序工作目录内自行创建原例输入文件后演示，保留原文件名/读写API，note注明为网站演示添加的文件准备；输出写进文件时可在末尾读取并打印该文件内容（明确展示的是文件内容）。不要读真实个人路径。文件题若网站不能收集所需文件，用observation并给出自行创建小型测试文件的方法与待核对步骤，不能偷偷把文件练习改成标准输入题。
内存地址只讲关系不固定数值；无效指针/释放后访问/越界/读未活动union成员等未定义示例不运行，补安全版本并解释；缺输出的函数或模板片段必须用演示main调用并标注补全。浮点、随机、地址输出不应按一次运行结果定对错。
"""

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):
 import tempfile,os
 with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,prefix=path.name+'.',suffix='.tmp',delete=False) as f:
  json.dump(value,f,ensure_ascii=False,indent=2);temporary=f.name
 os.replace(temporary,path)
def inventories(source,force=False):
 p=INVENTORY/(source['id']+'.json')
 if p.exists() and not force:return source['id']+' inventory cached'
 material=dict(source=source,expected_examples=example_ids(source['text']))
 schema=copy.deepcopy(INVENTORY_SCHEMA)
 if material['expected_examples']:schema['properties']['examples']['items']['properties']['id']=ENUM(*material['expected_examples'])
 schema['properties']['examples'].update(minItems=len(material['expected_examples']),maxItems=len(material['expected_examples']))
 for attempt in range(3):
  try:
   d=request(json.dumps(material,ensure_ascii=False),schema,INVENTORY_INSTRUCTIONS,reasoning_effort='low',max_output_tokens=45000,timeout=900)
   expected=material['expected_examples'];actual=[e['id'] for e in d['examples']]
   if actual!=expected:raise ValueError('Example coverage mismatch: '+repr((actual,expected)))
   if not d['knowledge']:raise ValueError('Missing knowledge')
   d.update(section=source['id'],chapter=source['chapter'],number=source['number'],title=source['title'],source_sha256=source['source_sha256'],excerpt_sha256=source['excerpt_sha256'])
   write(p,d);return source['id']+f" inventory {len(d['knowledge'])} rules, {len(d['examples'])} examples, {len(d['exercises'])} tasks"
  except CreditBalanceError:raise
  except Exception as e:
   print(source['id'],'inventory retry',attempt+1,type(e).__name__,str(e)[:200],flush=True)
 raise RuntimeError(source['id']+' extraction failed')

def main():
 parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['inventory']);parser.add_argument('--ids',nargs='*');parser.add_argument('--workers',type=int,default=4);parser.add_argument('--force',action='store_true');args=parser.parse_args()
 rows=[s for s in sources() if s['book']==BOOK and (BOOK!='intro' or s['chapter']!='intro-01') and (not args.ids or s['id'] in args.ids)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(inventories,s,args.force):s['id'] for s in rows}
  failed=[]
  for f in concurrent.futures.as_completed(jobs):
   try:print(f.result(),flush=True)
   except Exception as e:failed.append(jobs[f]);print('FAILED',jobs[f],str(e),flush=True)
 if failed:raise SystemExit('Failed sections: '+', '.join(failed))
if __name__=='__main__':main()
