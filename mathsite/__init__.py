import hmac
import json
import os
import re
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, send_file, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from .db import init_db, get_db, close_db
from .content import QUESTIONS, BY_ID, SKILLS, LEVELS
from .analysis import summarize

ROOT = Path(__file__).resolve().parents[1]
LESSON = ROOT / 'docs/初中数学/lessons/pythagorean'

def create_app(config=None):
    app = Flask(__name__)
    data = Path(os.environ.get('MATH_DATA_DIR', ROOT/'var')).expanduser()
    app.config.update(DATABASE=str(data/'learning.sqlite3'), MEDIA_DIR=os.environ.get('MATH_MEDIA_DIR', str(LESSON/'media/videos')),
        SECRET_KEY=os.environ.get('MATH_SECRET_KEY'), MAX_CONTENT_LENGTH=256*1024,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('MATH_HTTPS')=='1', PERMANENT_SESSION_LIFETIME=timedelta(days=7))
    if config:
        app.config.update(config)
    if not app.config['SECRET_KEY']:
        data.mkdir(parents=True, exist_ok=True)
        secret_file = data/'session-secret'
        try:
            fd = os.open(str(secret_file), os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd,'w') as f:
                f.write(secrets.token_hex(32))
        app.config['SECRET_KEY'] = secret_file.read_text().strip()
    init_db(app.config['DATABASE'])
    app.teardown_appcontext(close_db)
    course = json.loads((LESSON/'data/video-course.json').read_text())
    manifest = json.loads((LESSON/'data/video-manifest.json').read_text())
    fingerprint = manifest['fingerprint']

    @app.before_request
    def prepare():
        g.user = get_db().execute('SELECT id,username FROM users WHERE id=?',(session.get('user_id'),)).fetchone()
        if 'csrf' not in session:
            session['csrf'] = secrets.token_hex(24)
        if request.method == 'POST':
            token=request.form.get('csrf','')
            if not hmac.compare_digest(token.encode(), session['csrf'].encode()):
                abort(400, description='页面已过期或请求校验失败，请刷新后再提交。')

    @app.after_request
    def secure(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='SAMEORIGIN'
        response.headers['Referrer-Policy']='same-origin'
        if request.endpoint not in ('static','vendor','media'):
            response.headers['Cache-Control']='no-store'
        return response

    @app.context_processor
    def context():
        return {'csrf':session.get('csrf',''), 'levels':LEVELS, 'skill_names':SKILLS}

    def login_required(fn):
        @wraps(fn)
        def inner(*args,**kwargs):
            if not g.user:
                return redirect(url_for('login'))
            return fn(*args,**kwargs)
        return inner

    def owned_practice(id):
        row=get_db().execute('SELECT * FROM practice_sessions WHERE id=? AND user_id=?',(id,g.user['id'])).fetchone()
        if row is None: abort(404)
        return row

    def progress(row):
        plan=json.loads(row['plan'])
        answered={r['question_id'] for r in get_db().execute('SELECT question_id FROM answers WHERE session_id=?',(row['id'],))}
        todo=[q for q in plan if q not in answered]
        return plan,answered,todo

    def all_answers():
        return get_db().execute('SELECT * FROM answers WHERE user_id=? ORDER BY id',(g.user['id'],)).fetchall()

    @app.get('/healthz')
    def health():
        get_db().execute('SELECT 1').fetchone()
        return jsonify(status='ok', chapter='pythagorean')

    @app.route('/register',methods=['GET','POST'])
    def register():
        if request.method=='POST':
            name=request.form.get('username','').strip()
            password=request.form.get('password','')
            if not re.fullmatch(r'[\w\u4e00-\u9fff-]{2,32}',name) or not 8<=len(password)<=128:
                flash('代号需为 2–32 个中英文字、数字或下划线；密码需为 8–128 个字符。','error')
            elif password!=request.form.get('confirm',''):
                flash('两次密码不一致。','error')
            else:
                try:
                    with get_db() as db:
                        uid=db.execute('INSERT INTO users(username,password_hash) VALUES(?,?)',(name,generate_password_hash(password))).lastrowid
                except sqlite3.IntegrityError:
                    flash('这个代号已被使用，请换一个或直接登录。','error')
                else:
                    session.clear();session.update(user_id=uid,csrf=secrets.token_hex(24));session.permanent=True
                    return redirect(url_for('home'))
        return render_template('auth.html',register=True)

    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='POST':
            name=request.form.get('username','').strip()
            user=get_db().execute('SELECT * FROM users WHERE username=?',(name,)).fetchone()
            password=request.form.get('password','')
            if user and len(password)<=128 and check_password_hash(user['password_hash'],password):
                session.clear();session.update(user_id=user['id'],csrf=secrets.token_hex(24));session.permanent=True
                return redirect(url_for('home'))
            flash('代号或密码不正确。','error')
        return render_template('auth.html',register=False)

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.get('/')
    @login_required
    def home():
        report=summarize(all_answers())
        completed=get_db().execute('SELECT COUNT(DISTINCT unit_id) FROM lesson_answers WHERE user_id=? AND course_fingerprint=?',(g.user['id'],fingerprint)).fetchone()[0]
        recent=get_db().execute('SELECT * FROM practice_sessions WHERE user_id=? ORDER BY created_at DESC, rowid DESC LIMIT 5',(g.user['id'],)).fetchall()
        return render_template('home.html',report=report,completed=completed,recent=recent)

    @app.get('/chapters/pythagorean')
    @login_required
    def chapter():
        answered={r['unit_id'] for r in get_db().execute('SELECT DISTINCT unit_id FROM lesson_answers WHERE user_id=? AND course_fingerprint=?',(g.user['id'],fingerprint))}
        return render_template('chapter.html',course=course,answered=answered)

    @app.route('/learn/<unit_id>',methods=['GET','POST'])
    @login_required
    def learn(unit_id):
        unit=next((u for u in course['units'] if u['id']==unit_id),None)
        if not unit: abort(404)
        index=course['units'].index(unit)
        previous=get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? AND unit_id=? AND course_fingerprint=? ORDER BY id DESC LIMIT 1',(g.user['id'],unit_id,fingerprint)).fetchone()
        hint_key='lesson_hint_'+unit_id
        if request.method=='POST':
            if request.form.get('action')=='hint':
                session[hint_key]=True
            else:
                answer=request.form.get('answer','').strip()
                uncertain=request.form.get('uncertain')=='yes'
                if len(answer)>10000 or (not answer and not uncertain):
                    flash('请写下思路，或者勾选“暂时不会”。最多 10000 字。','error')
                else:
                    with get_db() as db:
                        db.execute('INSERT INTO lesson_answers(user_id,unit_id,course_fingerprint,question,answer,uncertain,hint_used) VALUES(?,?,?,?,?,?,?)',
                            (g.user['id'],unit_id,fingerprint,unit['question'],answer,int(uncertain),int(bool(session.get(hint_key)))))
                    return redirect(url_for('learn',unit_id=unit_id,phase='explanation'))
        phase='explanation' if request.args.get('phase')=='explanation' and previous else 'intro'
        clip=manifest['clips'][unit_id+'-'+phase]
        return render_template('learn.html',unit=unit,course=course,index=index,previous=previous,phase=phase,
            hint_used=session.get(hint_key,False),next_unit=course['units'][index+1]['id'] if index+1<len(course['units']) else None,
            clip_name=Path(clip['file']).name,media_exists=(Path(app.config['MEDIA_DIR'])/Path(clip['file']).name).is_file())

    @app.get('/geometry')
    @login_required
    def geometry():
        body=(LESSON/'index.html').read_text()
        body=re.sub(r'<section class="video-course".*?</section>','',body,flags=re.S)
        body=body.split('<script id="video-course-data"')[0]+'</body></html>'
        body=body.replace('../../index.html#chapter-20',url_for('chapter')).replace('../../diagnostics/pythagorean/index.html',url_for('practice'))
        body=body.replace('href="#video-course"','href="/learn/s01"').replace('观看讲解，边看边想','进入视频学习与作答')
        body=body.replace('此文件可离线打开，无需联网。视频学习答案与进度仅保存在当前浏览器，可导出，不上传。','本站的视频思考与练习答案保存在服务器，可在学习报告中导出。')
        return body

    @app.get('/media/<name>')
    @login_required
    def media(name):
        allowed={Path(c['file']).name for c in manifest['clips'].values()}
        if name not in allowed: abort(404)
        return send_from_directory(app.config['MEDIA_DIR'],name,conditional=True,max_age=3600)

    @app.get('/vendor/katex/<path:name>')
    def vendor(name):
        return send_from_directory(ROOT/'线性代数/vendor/katex',name,max_age=86400)

    @app.route('/practice',methods=['GET','POST'])
    @login_required
    def practice():
        if request.method=='POST':
            mode=request.form.get('mode','mixed')
            if mode not in ('mixed','1','2','3') and mode not in SKILLS: abort(400)
            candidates=[q for q in QUESTIONS if mode=='mixed' or str(q['level'])==mode or q['skill']==mode]
            counts={r['question_id']:r['n'] for r in get_db().execute('SELECT question_id,COUNT(*) n FROM answers WHERE user_id=? GROUP BY question_id',(g.user['id'],))}
            # Prefer unseen variants, then progress from simpler to harder tasks.
            candidates.sort(key=lambda q:(counts.get(q['id'],0),q['level'],q['id']))
            selected=sorted(candidates[:6],key=lambda q:(q['level'],q['id']))
            sid=secrets.token_urlsafe(16)
            with get_db() as db:
                db.execute('INSERT INTO practice_sessions(id,user_id,chapter,plan,mode) VALUES(?,?,?,?,?)',(sid,g.user['id'],'pythagorean',json.dumps([q['id'] for q in selected]),mode))
            return redirect(url_for('question',id=sid))
        return render_template('practice.html',report=summarize(all_answers()))

    @app.route('/practice/<id>',methods=['GET','POST'])
    @login_required
    def question(id):
        row=owned_practice(id)
        plan,answered,todo=progress(row)
        if not todo: return redirect(url_for('practice_result',id=id))
        q=BY_ID[todo[0]]
        hint=get_db().execute('SELECT 1 FROM hints WHERE session_id=? AND question_id=?',(id,q['id'])).fetchone() is not None
        if request.method=='POST':
            posted=request.form.get('question_id')
            if posted in answered:
                return redirect(url_for('feedback',id=id,qid=posted))
            if posted!=q['id']: abort(400,description='题目顺序已变化，请刷新。')
            if request.form.get('action')=='hint':
                with get_db() as db:
                    db.execute('INSERT OR IGNORE INTO hints(session_id,question_id) VALUES(?,?)',(id,q['id']))
                return redirect(url_for('question',id=id))
            response=request.form.get('response','')
            reasoning=request.form.get('reasoning','').strip()
            confidence=request.form.get('confidence','unknown')
            help_=request.form.get('help','unknown')
            if response not in {o['id'] for o in q['options']}|{'unsure'} or len(reasoning)>10000 or confidence not in ('high','medium','low','unknown') or help_ not in ('independent','assisted','unknown'):
                abort(400,description='答案格式不正确，请返回检查。')
            correct=response==q['correct']
            with get_db() as db:
                db.execute('INSERT OR IGNORE INTO answers(session_id,user_id,question_id,question_snapshot,skill,response,reasoning,confidence,help,hint_used,correct,points,max_points) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (id,g.user['id'],q['id'],json.dumps(q,ensure_ascii=False),q['skill'],response,reasoning,confidence,help_,int(hint),int(correct),q['points'] if correct else 0,q['points']))
                if len(answered)+1==len(plan):
                    db.execute('UPDATE practice_sessions SET completed_at=CURRENT_TIMESTAMP WHERE id=?',(id,))
            return redirect(url_for('feedback',id=id,qid=q['id']))
        return render_template('question.html',q=q,practice=row,index=len(answered),count=len(plan),hint=hint)

    @app.get('/practice/<id>/feedback/<qid>')
    @login_required
    def feedback(id,qid):
        owned_practice(id)
        answer=get_db().execute('SELECT * FROM answers WHERE session_id=? AND question_id=? AND user_id=?',(id,qid,g.user['id'])).fetchone()
        if answer is None: abort(404)
        q=json.loads(answer['question_snapshot'])
        return render_template('feedback.html',q=q,answer=answer,advice=SKILLS[q['skill']],selected=next((o['text'] for o in q['options'] if o['id']==answer['response']),'暂时不会'))

    @app.get('/practice/<id>/result')
    @login_required
    def practice_result(id):
        row=owned_practice(id)
        rows=get_db().execute('SELECT * FROM answers WHERE session_id=? ORDER BY id',(id,)).fetchall()
        return render_template('result.html',practice=row,rows=rows,earned=sum(r['points'] for r in rows),possible=sum(r['max_points'] for r in rows))

    @app.get('/report')
    @login_required
    def report():
        rows=all_answers()
        lessons=get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? ORDER BY id DESC LIMIT 12',(g.user['id'],)).fetchall()
        html=render_template('report.html',report=summarize(rows),lessons=lessons,download=request.args.get('download')=='1')
        if request.args.get('download')=='1':
            # Inline local styles/scripts so the downloaded report can render formulas offline.
            css=(ROOT/'mathsite/static/site.css').read_text()
            html=html.replace('<link rel="stylesheet" href="/static/site.css">','<style>'+css+'</style>')
            return app.response_class(html,headers={'Content-Disposition':'attachment; filename="learning-report.html"'})
        return html

    @app.get('/export')
    @login_required
    def export():
        answers=[dict(r) for r in all_answers()]
        for r in answers: r['question_snapshot']=json.loads(r['question_snapshot'])
        lessons=[dict(r) for r in get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? ORDER BY id',(g.user['id'],))]
        response=jsonify(schema=1,kind='mathsite-learning-record',student=g.user['username'],answers=answers,lesson_answers=lessons,
            notice='客观结果自动核对；解题过程未自动评阅。帮助情况为学生自报，提示使用由服务器记录。')
        response.headers['Content-Disposition']='attachment; filename="learning-record.json"'
        return response

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error(e):
        return render_template('error.html',message=e.description if e.code!=404 else '没有找到这份页面或记录。'),e.code
    return app
