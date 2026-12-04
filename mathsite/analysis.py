"""Evidence-based summaries, not a claim of stable mastery or AI-reviewed reasoning."""
from .content import SKILLS

def summarize(rows, catalog=None):
    catalog = SKILLS if catalog is None else catalog
    latest, counts, pending = {}, {}, []
    for row in rows:
        if dict(row).get('grading_status')=='pending':
            pending.append(dict(row))
            continue
        qid = row['question_id']
        counts[qid] = counts.get(qid, 0) + 1
        latest[qid] = dict(row, repeated=counts[qid] > 1)
    skills = []
    for key, (name, scene, advice) in catalog.items():
        samples = [a for a in latest.values() if a['skill'] == key]
        wrong = [a for a in samples if not a['correct']]
        independent = [a for a in samples if a['correct'] and a['help']=='independent' and not a['hint_used'] and not a['repeated']]
        repeated = [a for a in samples if a['correct'] and a['repeated']]
        assisted = [a for a in samples if a['correct'] and (a['help']=='assisted' or a['hint_used'])]
        points = sum(a['points'] for a in samples)
        possible = sum(a['max_points'] for a in samples)
        pending_samples=[a for a in pending if a['skill']==key]
        if not samples and pending_samples:
            status, tone, priority = '手写证据待评阅', 'neutral', 3
            evidence = f'已提交 {len(pending_samples)} 份手写作答，尚未判断正确性；不按错误处理。'
        elif not samples:
            status, tone, priority = '尚未测到', 'neutral', 3
            evidence = '没有独立练习记录，不能判断是否存在知识盲点。'
        elif len(wrong) >= 2:
            status, tone, priority = '优先补充', 'danger', 0
            evidence = f'{len(wrong)} 道不同题的最近结果有误或明确表示暂时不会；先核对步骤，再用新题验证。'
        elif wrong:
            status, tone, priority = '待核对卡点', 'warning', 1
            evidence = '有一道题结果有误或明确表示暂时不会；暂不能确定是概念、建模还是运算问题。'
        elif assisted:
            status, tone, priority = '提示后完成', 'warning', 2
            evidence = '结果已正确，但包含借助提示或帮助的作答，需要独立变式验证。'
        elif repeated:
            status, tone, priority = '原题重做正确', 'warning', 2
            evidence = '包含已经看过反馈的原题重做；不视作新的独立掌握证据，需要未见过的变式。'
        elif len(independent) >= 2:
            status, tone, priority = '多题结果正确', 'good', 4
            evidence = '至少两道不同题自报独立完成且结果正确；解释与迁移仍需继续检验。'
        elif independent:
            status, tone, priority = '初步正确证据', 'good', 4
            evidence = '这次自报独立作答且结果正确；单题或选择题猜对不足以证明稳定掌握。'
        else:
            status, tone, priority = '独立性待确认', 'neutral', 2
            evidence = '结果正确，但帮助情况未记录；不视作独立掌握的证据。'
        skills.append(dict(id=key,name=name,scene=scene,advice=advice,status=status,tone=tone,
            priority=priority,evidence=evidence,tested=len(samples),points=points,possible=possible,
            percent=round(100*points/possible) if possible else None, samples=samples))
    total = sum(a['max_points'] for a in latest.values())
    earned = sum(a['points'] for a in latest.values())
    return dict(skills=skills, priorities=sorted(skills,key=lambda x:x['priority'])[:3],pending=pending,
        total_answers=len(rows), unique_questions=len({r['question_id'] for r in rows}), tested_skills=sum(bool(s['tested']) for s in skills),
        earned=earned,possible=total,percent=round(100*earned/total) if total else None)
