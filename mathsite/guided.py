"""Ordered teaching checkpoints, immutable choices, explicit feedback acknowledgement."""
import json
import re
from pathlib import Path
from flask import abort,g,jsonify,request,url_for
from .db import get_db
from . import assistant
from .content import SKILLS

SCHEMA='''
CREATE TABLE IF NOT EXISTS lesson_checkpoint_answers (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), unit_id TEXT NOT NULL,
 course_fingerprint TEXT NOT NULL, checkpoint_id TEXT NOT NULL, skill TEXT NOT NULL,
 question_snapshot TEXT NOT NULL, choice_id TEXT NOT NULL, choice_text TEXT NOT NULL,
 correct INTEGER NOT NULL, feedback TEXT NOT NULL, hint_used INTEGER NOT NULL DEFAULT 0,
 token TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, acknowledged_at TEXT,
 UNIQUE(user_id,token)
);
CREATE INDEX IF NOT EXISTS checkpoint_user_course ON lesson_checkpoint_answers(user_id,course_fingerprint,unit_id,id);
CREATE TABLE IF NOT EXISTS lesson_completions (
 user_id INTEGER NOT NULL REFERENCES users(id), course_fingerprint TEXT NOT NULL, unit_id TEXT NOT NULL,
 completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id,course_fingerprint,unit_id)
);
'''

def records(user_id,unit_id,fingerprint):
    return get_db().execute('SELECT * FROM lesson_checkpoint_answers WHERE user_id=? AND unit_id=? AND course_fingerprint=? ORDER BY id',(user_id,unit_id,fingerprint)).fetchall()

def answer_data(row):
    return dict(id=row['id'],checkpoint_id=row['checkpoint_id'],choice_id=row['choice_id'],choice_text=row['choice_text'],correct=bool(row['correct']),feedback=row['feedback'],acknowledged=bool(row['acknowledged_at']))

def state(unit,manifest,user_id):
    rows=records(user_id,unit['id'],manifest['fingerprint']);answers={r['checkpoint_id']:answer_data(r) for r in rows}
    gates=[]
    for gate in unit['checkpoints']:
        clip=manifest['clips'][unit['id']+'-'+gate['phase']]
        timings=clip.get('timings',[])
        at=timings[gate['after']]['end']+.25 if timings else clip['duration']
        gates.append(dict(id=gate['id'],phase=gate['phase'],after=gate['after'],at=at,question=gate['question'],options=[dict(id=o['id'],text=o['text']) for o in gate['options']]))
    phases={}
    for phase in ('intro','explanation'):
        if phase=='explanation' and not answers.get(gates[0]['id'],{}).get('acknowledged'):continue
        clip=manifest['clips'][unit['id']+'-'+phase]
        phases[phase]=dict(url=url_for('media',name=Path(clip['file']).name,v=clip['sha256'][:12]),duration=clip['duration'],beats=unit['beats'][phase],timings=clip.get('timings',[]))
    complete=get_db().execute('SELECT 1 FROM lesson_completions WHERE user_id=? AND course_fingerprint=? AND unit_id=?',(user_id,manifest['fingerprint'],unit['id'])).fetchone() is not None
    return dict(gates=gates,answers=answers,phases=phases,complete=complete)

def config(unit,manifest,user_id,next_url):
    return dict(state(unit,manifest,user_id),unitId=unit['id'],fingerprint=manifest['fingerprint'],
        storageKey=f'guided:{user_id}:{manifest["fingerprint"]}:{unit["id"]}',
        answerUrl=url_for('guided_answer',unit_id=unit['id']),continueUrl=url_for('guided_continue',unit_id=unit['id']),
        completeUrl=url_for('guided_complete',unit_id=unit['id']),nextUrl=next_url)

def report_data(user_id):
    rows=get_db().execute('SELECT * FROM lesson_checkpoint_answers WHERE user_id=? ORDER BY id',(user_id,)).fetchall()
    first={}
    for r in rows:first.setdefault((r['course_fingerprint'],r['unit_id'],r['checkpoint_id']),r)
    gaps={}
    for r in first.values():
        if not r['correct']:
            key=r['skill'];gaps.setdefault(key,dict(name=SKILLS[key][0],advice=SKILLS[key][2],count=0));gaps[key]['count']+=1
    return dict(total=len(rows),first_count=len(first),gaps=list(gaps.values()),entries=[dict(r,question=json.loads(r['question_snapshot'])['question']) for r in reversed(rows[-50:])])

def init_app(app,course,manifest):
    def unit_for(id):
        if not g.user:abort(401,description='登录已过期，请重新登录后继续；已提交的选择会保留。')
        unit=next((u for u in course['units'] if u['id']==id),None)
        if not unit:abort(404)
        return unit
    def payload():
        data=request.get_json(silent=True)
        if not isinstance(data,dict):abort(400)
        if data.get('fingerprint')!=manifest['fingerprint']:abort(409,description='课程已经更新，请刷新后继续。')
        return data
    def next_gate(unit):
        acknowledged={r['checkpoint_id'] for r in records(g.user['id'],unit['id'],manifest['fingerprint']) if r['acknowledged_at']}
        return next((gate for gate in unit['checkpoints'] if gate['id'] not in acknowledged),None)
    @app.post('/learn/<unit_id>/checkpoint')
    def guided_answer(unit_id):
        unit=unit_for(unit_id);data=payload();token=data.get('token','')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,100}',token):abort(400)
        db=get_db()
        with db:
            db.execute('BEGIN IMMEDIATE')
            old=db.execute('SELECT * FROM lesson_checkpoint_answers WHERE user_id=? AND token=?',(g.user['id'],token)).fetchone()
            if old:
                if (old['unit_id'],old['course_fingerprint'],old['checkpoint_id'],old['choice_id'])!=(unit_id,manifest['fingerprint'],data.get('checkpoint_id'),data.get('choice_id')):abort(409)
                return jsonify(answer=answer_data(old),state=state(unit,manifest,g.user['id']))
            gate=next_gate(unit)
            if not gate or gate['id']!=data.get('checkpoint_id'):abort(409,description='请先完成前一个思考点并查看反馈。')
            pending=db.execute('SELECT id FROM lesson_checkpoint_answers WHERE user_id=? AND course_fingerprint=? AND unit_id=? AND checkpoint_id=? AND acknowledged_at IS NULL',(g.user['id'],manifest['fingerprint'],unit_id,gate['id'])).fetchone()
            if pending:abort(409,description='本题已经提交，请刷新查看已保存的反馈。')
            option=next((o for o in gate['options'] if o['id']==data.get('choice_id')),None)
            if not option:abort(400,description='请先选择一个选项。')
            snapshot=dict(gate,title=unit['title'],context=unit['beats'][gate['phase']][:gate['after']+1])
            id=db.execute('INSERT INTO lesson_checkpoint_answers(user_id,unit_id,course_fingerprint,checkpoint_id,skill,question_snapshot,choice_id,choice_text,correct,feedback,hint_used,token) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (g.user['id'],unit_id,manifest['fingerprint'],gate['id'],gate['skill'],json.dumps(snapshot,ensure_ascii=False),option['id'],option['text'],int(option['id']==gate['correct']),option['feedback'],int(assistant.lesson_help(db,g.user['id'],unit_id,manifest['fingerprint'])),token)).lastrowid
            row=db.execute('SELECT * FROM lesson_checkpoint_answers WHERE id=?',(id,)).fetchone()
        return jsonify(answer=answer_data(row),state=state(unit,manifest,g.user['id']))
    @app.post('/learn/<unit_id>/continue')
    def guided_continue(unit_id):
        unit=unit_for(unit_id);data=payload();db=get_db()
        with db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM lesson_checkpoint_answers WHERE id=? AND user_id=? AND unit_id=? AND course_fingerprint=?',(data.get('answer_id'),g.user['id'],unit_id,manifest['fingerprint'])).fetchone()
            if not row:abort(404)
            gate=next_gate(unit)
            if not row['acknowledged_at'] and (not gate or gate['id']!=row['checkpoint_id']):abort(409)
            db.execute('UPDATE lesson_checkpoint_answers SET acknowledged_at=COALESCE(acknowledged_at,CURRENT_TIMESTAMP) WHERE id=?',(row['id'],))
        return jsonify(state=state(unit,manifest,g.user['id']))
    @app.post('/learn/<unit_id>/complete')
    def guided_complete(unit_id):
        unit=unit_for(unit_id);payload()
        if next_gate(unit):abort(409,description='还有思考点尚未完成，请先查看反馈再继续。')
        with get_db() as db:db.execute('INSERT OR IGNORE INTO lesson_completions(user_id,course_fingerprint,unit_id) VALUES(?,?,?)',(g.user['id'],manifest['fingerprint'],unit_id))
        return jsonify(state=state(unit,manifest,g.user['id']))
