"""Complete section-level video teaching with durable ordered thinking checkpoints."""
import hashlib,json,math,os,re
from pathlib import Path
from flask import Blueprint,abort,current_app,g,jsonify,redirect,render_template,request,session,url_for,send_file
from .db import get_db
from . import assistant
ROOT=Path(__file__).parent
bp=Blueprint('cpp_lessons',__name__,url_prefix='/cpp/lessons')
SCHEMA='''
CREATE TABLE IF NOT EXISTS cpp_video_answers (
 id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),section_id TEXT NOT NULL,
 fingerprint TEXT NOT NULL,gate INTEGER NOT NULL,choice INTEGER NOT NULL,correct INTEGER NOT NULL,
 feedback TEXT NOT NULL,snapshot TEXT NOT NULL,token TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,acknowledged_at TEXT,
 UNIQUE(user_id,token),UNIQUE(user_id,section_id,fingerprint,gate)
);
CREATE TABLE IF NOT EXISTS cpp_video_progress (
 user_id INTEGER NOT NULL REFERENCES users(id),section_id TEXT NOT NULL,fingerprint TEXT NOT NULL,
 position REAL NOT NULL DEFAULT 0,completed_at TEXT,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(user_id,section_id,fingerprint)
);
'''
def load_course():
    path=ROOT/'data/cpp-course.json'
    return json.loads(path.read_text()) if path.exists() else {'sections':{},'clips':{}}
COURSE=load_course()
def init_app(app):
    app.config.setdefault('CPP_MEDIA_DIR',os.environ.get('CPP_MEDIA_DIR',str(Path(app.config['DATABASE']).parent/'media/cpp')))
    app.register_blueprint(bp)
@bp.before_request
def auth():
    if not g.user:
        if request.is_json:return jsonify(error='登录已过期，请重新登录。'),401
        return redirect(url_for('login'))
def section_for(id):
    s=COURSE['sections'].get(id)
    if not s:abort(404)
    return s

def records(id):
    s=section_for(id)
    return get_db().execute('SELECT * FROM cpp_video_answers WHERE user_id=? AND section_id=? AND fingerprint=? ORDER BY gate',(g.user['id'],id,s['fingerprint'])).fetchall()
def state(id):
    s=section_for(id);clip=COURSE['clips'][id];rows=records(id);answers={r['gate']:dict(id=r['id'],choice=r['choice'],correct=bool(r['correct']),feedback=r['feedback'],acknowledged=bool(r['acknowledged_at'])) for r in rows}
    gates=[dict(index=i,after=q['after'],at=clip['timings'][q['after']]['end']+.25,question=q['question'],options=q['options']) for i,q in enumerate(s['checkpoints'])]
    pending=next((g for g in gates if not answers.get(g['index'],{}).get('acknowledged')),None)
    limit=pending['at'] if pending else clip['duration']
    progress=get_db().execute('SELECT * FROM cpp_video_progress WHERE user_id=? AND section_id=? AND fingerprint=?',(g.user['id'],id,s['fingerprint'])).fetchone()
    return dict(answers={str(k):v for k,v in answers.items()},gates=gates,limit=limit,unlocked=len(s['beats']) if not pending else pending['after']+1,position=min(progress['position'],limit) if progress else 0,complete=bool(progress and progress['completed_at']))

def chapter_sections(id):return [dict(s,duration=COURSE['clips'][s['id']]['duration']) for s in COURSE['sections'].values() if s['chapter']==id]
def coverage(user_id):
    rows=get_db().execute('SELECT * FROM cpp_video_progress WHERE user_id=?',(user_id,)).fetchall()
    return {r['section_id']:bool(r['completed_at']) for r in rows if COURSE['sections'].get(r['section_id'],{}).get('fingerprint')==r['fingerprint']}
@bp.get('/<id>')
def lesson(id):
    from .cpp_content import textbook_tasks
    s=section_for(id);clip=COURSE['clips'][id];ids=list(COURSE['sections']);index=ids.index(id)
    public=dict(id=id,user=g.user['id'],title=s['title'],beats=s['beats'],timings=clip['timings'],duration=clip['duration'],fingerprint=s['fingerprint'],state=state(id),csrf=session['csrf'],state_url=url_for('cpp_lessons.get_state',id=id),answer_url=url_for('cpp_lessons.answer',id=id),continue_url=url_for('cpp_lessons.acknowledge',id=id),progress_url=url_for('cpp_lessons.progress',id=id))
    return render_template('cpp_video.html',lesson=s,clip=clip,config=public,textbook_exercises=textbook_tasks(section=id),next_id=ids[index+1] if index+1<len(ids) else None,
        assistant_config=assistant.widget({'kind':'cpp_video','section_id':id},s['title']+' · 动画讲解'))
@bp.get('/media/<filename>')
def media(filename):
    if filename not in {c['file'] for c in COURSE['clips'].values()}:abort(404)
    path=Path(current_app.config['CPP_MEDIA_DIR'])/filename
    if not path.is_file():abort(503,description='本节视频暂未安装，仍可使用下方逐步动画与文字讲解。')
    return send_file(path,mimetype='video/mp4',conditional=True)
@bp.get('/<id>/state')
def get_state(id):return jsonify(state(id))
def payload(id):
    s=section_for(id);data=request.get_json(silent=True)
    if not isinstance(data,dict):abort(400)
    if data.get('fingerprint')!=s['fingerprint']:abort(409,description='课程已更新，请刷新后继续。')
    return s,data
@bp.post('/<id>/answer')
def answer(id):
    s,data=payload(id);gate=data.get('gate');choice=data.get('choice');token=data.get('token')
    if type(gate) is not int or gate not in range(len(s['checkpoints'])) or type(choice) is not int:abort(400)
    q=s['checkpoints'][gate]
    if choice not in range(len(q['options'])) or not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',token):abort(400)
    with get_db() as db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT * FROM cpp_video_answers WHERE user_id=? AND token=?',(g.user['id'],token)).fetchone()
        if old:
            if (old['section_id'],old['fingerprint'],old['gate'],old['choice'])!=(id,s['fingerprint'],gate,choice):abort(409)
        else:
            existing=records(id);next_gate=next((i for i in range(len(s['checkpoints'])) if not any(r['gate']==i and r['acknowledged_at'] for r in existing)),None)
            if gate!=next_gate or any(r['gate']==gate for r in existing):abort(409)
            db.execute('INSERT INTO cpp_video_answers(user_id,section_id,fingerprint,gate,choice,correct,feedback,snapshot,token) VALUES(?,?,?,?,?,?,?,?,?)',(g.user['id'],id,s['fingerprint'],gate,choice,int(choice==q['correct']),q['feedback'][choice],json.dumps(q,ensure_ascii=False),token))
    return jsonify(state(id))
@bp.post('/<id>/continue')
def acknowledge(id):
    s,data=payload(id)
    with get_db() as db:
        row=db.execute('SELECT * FROM cpp_video_answers WHERE id=? AND user_id=? AND section_id=? AND fingerprint=?',(data.get('answer_id'),g.user['id'],id,s['fingerprint'])).fetchone()
        if not row:abort(404)
        db.execute('UPDATE cpp_video_answers SET acknowledged_at=COALESCE(acknowledged_at,CURRENT_TIMESTAMP) WHERE id=?',(row['id'],))
    return jsonify(state(id))
@bp.post('/<id>/progress')
def progress(id):
    s,data=payload(id);position=data.get('position')
    if type(position) not in (float,int) or not math.isfinite(position) or position<0:abort(400)
    current=state(id);duration=COURSE['clips'][id]['duration'];position=min(position,current['limit'],duration)
    complete=data.get('complete') is True and current['unlocked']==len(s['beats']) and position>=duration-.9
    with get_db() as db:
        db.execute('''INSERT INTO cpp_video_progress(user_id,section_id,fingerprint,position,completed_at) VALUES(?,?,?,?,CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE NULL END)
        ON CONFLICT(user_id,section_id,fingerprint) DO UPDATE SET position=excluded.position,completed_at=COALESCE(cpp_video_progress.completed_at,excluded.completed_at),updated_at=CURRENT_TIMESTAMP''',(g.user['id'],id,s['fingerprint'],position,complete))
    return jsonify(state(id))
def report(user_id):
    rows=get_db().execute('SELECT * FROM cpp_video_answers WHERE user_id=? ORDER BY id',(user_id,)).fetchall();items=[]
    for r in rows:
        s=COURSE['sections'].get(r['section_id'])
        if not s:continue
        q=json.loads(r['snapshot']);items.append(dict(r,title=s['title'],chapter=s['chapter'],question=q['question'],selected=q['options'][r['choice']],current=r['fingerprint']==s['fingerprint']))
    done=coverage(user_id)
    return dict(total=len(COURSE['sections']),completed=sum(done.values()),answered=len(items),gaps=[r for r in items if not r['correct']],entries=items)
def export(user_id):
    return dict(answers=[dict(r) for r in get_db().execute('SELECT * FROM cpp_video_answers WHERE user_id=?',(user_id,))],progress=[dict(r) for r in get_db().execute('SELECT * FROM cpp_video_progress WHERE user_id=?',(user_id,))])
