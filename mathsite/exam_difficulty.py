"""Versioned, provisional question difficulty; never a measured pass rate."""
import json
import math
import re

VERSION = 'paper-marks-v2'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS exam_difficulty (
 question_id TEXT PRIMARY KEY REFERENCES exam_questions(id),
 source_revision TEXT NOT NULL, rubric_version TEXT NOT NULL,
 score INTEGER CHECK(score BETWEEN 1 AND 10),
 basis_json TEXT NOT NULL, features_json TEXT NOT NULL,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS exam_difficulty_score ON exam_difficulty(score,question_id);
'''
SORTS = {'': '原卷顺序', 'difficulty_asc': '难度：从易到难', 'difficulty_desc': '难度：从难到易'}
MARK_BANDS = ((1, 1), (2, 2), (3, 3), (4, 4), (6, 5), (8, 6), (10, 7), (12, 8), (14, 9))
KNOWN_MARK_STATUSES = {'分值已核实', 'source'}

# Each feature is counted once. Labels describe demand without quoting answers
# or suggesting the auxiliary construction needed to solve a particular task.
DEMANDS = (
    ('proof', 1.0, r'求证|证明|说明理由', '包含证明或理由说明任务'),
    ('cases', 1.0, r'分类讨论|分情况|是否存在|若存在|所有可能|分别讨论', '涉及存在性判断或分类讨论'),
    ('parameter', .7, r'取值范围|关于.{0,8}的(?:方程|函数)|含参数|参数.{0,8}(?:值|范围)', '涉及参数条件或取值范围'),
    ('optimize', .8, r'最[大小]值|最[大小]面积|最[大小]利润|最短|最省|最少.{0,6}费用', '涉及最值或优化任务'),
    ('dynamic', .7, r'动点|运动|折叠|翻折|旋转.{0,12}(?:得到|至|到)|沿.{0,12}平移', '涉及图形运动或位置变化'),
    ('explore', .8, r'探究|猜想|推广|问题拓展|规律|一般结论', '涉及规律探索或结论推广'),
    ('new_definition', 1.0, r'新定义|定义.{0,30}为|规定.{0,20}运算|阅读理解', '涉及新定义或陌生规则'),
)
TOPIC_DEMANDS = {
    'g:quadratic-function': .9, 'g:geometry': .9,
    'g:circle': .6, 'g:similarity': .6,
    'g:auxiliary-circle': 1.2,
}


def level(score):
    if score is None:
        return '待评定'
    return ('基础', '较易', '中等', '较难', '挑战')[(score - 1) // 2]


def content_estimate(question):
    """Auxiliary content estimate for missing marks and same-mark ordering.

    Only task text and curated knowledge mappings contribute. Missing solutions
    do not make a question easier; text length, image count and exam marks do not
    contribute either. This is a heuristic, not a teacher-reviewed measurement.
    """
    if question.get('missing') or not question.get('stemText', '').strip():
        return dict(score=None, basis=['题干缺失或歧义待核，暂不评定难度'], features={})
    text = question['stemText']
    topics = set(question.get('topicIds', []))
    # Several IDs can describe the same small section (e.g. a theorem's
    # properties and criterion); grouping prevents inflated cross-topic counts.
    groups = {key.rsplit('.', 1)[0] for key in question.get('knowledgeIds', [])}
    # Transcribed exponents such as a ^(3) are not subquestion numbers.
    numbered_text = re.sub(r'\^\s*\(\s*\d+\s*\)', '', text)
    parts = set(re.findall(r'(?<![\w^])[（(]\s*([1-9])\s*[)）]', numbered_text))
    if '1' not in parts:
        parts = set()
    # Relations are a capped signal of multi-condition reasoning, not text length.
    main_text = re.split(r'(?:^|\s)A\s*[.．、]', text, maxsplit=1)[0]
    relations = len(re.findall(r'[=＝∥⊥≌∽≤≥<>＜＞]', main_text))
    features = dict(knowledge_groups=len(groups), subquestions=len(parts), relations=relations)
    base = {'选择题': 1.0, '填空题': 1.2, '解答题': 1.6}.get(question['type'], 1.0)
    basis = ['按题干任务与已核知识点预估']
    total = base
    if len(groups) > 1:
        total += min(1.8, (len(groups) - 1) * .6)
        basis.append(f'关联 {len(groups)} 组知识内容（相近知识点已合并）')
    if len(parts) > 1:
        total += min(1.0, (len(parts) - 1) * .4)
        basis.append(f'题干包含 {len(parts)} 个编号小问')
    for name, weight, pattern, label in DEMANDS:
        found = bool(re.search(pattern, text))
        # Curated topic mapping also catches tasks whose printed text is terse.
        found |= (name == 'new_definition' and 'g:new-definition' in topics)
        found |= (name == 'explore' and 'g:patterns' in topics)
        found |= (name == 'optimize' and 'g:shortest-path' in topics)
        features[name] = found
        if found:
            total += weight
            basis.append(label)
    # Do not double-count the demand already represented by a matching topic.
    composite = topics & TOPIC_DEMANDS.keys()
    if composite:
        total += min(1.4, sum(TOPIC_DEMANDS[key] for key in composite))
        basis.append('关联几何或函数综合专题')
    if relations >= 6 and (composite or features['proof']):
        total += min(1.0, (relations - 3) * .1)
        basis.append('题干包含多组数学关系条件')
    if 'g:linear-model' in topics:
        total += .6
        basis.append('涉及实际情境建模')
    features['raw_score'] = round(total, 2)
    return dict(score=max(1, min(10, int(total + .5))), basis=basis, features=features)


def estimate(question):
    content = content_estimate(question)
    if content['score'] is None:
        return content
    marks = question.get('score')
    known = (type(marks) in (int, float) and math.isfinite(marks) and marks > 0
             and question.get('scoreStatus') in KNOWN_MARK_STATUSES)
    features = dict(content['features'], content_score=content['score'],
                    paper_marks=marks if known else None,
                    method='paper-marks' if known else 'content-fallback')
    if not known:
        return dict(score=content['score'], features=features,
                    basis=['原卷单题分值缺失或未核实，暂用题干规则辅助预估；未将缺失分值当作零分'] + content['basis'])
    score = next((value for upper, value in MARK_BANDS if marks <= upper), 10)
    basis = [f'原题资料标注的单题分值为 {marks:g} 分，作为主要难度依据',
             f'按原卷分值区间换算为难度 {score}/10',
             f'题干辅助预估为 {content["score"]}/10，仅用于原卷分值相同的题目排序，不改变上述难度分']
    return dict(score=score, basis=basis, features=features)


def refresh_ratings(db):
    """Only rerate new/changed questions or a new rubric; leave attempts intact."""
    rows = db.execute('''SELECT q.* FROM exam_questions q
        LEFT JOIN exam_difficulty d ON d.question_id=q.id
        WHERE d.question_id IS NULL OR d.source_revision!=q.revision OR d.rubric_version!=?''', (VERSION,)).fetchall()
    if not rows:
        return
    with db:
        for row in rows:
            rating = estimate(json.loads(row['source_json']))
            db.execute('''INSERT INTO exam_difficulty(question_id,source_revision,rubric_version,score,basis_json,features_json)
                VALUES(?,?,?,?,?,?) ON CONFLICT(question_id) DO UPDATE SET
                source_revision=excluded.source_revision,rubric_version=excluded.rubric_version,
                score=excluded.score,basis_json=excluded.basis_json,features_json=excluded.features_json,
                updated_at=CURRENT_TIMESTAMP''',
                (row['id'], row['revision'], VERSION, rating['score'],
                 json.dumps(rating['basis'], ensure_ascii=False), json.dumps(rating['features'], ensure_ascii=False)))


def public_rating(row):
    if row is None or row['difficulty_version'] is None:
        return None
    features=json.loads(row['difficulty_features'])
    return dict(score=row['difficulty_score'], label=level(row['difficulty_score']),
                basis=json.loads(row['difficulty_basis']), version=row['difficulty_version'], estimated=True,
                method=features.get('method'), paper_marks=features.get('paper_marks'))
