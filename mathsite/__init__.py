import hmac
import json
import os
import re
import secrets
import base64
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, send_file, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from .db import init_db, get_db, close_db
from .content import QUESTIONS, SKILLS, LEVELS
from .math_catalog import BY_ID, SKILLS as ALL_SKILLS, CHAPTER_TITLES
from .math_chapter_content import CHAPTERS as MATH_CHAPTERS, UNITS as MATH_UNITS
from .analysis import summarize
from . import ink
from . import assistant
from . import guided
from . import real_exams

ROOT = Path(__file__).resolve().parents[1]
LESSON = ROOT / 'docs/初中数学/lessons/pythagorean'

def create_app(config=None):
    app = Flask(__name__)
    data = Path(os.environ.get('MATH_DATA_DIR', ROOT/'var')).expanduser()
    app.config.update(DATABASE=str(data/'learning.sqlite3'), MEDIA_DIR=os.environ.get('MATH_MEDIA_DIR', str(LESSON/'media/videos')),
        SECRET_KEY=os.environ.get('MATH_SECRET_KEY'), MAX_CONTENT_LENGTH=6*1024*1024, MAX_FORM_MEMORY_SIZE=3*1024*1024,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('MATH_HTTPS')=='1', PERMANENT_SESSION_LIFETIME=timedelta(days=7))
    if config:
        app.config.update(config)
    from . import https
    https.init_app(app, data)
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
    assistant.init_app(app,course,fingerprint)
    from . import assistant_voice
    assistant_voice.init_app(app)
    guided.init_app(app,course,manifest)
    real_exams.init_app(app)
    from . import cpp
    cpp.init_app(app)
    from . import cpp_lessons
    cpp_lessons.init_app(app)
    from . import favorites
    favorites.init_app(app,course,manifest)
    from . import profile
    app.register_blueprint(profile.bp)
    from . import history
    app.register_blueprint(history.bp)
    from . import math_chapters
    app.register_blueprint(math_chapters.bp)
    from . import reading
    app.register_blueprint(reading.bp)

    @app.before_request
    def prepare():
        g.user = get_db().execute('SELECT id,username FROM users WHERE id=?',(session.get('user_id'),)).fetchone()
        if 'csrf' not in session:
            session['csrf'] = secrets.token_hex(24)
        if request.method == 'POST':
            token=request.headers.get('X-CSRF-Token','') if request.is_json else request.form.get('csrf','')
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
        args=request.view_args or {}
        chapter_id=args.get('chapter_id') or MATH_UNITS.get(args.get('unit_id'),{}).get('chapter')
        return {'csrf':session.get('csrf',''), 'levels':LEVELS, 'skill_names':ALL_SKILLS,
                'math_chapter_titles':CHAPTER_TITLES,'practice_url':practice_url(chapter_id)}

    def practice_url(chapter_id):
        return url_for('math_chapters.practice',chapter_id=chapter_id) if chapter_id in MATH_CHAPTERS else url_for('practice')

    def login_required(fn):
        @wraps(fn)
        def inner(*args,**kwargs):
            if not g.user:
                if request.path.startswith('/ink/') and request.is_json:
                    return jsonify(error='登录已过期，请重新登录后回到本题同步本机草稿。'),401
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

    def ink_workspace(context,snapshot,kind='blank',seed=None):
        return ink.workspace(get_db(),g.user['id'],context,snapshot,kind if isinstance(kind,dict) else ink.board(kind),seed)

    def ink_config(ws):
        return dict(ink.state(ws), user_id=g.user['id'], background=json.loads(ws['background']),
            url=url_for('ink_draft',id=ws['id']),csrf=session['csrf'],context=ws['context'])

    def submitted_ink(ws):
        expected=request.form.get('ink_version')
        if expected is not None and expected!=str(ws['version']):
            retry=get_db().execute('SELECT 1 FROM ink_submissions WHERE user_id=? AND workspace_id=? AND token=?',(g.user['id'],ws['id'],request.form.get('ink_token',''))).fetchone()
            if not retry: abort(409,description='草稿版本已更新，请核对另一设备的修改后再提交。')
        raw=request.form.get('ink_document')
        if raw is None:
            return ink.validate_doc(json.loads(ws['draft_document']))
        return ink.validate_doc(raw)

    def ink_versions(answer_id=None,lesson_id=None):
        column,value=('answer_id',answer_id) if answer_id is not None else ('lesson_answer_id',lesson_id)
        rows=get_db().execute(f'SELECT id,parent_id,created_at,document FROM ink_submissions WHERE user_id=? AND {column}=? ORDER BY id',(g.user['id'],value)).fetchall()
        return [dict(row,has_ink=bool(json.loads(row['document'])['strokes'])) for row in rows]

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
        from .subjects import SUBJECTS
        return render_template('subjects.html',subjects=SUBJECTS)

    @app.get('/methods')
    @login_required
    def learning_methods():
        return render_template('learning_methods.html')

    @app.get('/methods/how-to-solve-it')
    @login_required
    def learning_method():
        source = ROOT / 'docs/how-to-solve-it.html'
        if request.args.get('download') == '1':
            return send_file(source, as_attachment=True, download_name='how-to-solve-it.html')
        # Keep one source for the offline guide and the full-width online reader.
        document = source.read_text(encoding='utf-8')
        navigation = render_template('method_navigation.html')
        return document.replace('<!-- site-navigation -->', navigation, 1)

    @app.get('/subjects/math')
    @login_required
    def math_home():
        report=summarize(all_answers(),ALL_SKILLS)
        completed=get_db().execute('SELECT COUNT(DISTINCT unit_id) FROM lesson_completions WHERE user_id=? AND course_fingerprint=?',(g.user['id'],fingerprint)).fetchone()[0]
        recent=get_db().execute('SELECT * FROM practice_sessions WHERE user_id=? ORDER BY created_at DESC, rowid DESC LIMIT 5',(g.user['id'],)).fetchall()
        return render_template('home.html',report=report,completed=completed,recent=recent,
                               math_chapters=MATH_CHAPTERS.values(),read_units=math_chapters.completed_units(),math_units=MATH_UNITS.values())

    @app.get('/chapters/pythagorean')
    @login_required
    def chapter():
        answered={r['unit_id'] for r in get_db().execute('SELECT DISTINCT unit_id FROM lesson_completions WHERE user_id=? AND course_fingerprint=?',(g.user['id'],fingerprint))}
        return render_template('chapter.html',course=course,answered=answered,
            assistant_config=assistant.widget({'kind':'chapter'},'勾股定理 · 知识讲解'))

    @app.route('/learn/<unit_id>',methods=['GET','POST'])
    @login_required
    def learn(unit_id):
        unit=next((u for u in course['units'] if u['id']==unit_id),None)
        if not unit: abort(404)
        index=course['units'].index(unit)
        ws=ink_workspace('lesson:'+fingerprint+':'+unit_id,{'id':unit_id,'title':unit['title'],'prompt':unit['question'],'course_fingerprint':fingerprint}, {'s02':'proof','s11':'auxiliary'}.get(unit_id,'blank'))
        previous=get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? AND unit_id=? AND course_fingerprint=? ORDER BY id DESC LIMIT 1',(g.user['id'],unit_id,fingerprint)).fetchone()
        hint_key='lesson_hint_'+unit_id
        ai_hint=assistant.lesson_help(get_db(),g.user['id'],unit_id,fingerprint)
        if request.method=='POST':
            if request.form.get('action')=='hint':
                session[hint_key]=True
            else:
                answer=request.form.get('answer','').strip()
                uncertain=request.form.get('uncertain')=='yes'
                doc=submitted_ink(ws)
                if len(answer)>10000 or (not answer and not uncertain and not doc['strokes']):
                    flash('请写下思路，或者勾选“暂时不会”。最多 10000 字。','error')
                else:
                    with get_db() as db:
                        token=request.form.get('ink_token') or secrets.token_hex(24)
                        old=db.execute('SELECT id,workspace_id,document,fields FROM ink_submissions WHERE user_id=? AND token=?',(g.user['id'],token)).fetchone()
                        if old and old['workspace_id']!=ws['id']: abort(409)
                        if old and (json.loads(old['document'])!=doc or json.loads(old['fields'])!={'answer':answer,'uncertain':'yes' if uncertain else ''}): abort(409)
                        if not old:
                            lid=db.execute('INSERT INTO lesson_answers(user_id,unit_id,course_fingerprint,question,answer,uncertain,hint_used) VALUES(?,?,?,?,?,?,?)',
                                (g.user['id'],unit_id,fingerprint,unit['question'],answer,int(uncertain),int(bool(session.get(hint_key)) or ai_hint))).lastrowid
                            ink.save_snapshot(db,g.user['id'],ws,doc,{'answer':answer,'uncertain':'yes' if uncertain else ''},token,lesson_id=lid)
                    return redirect(url_for('learn',unit_id=unit_id,phase='explanation'))
        phase='explanation' if request.args.get('phase')=='explanation' and previous else 'intro'
        clip=manifest['clips'][unit_id+'-'+phase]
        ai_scenes={gate['id']:assistant.widget({'kind':'lesson','unit_id':unit_id,'checkpoint_id':gate['id']},gate['question']) for gate in unit['checkpoints']}
        return render_template('learn.html',unit=unit,course=course,index=index,previous=previous,phase=phase,
            guided_config=guided.config(unit,manifest,g.user['id'],url_for('learn',unit_id=course['units'][index+1]['id']) if index+1<len(course['units']) else url_for('practice')),
            assistant_config=dict(ai_scenes[unit['checkpoints'][0]['id']],scenes=ai_scenes),
            ink_config=ink_config(ws),ink_versions=ink_versions(lesson_id=previous['id']) if previous else [],
            hint_used=session.get(hint_key,False),next_unit=course['units'][index+1]['id'] if index+1<len(course['units']) else None,
            clip_name=Path(clip['file']).name,clip_version=clip['sha256'][:12],
            media_exists=(Path(app.config['MEDIA_DIR'])/Path(clip['file']).name).is_file())

    @app.get('/geometry')
    @login_required
    def geometry():
        body=(LESSON/'index.html').read_text()
        body=re.sub(r'<section class="video-course".*?</section>','',body,flags=re.S)
        body=body.split('<script id="video-course-data"')[0]+'</body></html>'
        body=body.replace('../../index.html#chapter-20',url_for('chapter')).replace('../../diagnostics/pythagorean/index.html',url_for('practice'))
        body=body.replace('href="#video-course"','href="/learn/s01"').replace('观看讲解，边看边想','进入视频学习与作答')
        body=body.replace('此文件可离线打开，无需联网。视频学习答案与进度仅保存在当前浏览器，可导出，不上传。','本站的视频思考与练习答案保存在服务器，可在学习报告中导出。')
        configs={u['id']:assistant.widget({'kind':'geometry','unit_id':u['id']},u['title']) for u in course['units']}
        config=dict(configs['s01'],scenes=configs)
        body=body.replace('</body>',render_template('assistant_widget.html',assistant_config=config)+'</body>')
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
            if mode in MATH_UNITS:
                unit=MATH_UNITS[mode]
                return math_chapters.start_session([q for q in math_chapters.QUESTIONS if q['unit_id']==mode and q.get('type')!='handwriting'],unit['chapter'],mode)
            if mode not in ('mixed','handwriting','1','2','3') and mode not in SKILLS: abort(400)
            candidates=[q for q in QUESTIONS if (q.get('type')=='handwriting')==(mode=='handwriting') and (mode in ('mixed','handwriting') or str(q['level'])==mode or q['skill']==mode)]
            counts={r['question_id']:r['n'] for r in get_db().execute('SELECT question_id,COUNT(*) n FROM answers WHERE user_id=? GROUP BY question_id',(g.user['id'],))}
            # Prefer unseen variants, then progress from simpler to harder tasks.
            candidates.sort(key=lambda q:(counts.get(q['id'],0),q['level'],q['id']))
            selected=sorted(candidates[:6],key=lambda q:(q['level'],q['id']))
            sid=secrets.token_urlsafe(16)
            with get_db() as db:
                db.execute('INSERT INTO practice_sessions(id,user_id,chapter,plan,mode) VALUES(?,?,?,?,?)',(sid,g.user['id'],'pythagorean',json.dumps([q['id'] for q in selected]),mode))
            return redirect(url_for('question',id=sid))
        return render_template('practice.html',report=summarize([a for a in all_answers() if a['skill'] in SKILLS]))

    @app.route('/practice/<id>',methods=['GET','POST'])
    @login_required
    def question(id):
        row=owned_practice(id)
        plan,answered,todo=progress(row)
        if not todo: return redirect(url_for('practice_result',id=id))
        q=BY_ID[todo[0]]
        ws=ink_workspace('practice:'+id+':'+q['id'],q,q.get('board','blank'))
        q=json.loads(ws['question_snapshot'])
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
            written=q.get('type')=='handwriting'
            if written and not response: response='written'
            reasoning=request.form.get('reasoning','').strip()
            confidence=request.form.get('confidence','unknown')
            help_=request.form.get('help','unknown')
            if response not in {o['id'] for o in q['options']}|({'unsure','written'} if written else {'unsure'}) or len(reasoning)>10000 or confidence not in ('high','medium','low','unknown') or help_ not in ('independent','assisted','unknown'):
                abort(400,description='答案格式不正确，请返回检查。')
            doc=submitted_ink(ws)
            if written and response!='unsure' and not reasoning and not doc['strokes']:
                abort(400,description='请保留手写步骤、文字说明，或选择暂时不会。')
            correct=response==q['correct']
            with get_db() as db:
                db.execute('BEGIN IMMEDIATE')
                # Serialize with AI reply delivery so a concurrently supplied hint cannot
                # be missed by the earlier page-level read.
                hint=db.execute('SELECT 1 FROM hints WHERE session_id=? AND question_id=?',(id,q['id'])).fetchone() is not None
                hint=hint or assistant.practice_help(db,g.user['id'],id,q['id'])
                cur=db.execute('INSERT OR IGNORE INTO answers(session_id,user_id,question_id,question_snapshot,skill,response,reasoning,confidence,help,hint_used,correct,points,max_points,grading_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (id,g.user['id'],q['id'],json.dumps(q,ensure_ascii=False),q['skill'],response,reasoning,confidence,help_,int(hint),int(correct),q['points'] if correct else 0,q['points'],'pending' if written else 'graded'))
                if cur.rowcount:
                    ink.save_snapshot(db,g.user['id'],ws,doc,dict(response=response,reasoning=reasoning,confidence=confidence,help=help_),request.form.get('ink_token') or secrets.token_hex(24),answer_id=cur.lastrowid)
                if len(answered)+1==len(plan):
                    db.execute('UPDATE practice_sessions SET completed_at=CURRENT_TIMESTAMP WHERE id=?',(id,))
            return redirect(url_for('feedback',id=id,qid=q['id']))
        return render_template('question.html',q=q,practice=row,index=len(answered),count=len(plan),hint=hint,ink_config=ink_config(ws),
            practice_url=practice_url(row['chapter']),
            assistant_config=assistant.widget({'kind':'practice','session_id':id,'question_id':q['id']},q['title']))

    @app.get('/practice/<id>/feedback/<qid>')
    @login_required
    def feedback(id,qid):
        owned_practice(id)
        answer=get_db().execute('SELECT * FROM answers WHERE session_id=? AND question_id=? AND user_id=?',(id,qid,g.user['id'])).fetchone()
        if answer is None: abort(404)
        q=json.loads(answer['question_snapshot'])
        advice=ALL_SKILLS[q['skill']]
        return render_template('feedback.html',q=q,answer=answer,advice=advice,ink_versions=ink_versions(answer_id=answer['id']),
            practice_url=practice_url(q.get('chapter')),
            lesson_url=url_for('math_chapters.learn' if q['skill'] in MATH_UNITS else 'learn',unit_id=advice[1]),
            assistant_config=assistant.widget({'kind':'practice','session_id':id,'question_id':q['id']},q['title']),
            selected=next((o['text'] for o in q['options'] if o['id']==answer['response']),'暂时不会'))

    @app.get('/practice/<id>/result')
    @login_required
    def practice_result(id):
        row=owned_practice(id)
        rows=get_db().execute('SELECT * FROM answers WHERE session_id=? ORDER BY id',(id,)).fetchall()
        graded=[r for r in rows if r['grading_status']=='graded']
        return render_template('result.html',practice=row,rows=rows,pending=len(rows)-len(graded),earned=sum(r['points'] for r in graded),possible=sum(r['max_points'] for r in graded),practice_url=practice_url(row['chapter']))

    @app.get('/report')
    @login_required
    def report():
        rows=all_answers()
        lessons=get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? ORDER BY id DESC LIMIT 12',(g.user['id'],)).fetchall()
        drawings=get_db().execute('SELECT id,parent_id,created_at,question_snapshot,snapshot_svg,document,fields FROM ink_submissions WHERE user_id=? ORDER BY id DESC',(g.user['id'],)).fetchall()
        drawings=[dict(d,title=json.loads(d['question_snapshot']).get('title','手写作答'),note=json.loads(d['fields']).get('note',''),image='data:image/svg+xml;base64,'+base64.b64encode(d['snapshot_svg'].encode()).decode()) for d in drawings if json.loads(d['document'])['strokes'] or d['parent_id']][:50]
        html=render_template('report.html',report=summarize(rows,ALL_SKILLS),lessons=lessons,drawings=drawings,
            real_report=real_exams.report_data(g.user['id']),guided_report=guided.report_data(g.user['id']),ai_report=assistant.report_data(get_db(),g.user['id']),download=request.args.get('download')=='1')
        if request.args.get('download')=='1':
            # Inline local styles/scripts so the downloaded report can render formulas offline.
            css=(ROOT/'mathsite/static/site.css').read_text()+'\n'+(ROOT/'mathsite/static/ink.css').read_text()
            html=html.replace('<link rel="stylesheet" href="/static/site.css">','<style>'+css+'</style>')
            return app.response_class(html,headers={'Content-Disposition':'attachment; filename="learning-report.html"'})
        return html

    @app.get('/export')
    @login_required
    def export():
        answers=[dict(r) for r in all_answers()]
        for r in answers: r['question_snapshot']=json.loads(r['question_snapshot'])
        lessons=[dict(r) for r in get_db().execute('SELECT * FROM lesson_answers WHERE user_id=? ORDER BY id',(g.user['id'],))]
        drawings=[]
        for row in get_db().execute('SELECT * FROM ink_submissions WHERE user_id=? ORDER BY id',(g.user['id'],)):
            item=dict(row)
            for k in ('document','fields','background','question_snapshot'): item[k]=json.loads(item[k])
            drawings.append(item)
        response=jsonify(schema=3,kind='mathsite-learning-record',student=g.user['username'],answers=answers,lesson_answers=lessons,handwriting=drawings,
            real_exam_attempts=real_exams.export_data(g.user['id']),
            history_attempts=history.export_data(g.user['id']),
            math_reading_progress=[dict(r) for r in get_db().execute('SELECT unit_id,version,completed_at FROM math_unit_completions WHERE user_id=?',(g.user['id'],))],
            favorites=favorites.export_data(g.user['id']),
            guided_answers=[dict(r,question_snapshot=json.loads(r['question_snapshot'])) for r in get_db().execute('SELECT * FROM lesson_checkpoint_answers WHERE user_id=? ORDER BY id',(g.user['id'],))],
            guided_completions=[dict(r) for r in get_db().execute('SELECT * FROM lesson_completions WHERE user_id=?',(g.user['id'],))],
            ai_conversations=assistant.export_data(get_db(),g.user['id']),
            notice='客观结果自动核对；解题过程未自动评阅。帮助情况为学生自报，提示使用由服务器记录。')
        response.headers['Content-Disposition']='attachment; filename="learning-record.json"'
        return response

    @app.route('/ink/workspaces/<int:id>',methods=['GET','POST'])
    @login_required
    def ink_draft(id):
        db=get_db()
        ws=db.execute('SELECT * FROM ink_workspaces WHERE id=? AND user_id=?',(id,g.user['id'])).fetchone()
        if ws is None: abort(404)
        if request.method=='GET': return jsonify(ink.state(ws))
        data=request.get_json()
        if not isinstance(data,dict) or type(data.get('version')) is not int: abort(400)
        doc=ink.validate_doc(data.get('document'));fields=ink.validate_fields(data.get('fields',{}))
        # Submitted practice answers are immutable; use a separate correction workspace.
        if ws['context'].startswith('practice:'):
            _,sid,qid=ws['context'].split(':')
            if db.execute('SELECT 1 FROM answers WHERE user_id=? AND session_id=? AND question_id=?',(g.user['id'],sid,qid)).fetchone():
                return jsonify(error='本题已经提交，请从反馈页进入订正。'),410
        if ws['context'].startswith('real:'):
            _,sid,qid=ws['context'].split(':')
            if db.execute('SELECT 1 FROM exam_attempts WHERE user_id=? AND session_id=? AND question_id=?',(g.user['id'],sid,qid)).fetchone():
                return jsonify(error='本题已经提交，请从反馈页进入订正。'),410
        if ws['context'].startswith('history:'):
            _,sid,qid=ws['context'].split(':')
            if db.execute('SELECT 1 FROM history_attempts WHERE user_id=? AND session_id=? AND question_id=?',(g.user['id'],sid,qid)).fetchone():
                return jsonify(error='本题已经提交，请从反馈页进入订正。'),410
        with db:
            cur=db.execute('UPDATE ink_workspaces SET draft_document=?,draft_fields=?,version=version+1,updated_at=CURRENT_TIMESTAMP WHERE id=? AND version=?',
                (json.dumps(doc),json.dumps(fields,ensure_ascii=False),id,data['version']))
        ws=db.execute('SELECT * FROM ink_workspaces WHERE id=?',(id,)).fetchone()
        if not cur.rowcount: return jsonify(error='另一窗口或设备保存了新版本；本机草稿已保留，请选择要继续的版本。',state=ink.state(ws)),409
        return jsonify(ink.state(ws))

    def owned_ink(id):
        row=get_db().execute('SELECT * FROM ink_submissions WHERE id=? AND user_id=?',(id,g.user['id'])).fetchone()
        if row is None: abort(404)
        return row

    @app.get('/ink/submissions/<int:id>/image.svg')
    @login_required
    def ink_image(id):
        row=owned_ink(id)
        return app.response_class(row['snapshot_svg'],mimetype='image/svg+xml',headers={'Content-Security-Policy':"default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"})

    @app.get('/ink/submissions/<int:id>/download')
    @login_required
    def ink_download(id):
        row=dict(owned_ink(id))
        for k in ('document','fields','background','question_snapshot'): row[k]=json.loads(row[k])
        result=jsonify(row)
        result.headers['Content-Disposition']=f'attachment; filename="handwriting-{id}.json"'
        return result

    @app.route('/ink/submissions/<int:id>/revise',methods=['GET','POST'])
    @login_required
    def ink_revise(id):
        original=owned_ink(id);snapshot=json.loads(original['question_snapshot'])
        ancestor=original
        while ancestor['parent_id']:
            ancestor=owned_ink(ancestor['parent_id'])
        history_link=get_db().execute('SELECT session_id,question_id FROM history_attempts WHERE ink_submission_id=? AND user_id=?',(ancestor['id'],g.user['id'])).fetchone()
        revision_return_url=url_for('history.feedback',sid=history_link['session_id'],qid=history_link['question_id']) if history_link else url_for('report')
        background=json.loads(original['background'])
        if background.get('id')=='blank-v1' and snapshot.get('stemHtml'):
            from .exam_figures import figure_board
            background=figure_board(snapshot['stemHtml'])
        ws=ink_workspace('revision:'+str(id),snapshot,background,json.loads(original['document']))
        if request.method=='POST':
            doc=submitted_ink(ws);note=request.form.get('note','').strip()
            if len(note)>10000 or (not doc['strokes'] and not note): abort(400,description='请留下订正笔迹或说明。')
            with get_db() as db:
                ink.save_snapshot(db,g.user['id'],ws,doc,{'note':note},request.form.get('ink_token') or secrets.token_hex(24),answer_id=original['answer_id'],lesson_id=original['lesson_answer_id'],parent_id=id)
            flash('订正已另存为新版本，首次作答和原有分数没有被覆盖。','success')
            return redirect(revision_return_url)
        if original['answer_id']:
            linked=get_db().execute('SELECT session_id,question_id FROM answers WHERE id=?',(original['answer_id'],)).fetchone()
            descriptor={'kind':'practice','session_id':linked['session_id'],'question_id':linked['question_id']}
        elif original['lesson_answer_id']:
            linked=get_db().execute('SELECT unit_id FROM lesson_answers WHERE id=?',(original['lesson_answer_id'],)).fetchone()
            descriptor={'kind':'lesson','unit_id':linked['unit_id']}
        elif history_link:
            descriptor={'kind':'history','question_id':history_link['question_id']}
        else:
            linked=get_db().execute('SELECT session_id,question_id FROM exam_attempts WHERE ink_submission_id=? AND user_id=?',(ancestor['id'],g.user['id'])).fetchone()
            if not linked:abort(404)
            descriptor={'kind':'real','exam_session_id':linked['session_id'],'question_id':linked['question_id']}
        return render_template('revise.html',original=original,q=snapshot,ink_config=ink_config(ws),
            favorite_kind={'real':'real','practice':'math','lesson':'math-lesson','history':'history'}[descriptor['kind']],
            favorite_target=descriptor.get('question_id',descriptor.get('unit_id')),
            real_stem=real_exams.rendered(snapshot['stemHtml']) if descriptor['kind']=='real' else None,
            revision_return_url=revision_return_url,
            assistant_config=assistant.widget(descriptor,snapshot.get('title','订正思路')) if descriptor['kind']!='history' else None)

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error(e):
        return render_template('error.html',message=e.description if e.code!=404 else '没有找到这份页面或记录。'),e.code
    return app
