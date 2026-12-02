"""Source-backed exam catalog and private, immutable real-exam attempts."""
import hashlib
import json
import re
import secrets
from functools import lru_cache
from pathlib import Path
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for, send_from_directory
from .db import connect, get_db
from . import ink, assistant
from . import exam_difficulty

ROOT = Path(__file__).resolve().parents[1] / 'docs/初中数学/exams'
bp = Blueprint('real', __name__, url_prefix='/real')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS exam_imports (fingerprint TEXT PRIMARY KEY, imported_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS exam_papers (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, source_file TEXT NOT NULL, sha256 TEXT NOT NULL,
 total_score REAL NOT NULL, source_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exam_knowledge (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, scope TEXT NOT NULL, chapter INTEGER,
 sort_order INTEGER NOT NULL, source_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exam_questions (
 id TEXT PRIMARY KEY, paper_id TEXT NOT NULL REFERENCES exam_papers(id), number INTEGER NOT NULL,
 type TEXT NOT NULL, chapter_id TEXT REFERENCES exam_knowledge(id), primary_id TEXT REFERENCES exam_knowledge(id),
 score REAL, missing INTEGER NOT NULL, correct_choice TEXT, revision TEXT NOT NULL,
 source_json TEXT NOT NULL, UNIQUE(paper_id,number)
);
CREATE TABLE IF NOT EXISTS exam_question_knowledge (
 question_id TEXT NOT NULL REFERENCES exam_questions(id), knowledge_id TEXT NOT NULL REFERENCES exam_knowledge(id),
 basis_json TEXT NOT NULL, PRIMARY KEY(question_id,knowledge_id)
);
CREATE INDEX IF NOT EXISTS exam_knowledge_questions ON exam_question_knowledge(knowledge_id,question_id);
CREATE INDEX IF NOT EXISTS exam_question_chapter ON exam_questions(chapter_id,paper_id,number);
CREATE TABLE IF NOT EXISTS exam_sessions (
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), plan TEXT NOT NULL,
 filters TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, completed_at TEXT
);
CREATE TABLE IF NOT EXISTS exam_attempts (
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES exam_sessions(id), user_id INTEGER NOT NULL REFERENCES users(id),
 question_id TEXT NOT NULL REFERENCES exam_questions(id), question_snapshot TEXT NOT NULL,
 response TEXT NOT NULL, reasoning TEXT NOT NULL, confidence TEXT NOT NULL, help TEXT NOT NULL,
 hint_used INTEGER NOT NULL DEFAULT 0, grading_status TEXT NOT NULL, correct INTEGER, earned REAL, max_score REAL,
 self_review TEXT, reviewed_at TEXT, ink_submission_id INTEGER NOT NULL REFERENCES ink_submissions(id),
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(session_id,question_id)
);
CREATE INDEX IF NOT EXISTS exam_attempt_owner ON exam_attempts(user_id,question_id,id);
'''

def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)

@lru_cache(maxsize=8)
def catalog_bytes(path, modified):
    return Path(path).read_bytes()

def import_catalog(path):
    source=ROOT/'data/exams.json'
    raw=catalog_bytes(str(source),source.stat().st_mtime_ns)
    data=json.loads(raw)
    supplement=ROOT/'data/exams-shenzhen-grade8.json'
    if supplement.exists():
        extra_raw=catalog_bytes(str(supplement),supplement.stat().st_mtime_ns)
        extra=json.loads(extra_raw)
        data['papers']+=extra['papers']
        data['items']+=extra.get('items',[])
        data['chapters']+=extra.get('chapters',[])
        raw+=b'\0shenzhen-grade8\0'+extra_raw
    fingerprint=hashlib.sha256(raw).hexdigest()
    db=connect(path)
    try:
        db.executescript(SCHEMA)
        db.executescript(exam_difficulty.SCHEMA)
        current=db.execute('SELECT fingerprint FROM exam_imports ORDER BY rowid DESC LIMIT 1').fetchone()
        if current and current['fingerprint']==fingerprint:
            exam_difficulty.refresh_ratings(db)
            return
        with db:
            db.execute('BEGIN IMMEDIATE')
            for item in data['items']+data['chapters']:
                db.execute('''INSERT INTO exam_knowledge VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,scope=excluded.scope,chapter=excluded.chapter,sort_order=excluded.sort_order,source_json=excluded.source_json''',
                    (item['id'],item['title'],item['scope'],item.get('chapter'),item.get('order',10000),dump(item)))
            for paper in data['papers']:
                metadata={k:v for k,v in paper.items() if k!='questions'}
                db.execute('''INSERT INTO exam_papers VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,source_file=excluded.source_file,sha256=excluded.sha256,total_score=excluded.total_score,source_json=excluded.source_json''',
                    (paper['id'],paper['name'],paper['sourceFile'],paper['sha256'],paper['totalScore'],dump(metadata)))
                for q in paper['questions']:
                    answer=re.match(r'^\s*([ABCD])(?:\s|【|$|[.．、])',q['answerText']) if q['type']=='选择题' else None
                    correct=answer[1] if answer and not q['missing'] else None
                    revision=hashlib.sha256(dump(q).encode()).hexdigest()
                    db.execute('''INSERT INTO exam_questions VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                        type=excluded.type,chapter_id=excluded.chapter_id,primary_id=excluded.primary_id,score=excluded.score,
                        missing=excluded.missing,correct_choice=excluded.correct_choice,revision=excluded.revision,source_json=excluded.source_json''',
                        (q['id'],paper['id'],q['number'],q['type'],q.get('chapterId'),q.get('primaryId'),q['score'],int(q['missing']),correct,revision,dump(q)))
                    db.execute('DELETE FROM exam_question_knowledge WHERE question_id=?',(q['id'],))
                    for target in set(q['knowledgeIds']+q['topicIds']):
                        db.execute('INSERT INTO exam_question_knowledge VALUES(?,?,?)',(q['id'],target,dump([m for m in q['mapping'] if m['target']==target])))
            db.execute('INSERT OR REPLACE INTO exam_imports(fingerprint) VALUES(?)',(fingerprint,))
        exam_difficulty.refresh_ratings(db)
    finally:
        db.close()

def question(row):
    q=json.loads(row['source_json'])
    q.update(revision=row['revision'],correct=row['correct_choice'],title=row['paper_name']+' · 第 '+str(q['number'])+' 题',paperSource=dict(file=row['paper_source'],sha256=row['paper_sha']))
    rating=row if 'difficulty_score' in row.keys() else get_db().execute('''
        SELECT score difficulty_score,basis_json difficulty_basis,rubric_version difficulty_version,features_json difficulty_features
        FROM exam_difficulty WHERE question_id=? AND source_revision=?''',(q['id'],row['revision'])).fetchone()
    q['difficulty']=exam_difficulty.public_rating(rating)
    return q

def public_question(q):
    result={k:q[k] for k in ('id','revision','title','type','stemHtml','stemText','knowledgeIds','topicIds','chapterId','score')}
    result.update({k:q[k] for k in ('answerStatus','sourceUrl','contentNote') if k in q})
    if 'difficulty' in q:result['difficulty']=q['difficulty']
    return result

def rendered(html):
    # Both extractors produce sanitized HTML with archived local media.
    return re.sub(r'src="media/(p\d+/image\d+\.jpeg)"',lambda m:'src="'+url_for('real.image',name=m[1])+'"',html)

def filters_from(values):
    result={k:values.get(k,'') for k in ('chapter','knowledge','paper','type','collection','year','semester','examType','sort')}
    db=get_db()
    for key,table in (('chapter','exam_knowledge'),('knowledge','exam_knowledge'),('paper','exam_papers')):
        if result[key] and not db.execute('SELECT 1 FROM '+table+' WHERE id=?',(result[key],)).fetchone():abort(400)
    if result['type'] not in ('','选择题','填空题','解答题'):abort(400)
    if result['collection'] not in ('','shenzhen-grade8-2024-2026'):abort(400)
    if result['year'] not in ('','2024','2025','2026'):abort(400)
    if result['semester'] not in ('','上','下'):abort(400)
    if result['examType'] not in ('','期中','期末'):abort(400)
    if result['sort'] not in exam_difficulty.SORTS:abort(400)
    return result

def catalog_page(values):
    try:return max(1,int(values.get('page',1)))
    except (TypeError,ValueError):abort(400)


def catalog_return_url(row):
    saved=json.loads(row['filters'])
    # Build a local URL from this round's snapshot, never a shared last-visited
    # URL: separate tabs and older rounds must keep their own selection.
    values={key:saved[key] for key in filters_from({}) if saved.get(key)}
    page=catalog_page(saved)
    if page>1:values['page']=page
    return url_for('real.catalog',**values)


def candidates(filters):
    where=['q.missing=0'];args=[]
    for key,column in (('chapter','chapter_id'),('paper','paper_id'),('type','type')):
        if filters[key]:where.append('q.'+column+'=?');args.append(filters[key])
    if filters['knowledge']:
        where.append('EXISTS(SELECT 1 FROM exam_question_knowledge l WHERE l.question_id=q.id AND l.knowledge_id=?)');args.append(filters['knowledge'])
    for key,field in (('collection','collection'),('year','examYear'),('semester','semester'),('examType','examType')):
        if filters.get(key):
            where.append("CAST(json_extract(p.source_json,'$."+field+"') AS TEXT)=?");args.append(filters[key])
    order='q.paper_id,q.number'
    if filters.get('sort'):
        direction={'difficulty_asc':'ASC','difficulty_desc':'DESC'}[filters['sort']]
        order=f'''d.score IS NULL,d.score {direction},difficulty_marks IS NULL,difficulty_marks {direction},
            difficulty_content {direction},q.paper_id,q.number'''
    return get_db().execute('''SELECT q.*,p.name paper_name,p.source_file paper_source,p.sha256 paper_sha,
        d.score difficulty_score,d.basis_json difficulty_basis,d.rubric_version difficulty_version,d.features_json difficulty_features,
        json_extract(d.features_json,'$.paper_marks') difficulty_marks,json_extract(d.features_json,'$.content_score') difficulty_content
        FROM exam_questions q JOIN exam_papers p ON p.id=q.paper_id
        LEFT JOIN exam_difficulty d ON d.question_id=q.id AND d.source_revision=q.revision
        WHERE '''+' AND '.join(where)+' ORDER BY '+order,args).fetchall()

def owned(sid):
    row=get_db().execute('SELECT * FROM exam_sessions WHERE id=? AND user_id=?',(sid,g.user['id'])).fetchone()
    if row is None:abort(404)
    return row

def progress(row):
    plan=json.loads(row['plan'])
    answers={a['question_id']:a for a in get_db().execute('SELECT * FROM exam_attempts WHERE session_id=? AND user_id=?',(row['id'],g.user['id']))}
    return plan,answers,[q for q in plan if q['id'] not in answers]

def workspace(sid,q):
    from .exam_figures import figure_board
    return ink.workspace(get_db(),g.user['id'],'real:'+sid+':'+q['id'],q,figure_board(q['stemHtml']))

def ink_config(ws):
    return dict(ink.state(ws),user_id=g.user['id'],background=json.loads(ws['background']),url=url_for('ink_draft',id=ws['id']),csrf=session['csrf'],context=ws['context'])

def ai_config(sid,q):
    return assistant.widget({'kind':'real','exam_session_id':sid,'question_id':q['id']},q['title'])

def associations(q):
    ids=q['knowledgeIds']+q['topicIds']+[q['chapterId']]
    return [get_db().execute('SELECT id,title,scope FROM exam_knowledge WHERE id=?',(id,)).fetchone() for id in ids]

@bp.before_request
def auth():
    if not g.user:return redirect(url_for('login'))

@bp.get('/')
def catalog():
    filters=filters_from(request.args);rows=candidates(filters);db=get_db()
    page=catalog_page(request.args)
    page=min(page,max(1,(len(rows)+19)//20))
    attempts={r['question_id']:r['n'] for r in db.execute('SELECT question_id,count(*) n FROM exam_attempts WHERE user_id=? GROUP BY question_id',(g.user['id'],))}
    chapters=db.execute("SELECT * FROM exam_knowledge WHERE scope='chapter' AND chapter>0 ORDER BY sort_order").fetchall()
    knowledge=db.execute("SELECT k.*,count(l.question_id) n FROM exam_knowledge k JOIN exam_question_knowledge l ON l.knowledge_id=k.id GROUP BY k.id ORDER BY k.sort_order,k.id").fetchall()
    counts=db.execute('SELECT count(*) n,sum(missing) missing FROM exam_questions').fetchone()
    recent=db.execute('SELECT * FROM exam_sessions WHERE user_id=? ORDER BY created_at DESC,rowid DESC LIMIT 8',(g.user['id'],)).fetchall()
    selected=[question(r) for r in rows[(page-1)*20:page*20]]
    return render_template('real_catalog.html',filters=filters,questions=selected,previews={q['id']:rendered(q['stemHtml']) for q in selected},total=len(rows),page=page,pages=max(1,(len(rows)+19)//20),
        chapters=chapters,knowledge=knowledge,papers=db.execute('SELECT * FROM exam_papers ORDER BY id').fetchall(),counts=counts,attempts=attempts,recent=recent,sorts=exam_difficulty.SORTS)

@bp.post('/start')
def start():
    filters=filters_from(request.form);rows=candidates(filters);qid=request.form.get('question_id')
    if qid:rows=[r for r in rows if r['id']==qid]
    if not rows:abort(400,description='当前筛选没有可练习的完整题目。')
    counts={r['question_id']:r['n'] for r in get_db().execute('SELECT question_id,count(*) n FROM exam_attempts WHERE user_id=? GROUP BY question_id',(g.user['id'],))}
    if filters['sort']:
        # Stable sort preserves the selected difficulty order within equal attempt counts.
        rows=sorted(rows,key=lambda r:counts.get(r['id'],0))[:6]
    else:
        rows=sorted(rows,key=lambda r:(counts.get(r['id'],0),{'选择题':0,'填空题':1,'解答题':2}[r['type']],r['paper_id'],r['number']))[:6]
    filters['page']=catalog_page(request.form)
    sid=secrets.token_urlsafe(16)
    with get_db() as db:db.execute('INSERT INTO exam_sessions(id,user_id,plan,filters) VALUES(?,?,?,?)',(sid,g.user['id'],dump([question(r) for r in rows]),dump(filters)))
    return redirect(url_for('real.solve',sid=sid))

@bp.route('/session/<sid>',methods=['GET','POST'])
def solve(sid):
    row=owned(sid);plan,answers,todo=progress(row)
    if request.method=='POST' and request.form.get('question_id') in answers:
        return redirect(url_for('real.feedback',sid=sid,qid=request.form['question_id']))
    if not todo:return redirect(url_for('real.result',sid=sid))
    q=todo[0];ws=workspace(sid,q)
    if request.method=='POST':
        if request.form.get('question_id')!=q['id']:abort(409,description='题目顺序已变化，请刷新。')
        response=request.form.get('response','').strip();reasoning=request.form.get('reasoning','').strip()
        confidence=request.form.get('confidence','unknown');help_=request.form.get('help','unknown')
        if len(response)>10000 or len(reasoning)>10000 or confidence not in ('high','medium','low','unknown') or help_ not in ('independent','assisted','unknown'):abort(400)
        if q['correct'] and response not in ('A','B','C','D','unsure'):abort(400,description='请选择一个选项，或选择暂时不会。')
        doc=ink.validate_doc(request.form.get('ink_document',ws['draft_document']))
        if not response and not reasoning and not doc['strokes']:abort(400,description='请留下文字或笔迹，也可以填“暂时不会”。')
        with get_db() as db:
            db.execute('BEGIN IMMEDIATE')
            # Check the attempt again under the lock: network retries cannot overwrite work.
            existing=db.execute('SELECT id FROM exam_attempts WHERE session_id=? AND question_id=?',(sid,q['id'])).fetchone()
            if not existing:
                latest=db.execute('SELECT version FROM ink_workspaces WHERE id=?',(ws['id'],)).fetchone()[0]
                if request.form.get('ink_version') is not None and request.form['ink_version']!=str(latest):abort(409,description='另一窗口保存了新草稿，请刷新并核对后提交。')
                iid=ink.save_snapshot(db,g.user['id'],ws,doc,dict(response=response,reasoning=reasoning,confidence=confidence,help=help_),request.form.get('ink_token') or secrets.token_hex(24))
                correct=int(response==q['correct']) if q['correct'] else None
                hint=db.execute("SELECT 1 FROM ai_conversations c JOIN ai_messages m ON m.conversation_id=c.id WHERE c.user_id=? AND c.context_key=? AND m.role='assistant'",(g.user['id'],'real:'+sid+':'+q['id'])).fetchone() is not None
                db.execute('''INSERT INTO exam_attempts(session_id,user_id,question_id,question_snapshot,response,reasoning,confidence,help,hint_used,grading_status,correct,earned,max_score,ink_submission_id)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(sid,g.user['id'],q['id'],dump(q),response,reasoning,confidence,help_,int(hint),'graded' if correct is not None else 'pending',correct,q['score']*correct if correct is not None and q['score'] is not None else None,q['score'],iid))
                if len(answers)+1==len(plan):db.execute('UPDATE exam_sessions SET completed_at=CURRENT_TIMESTAMP WHERE id=?',(sid,))
        return redirect(url_for('real.feedback',sid=sid,qid=q['id']))
    return render_template('real_question.html',q=public_question(q),links=associations(q),choice=bool(q['correct']),stem=rendered(q['stemHtml']),sid=sid,index=len(answers),count=len(plan),ink_config=ink_config(ws),assistant_config=ai_config(sid,q),return_catalog_url=catalog_return_url(row))

@bp.route('/session/<sid>/feedback/<qid>',methods=['GET','POST'])
def feedback(sid,qid):
    row=owned(sid);db=get_db();answer=db.execute('SELECT * FROM exam_attempts WHERE session_id=? AND question_id=? AND user_id=?',(sid,qid,g.user['id'])).fetchone()
    if answer is None:abort(404)
    if request.method=='POST':
        value=request.form.get('self_review')
        if value not in ('understood','partial','stuck'):abort(400)
        with db:db.execute('UPDATE exam_attempts SET self_review=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=?',(value,answer['id']))
        return redirect(url_for('real.feedback',sid=sid,qid=qid))
    q=json.loads(answer['question_snapshot'])
    versions=db.execute('''WITH RECURSIVE versions AS (SELECT * FROM ink_submissions WHERE id=? AND user_id=?
        UNION ALL SELECT s.* FROM ink_submissions s JOIN versions v ON s.parent_id=v.id WHERE s.user_id=?) SELECT * FROM versions ORDER BY id''',(answer['ink_submission_id'],g.user['id'],g.user['id'])).fetchall()
    return render_template('real_feedback.html',q=q,links=associations(q),stem=rendered(q['stemHtml']),solution=rendered(q['answerHtml']),answer=answer,sid=sid,return_catalog_url=catalog_return_url(row),
        ink_versions=[dict(v,has_ink=bool(json.loads(v['document'])['strokes'])) for v in versions],assistant_config=ai_config(sid,q))

@bp.get('/session/<sid>/result')
def result(sid):
    row=owned(sid);plan,answers,todo=progress(row)
    return render_template('real_result.html',sid=sid,plan=plan,answers=answers,todo=todo,return_catalog_url=catalog_return_url(row))

@bp.get('/media/<path:name>')
def image(name):
    if not re.fullmatch(r'p\d{2}/image\d+\.jpeg',name):abort(404)
    return send_from_directory(ROOT/'media',name,max_age=86400)

def report_data(user_id):
    rows=get_db().execute('SELECT * FROM exam_attempts WHERE user_id=? ORDER BY id',(user_id,)).fetchall()
    first={};entries=[]
    for row in rows:
        q=json.loads(row['question_snapshot']);entry=dict(row,q=q);entries.append(entry);first.setdefault(q['id'],entry)
    weighted=[a for a in first.values() if a['grading_status']=='graded' and a['max_score'] is not None]
    possible=sum(a['max_score'] for a in weighted);earned=sum(a['earned'] for a in weighted)
    gaps={}
    for a in first.values():
        if a['correct']==0 or a['self_review'] in ('stuck','partial'):
            key=a['q']['primaryId']
            if key:
                if key not in gaps:
                    name=get_db().execute('SELECT title FROM exam_knowledge WHERE id=?',(key,)).fetchone()['title']
                    gaps[key]=dict(id=key,name=name,wrong=0,self_reported=0)
                gaps[key]['wrong']+=int(a['correct']==0)
                gaps[key]['self_reported']+=int(a['self_review'] in ('stuck','partial'))
    return dict(total=len(rows),pending=sum(a['grading_status']=='pending' for a in rows),possible=possible,earned=earned,
        rate=round(100*earned/possible,1) if possible else None,unknown_scores=sum(a['grading_status']=='graded' and a['max_score'] is None for a in first.values()),
        gaps=list(gaps.values()),entries=list(reversed(entries[-30:])))

def export_data(user_id):
    return [dict(r,question_snapshot=json.loads(r['question_snapshot'])) for r in get_db().execute('SELECT * FROM exam_attempts WHERE user_id=? ORDER BY id',(user_id,))]

def skill_catalog(db):
    return {r['id']:(r['title'],None,'先核对原卷解析中的首个分歧，再选一道同知识点的新题独立验证。') for r in db.execute("SELECT * FROM exam_knowledge WHERE scope!='chapter'")}

def init_app(app):
    import_catalog(app.config['DATABASE'])
    app.register_blueprint(bp)
