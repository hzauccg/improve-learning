"""Independent source/logic review and real sandboxed execution of every example."""
import concurrent.futures,json,sys,time,hashlib
from pathlib import Path
from author_course import ROOT,OUT,request,obj,arr,S,GATE,SCHEMA,INSTRUCTIONS,validate
from source_plan import sources
from mathsite.cpp_runner import evaluate
AUDIT=obj(dict(approved={'type':'boolean'},issues=arr(S)))
AUDIT_INSTRUCTIONS='''你是C++课程审核员。核对教材片段与原创课程，检查：指定小节的重要规则是否都解释（不是只列标题），算法和复杂度的前置条件正确，例子数值/内存/指针/图边方向正确、没有未定义行为；所有动画帧与旁白一致；两道题只有唯一正确选项且反馈正确；每道题严格按after索引审核：只有beats[0:after+1]是题前内容，后面的beats不能视为题前泄题。检查题干的具体数据与具体答案是否已经原样出现，而不是检查解题所需规则是否讲过；用已经学过的规则解决新的实例本来就是合格的推理。问题必要信息在暂停前已经给足；可运行例子真正展示本节而非打印知识标题。不把运用已教规则解决新例子的迁移题误判为泄题；只有该题的具体结论已原样说出才算。教材可能过时或OCR有误，不要要求迎合错误原文：C++不能直接返回内建数组，但可返回std::array等对象。原创例子允许改动数值和输出格式，只需内部一致，不要求与原书逐字相同。只报告实质问题，不挑措辞。若报告泄题，必须指出题前beat索引、原话和题目相同的具体数据；仅有规则相同、方法同义不能判为泄题。不要把书的相邻小节内容当成本节必讲。若问题存在approved=false并给明确修正要求，否则true。'''
def audit(source):
    path=OUT/(source['id']+'.json');marker=path.with_suffix('.review.json')
    if not path.exists():return 'pending'
    data=json.loads(path.read_text());sig=hashlib.sha256(path.read_bytes()).hexdigest()
    notes_path=ROOT/'var/cpp-course/editor-notes.json'
    notes=json.loads(notes_path.read_text()).get(source['id'],[]) if notes_path.exists() else []
    notes_sig=hashlib.sha256(json.dumps(notes,ensure_ascii=False).encode()).hexdigest()
    if marker.exists():
        saved=json.loads(marker.read_text())
        if saved.get('sha256')==sig and saved.get('excerpt_sha256')==source['excerpt_sha256'] and saved.get('notes_sha256')==notes_sig:return 'cached'
    for attempt in range(5):
        try:validate(data)
        except ValueError as e:
            revised=request(json.dumps(dict(source=source,previous_lesson=data,required_fixes=[str(e)]),ensure_ascii=False),SCHEMA,INSTRUCTIONS)
            revised.update({k:v for k,v in source.items() if k!='text'});revised['version']='cpp-video-v1';data=revised;path.write_text(json.dumps(data,ensure_ascii=False,indent=2));continue
        run=evaluate(data['code'],data['stdin'])
        problems=[]
        if run['status']!='ok' or run.get('stdout','').split()!=data['stdout'].split():problems.append('代码执行与声明输出不一致：'+json.dumps(run,ensure_ascii=False))
        check=request(json.dumps(dict(source=source,lesson=data,editor_checks=notes),ensure_ascii=False),AUDIT,AUDIT_INSTRUCTIONS,reasoning_effort='medium')
        problems+=check['issues']
        if check['approved'] and not problems:
            path.write_text(json.dumps(data,ensure_ascii=False,indent=2));marker.write_text(json.dumps(dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),excerpt_sha256=source['excerpt_sha256'],notes_sha256=notes_sig,approved=True,code_verified=True),ensure_ascii=False));return 'approved'
        print(source['id'],'repair',attempt+1,problems,flush=True)
        if problems and all(any(word in p for word in ('泄露','泄题','检查点','检查题','checkpoint','选项','correct','第1道题','第2道题','第二道题','第一道题','第1题','第2题')) for p in problems):
            gates=request(json.dumps(dict(beats=data['beats'],old_checkpoints=data['checkpoints'],issues=problems),ensure_ascii=False),obj(dict(checkpoints=arr(GATE))),
                '设计两道启发式选择题，检查该课程推导的关键转折。不要改讲解。每题3选项、唯一正确选项与逐项反馈。after是0基索引，可自由选两个递增位置，范围为0到倒数第二段。必须选结论尚未出现、但必要信息已给出的位置。题目必须给出一个新的具体数据、短代码、图结构或条件变化，不能问定义复述。正确选项应是推导出的新具体结果或带明确条件的新推论，不能抄写讲解的规则原话。禁止沿用旧检查题的问题。题目目标须由学生推导，不能把前文已给出的同一个例子的结果再问一遍。可以让学生预测改变条件/数据后的结果，但不要求尚未讲过的语法。只输出checkpoints。')
            data['checkpoints']=gates['checkpoints'];path.write_text(json.dumps(data,ensure_ascii=False,indent=2));continue

        revised=request(json.dumps(dict(source=source,previous_lesson=data,required_fixes=problems),ensure_ascii=False),SCHEMA,INSTRUCTIONS+'\n这是修订：务必修正列出的问题，保留已正确内容。')
        revised.update({k:v for k,v in source.items() if k!='text'});revised['version']='cpp-video-v1';data=revised
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    return 'needs_review'
if __name__=='__main__':
    if '--approved-source-transfer' not in sys.argv:raise SystemExit('Explicit approval required')
    selected=set(sys.argv[1:])-{'--approved-source-transfer'}
    rows=[s for s in sources() if not selected or s['id'] in selected]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for future in concurrent.futures.as_completed([pool.submit(audit,s) for s in rows]):
            try:print(future.result(),flush=True)
            except Exception as e:print('REVIEW ERROR',type(e).__name__,flush=True)
