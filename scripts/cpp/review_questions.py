"""Separate arithmetic/uniqueness review of the final interactive questions.

Only original course scripts are sent. Textbook-source review and sandboxed
code verification remain separate requirements in review_course.py.
"""
import concurrent.futures
import hashlib
import json
from author_course import OUT, request, obj, arr, S, I, GATE, validate

CHECK=obj(dict(approved={'type':'boolean'},issues=arr(S)))
INSTRUCTIONS='''逐题独立作答并核对这组C++课程选择题。不要信任给定correct或feedback：先自行推导数值、代码输出、逻辑和边界，再核对0基correct，确认恰好一个选项符合题意、每项反馈与对应选项一致。特别检查分数运算、集合计数、较弱结论也成立而导致多选、以局部性质推出全局性质的错误。数学中的“至少”不能当“恰好”。若题目问最强下界，较弱下界就不是正确选项。允许用已讲规则推导新的例子；不要把运用已学规则误判为泄题。仅当题目具体数据的结论已经在after之前原样给出才标记泄题。按after的0基位置判断先后；若题干已经给出公式，不要求前文再次讲过。只报告实质错误，不挑风格。每个小节的每道题均返回一项，保留id和gate。'''

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def core(data):return hashlib.sha256(json.dumps({k:v for k,v in data.items() if k!='checkpoints'},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def batch(rows):
    materials=[]
    for path,data,sig in rows:
        materials.append(dict(id=data['id'],checkpoints={f'gate{i}':q for i,q in enumerate(data['checkpoints'])},beats=data['beats']))
    schema=obj({data['id']:obj(dict(gate0=CHECK,gate1=CHECK)) for _,data,_ in rows})
    result=request(json.dumps(materials,ensure_ascii=False),schema,INSTRUCTIONS,reasoning_effort='medium')
    for path,data,sig in rows:
        if digest(path)!=sig:continue
        checks=[dict(result[data['id']][f'gate{i}'],gate=i) for i in (0,1)]
        proof=path.with_suffix('.questions.json');base=path.with_suffix('.questions-base.json');marker=path.with_suffix('.review.json')
        if all(r['approved'] and not r['issues'] for r in checks):
            proof.write_text(json.dumps(dict(sha256=sig,approved=True,checks=checks),ensure_ascii=False))
            if base.exists():
                saved=json.loads(base.read_text())
                if saved['core']==core(data):
                    review=saved['review'];review.update(sha256=sig,question_review='Independent arithmetic, uniqueness and feedback audit');marker.write_text(json.dumps(review));base.unlink()
            print(data['id'],'questions verified',flush=True)
            continue
        issues=[issue for check in checks for issue in check['issues']]
        print(data['id'],'QUESTION REPAIR',issues,flush=True)
        revised=request(json.dumps(dict(lesson=data,required_fixes=issues),ensure_ascii=False),obj(dict(checkpoints=arr(GATE))),
            '仅修正两道选择题，不改讲解。先独立计算再填写correct与逐项feedback。保留正确的题，只改确有问题的题。每题三选项，正确索引0基，必须唯一；不得把较弱但仍成立的结论判错。after可移动以保证前置信息给足且具体答案尚未公布，两个after严格递增且小于最后一段索引。若更改数据，用小整数避免算错；反馈不自相矛盾。',reasoning_effort='medium')
        if digest(path)!=sig:continue
        old=json.loads(marker.read_text()) if marker.exists() else {}
        if old.get('sha256')==sig and old.get('approved'):
            base.write_text(json.dumps(dict(core=core(data),review=old)))
        data['checkpoints']=revised['checkpoints'];validate(data)
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2));proof.unlink(missing_ok=True)

def main():
    for round in range(4):
        rows=[]
        for path in sorted(OUT.glob('*-s[0-9][0-9].json')):
            sig=digest(path);proof=path.with_suffix('.questions.json');marker=path.with_suffix('.review.json');base=path.with_suffix('.questions-base.json')
            if proof.exists() and json.loads(proof.read_text()).get('sha256')==sig:continue
            data=json.loads(path.read_text());review=json.loads(marker.read_text()) if marker.exists() else {}
            if review.get('sha256')!=sig and not(base.exists() and json.loads(base.read_text())['core']==core(data)):continue
            rows.append((path,data,sig))
        if not rows:break
        print('Question audit round',round+1,'sections',len(rows),flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futures=[pool.submit(batch,rows[i:i+4]) for i in range(0,len(rows),4)]
            for f in concurrent.futures.as_completed(futures):
                try:f.result()
                except Exception as e:print('QUESTION AUDIT ERROR',type(e).__name__,str(e)[:200],flush=True)
if __name__=='__main__':main()
