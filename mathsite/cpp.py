"""C++ learning, versioned drafts, durable jobs and evidence-based chapter reports."""
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
import json
import os
from pathlib import Path
import re
import secrets
import time
from flask import Blueprint,abort,current_app,g,jsonify,redirect,render_template,request,send_file,session,url_for
from .db import get_db
from .cpp_content import BOOKS,CHAPTERS,ALL_TASKS as TASKS,TEXTBOOKS,VERSION,public_task,textbook_tasks
from . import assistant,cpp_runner,cpp_lessons
bp=Blueprint('cpp',__name__,url_prefix='/cpp')
SCHEMA='''
CREATE TABLE IF NOT EXISTS cpp_checkpoints (
 id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),chapter_id TEXT NOT NULL,
 version TEXT NOT NULL,step INTEGER NOT NULL,choice INTEGER NOT NULL,correct INTEGER NOT NULL,
 snapshot TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(user_id,chapter_id,version,step)
);
CREATE TABLE IF NOT EXISTS cpp_drafts (
 user_id INTEGER NOT NULL REFERENCES users(id),task_id TEXT NOT NULL,code TEXT NOT NULL,stdin TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,task_id)
);
CREATE TABLE IF NOT EXISTS cpp_runs (
 id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),task_id TEXT NOT NULL,version TEXT NOT NULL,
 token TEXT NOT NULL,action TEXT NOT NULL CHECK(action IN ('run','submit')),code TEXT NOT NULL,stdin TEXT NOT NULL,
 help TEXT NOT NULL,reflection TEXT NOT NULL,snapshot TEXT NOT NULL,status TEXT NOT NULL,result TEXT,
 started_at REAL NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,finished_at TEXT,
 UNIQUE(user_id,token)
);
CREATE INDEX IF NOT EXISTS cpp_runs_owner ON cpp_runs(user_id,task_id,created_at);
CREATE INDEX IF NOT EXISTS cpp_checks_owner ON cpp_checkpoints(user_id,chapter_id,version);
'''
LABELS={'ok':'运行完成','passed':'全部测试通过','failed':'仍有测试未通过','compile_error':'编译错误','compile_failure':'编译未完成','runtime_error':'运行异常','timeout':'超过运行时间','memory_limit':'超过内存限制','output_limit':'输出过多','file_limit':'临时文件超限','unavailable':'执行环境不可用','interrupted':'执行中断','wrong_answer':'输出不符合要求','running':'正在编译 / 运行'}
LABELS['recorded']='实验记录已保存 · 待核对解释'

def init_app(app):
    app.config.setdefault('CPP_BOOK_DIR',os.environ.get('CPP_BOOK_DIR',str(Path(app.config['DATABASE']).parent/'books/cpp')))
    app.config.setdefault('CPP_SYNC',False)
    app.extensions['cpp_executor']=ThreadPoolExecutor(max_workers=2,thread_name_prefix='cpp-runner')
    app.register_blueprint(bp)

@bp.before_request
def require_login():
    if not g.user:
        if request.is_json or '/jobs/' in request.path:return jsonify(error='登录已过期，请重新登录。'),401
        return redirect(url_for('login'))

def chapter_or_404(id):
    if id not in CHAPTERS:abort(404)
    return CHAPTERS[id]

def task_or_404(id):
    task=TASKS.get(id)
    if task is None:abort(404)
    return task,chapter_or_404(task.get('chapter',id))

def dumps(value):return json.dumps(value,ensure_ascii=False)

def checks(id):
    return get_db().execute('SELECT * FROM cpp_checkpoints WHERE user_id=? AND chapter_id=? AND version=? ORDER BY id',(g.user['id'],id,VERSION)).fetchall()

def book_available(id):return (Path(current_app.config['CPP_BOOK_DIR'])/(id+'.pdf')).is_file()

@bp.get('/')
def catalog():
    states={r['chapter_id']:r['n'] for r in get_db().execute('SELECT chapter_id,COUNT(DISTINCT step) n FROM cpp_checkpoints WHERE user_id=? AND version=? GROUP BY chapter_id',(g.user['id'],VERSION))}
    progress=cpp_lessons.coverage(g.user['id'])
    video_states={id:sum(bool(progress.get(s['id'])) for s in cpp_lessons.chapter_sections(id)) for id in CHAPTERS}
    return render_template('cpp_catalog.html',books=BOOKS,states=states,available={b['id']:book_available(b['id']) for b in BOOKS},video_sections=cpp_lessons.COURSE['sections'],video_states=video_states,
        prediction_count=sum(len(s['checkpoints']) for s in cpp_lessons.COURSE['sections'].values()),task_count=len(TASKS))

@bp.get('/books/<id>')
def book(id):
    if id not in {b['id'] for b in BOOKS}:abort(404)
    if not book_available(id):abort(503,description='教材文件尚未安装，请联系管理员。')
    return send_file(Path(current_app.config['CPP_BOOK_DIR'])/(id+'.pdf'),mimetype='application/pdf',conditional=True)

@bp.get('/exercises/<id>')
def exercises(id):
    chapter=chapter_or_404(id);tasks=textbook_tasks(chapter=id);db=get_db();expire(db)
    # Show the latest submission for the current task edition; a custom run is
    # not evidence that the exercise has been completed.
    rows=db.execute("SELECT task_id,version,status,action FROM cpp_runs WHERE user_id=? ORDER BY started_at,id",(g.user['id'],)).fetchall()
    states={};valid={t['id']:t['version'] for t in tasks}
    for row in rows:
        tid=row['task_id']
        if valid.get(tid)!=row['version']:continue
        if row['action']=='run':
            states.setdefault(tid,'已有试运行');continue
        if row['status'] in ('unavailable','interrupted','compile_failure','running'):continue
        states[tid]=('输出已通过' if row['status']=='passed' else '观察记录待核对' if row['status']=='recorded' else '需要复习')
    selected=request.args.get('filter','all')
    if selected not in ('all','unanswered','review','submitted'):selected='all'
    def visible(task):
        state=states.get(task['id'],'尚未作答')
        if selected=='unanswered':return state in ('尚未作答','已有试运行')
        if selected=='review':return state in ('需要复习','观察记录待核对')
        if selected=='submitted':return state not in ('尚未作答','已有试运行')
        return True
    groups=[dict(section=s,tasks=[t for t in tasks if t['section']==s['id'] and visible(t)]) for s in cpp_lessons.chapter_sections(id)]
    return render_template('cpp_exercises.html',chapter=chapter,groups=groups,states=states,selected=selected,
        total=len(tasks),submitted=sum(v not in ('尚未作答','已有试运行') for v in states.values()),
        passed=sum(v=='输出已通过' for v in states.values()),supplement=public_task(TASKS[id]))

@bp.route('/learn/<id>',methods=['GET','POST'])
def learn(id):
    c=chapter_or_404(id);rows=checks(id);done={r['step'] for r in rows}
    if request.method=='POST':
        try:step=int(request.form.get('step',''));choice=int(request.form.get('choice',''))
        except ValueError:abort(400)
        if step not in range(len(c['steps'])) or choice not in range(len(c['steps'][step]['options'])):abort(400)
        if step and step-1 not in done:abort(409)
        if step not in done:
            q=c['steps'][step]
            with get_db() as db:db.execute('INSERT OR IGNORE INTO cpp_checkpoints(user_id,chapter_id,version,step,choice,correct,snapshot) VALUES(?,?,?,?,?,?,?)',(g.user['id'],id,VERSION,step,choice,int(choice==q['correct']),dumps(q)))
        return redirect(url_for('cpp.learn',id=id,feedback=step,legacy=1)+'#step-'+str(step))
    feedback=request.args.get('feedback');feedback=int(feedback) if feedback in ('0','1') else None
    # Explanations are only rendered after an actual answer has been saved.
    shown=[]
    for i,q in enumerate(c['steps']):
        if i>0 and i-1 not in done:break
        row=next((r for r in rows if r['step']==i),None)
        shown.append(dict(index=i,question=q['question'],options=q['options'],answer=row,explanation=q['explanation'] if row else None,derive=q['derive'] if row else None))
        if feedback==i:break
    return render_template('cpp_learn.html',chapter=c,steps=shown,done=done,feedback=feedback,available=book_available(c['book']),chapters=CHAPTERS,
        textbook=TEXTBOOKS.get(id), textbook_exercises=textbook_tasks(chapter=id),
        video_sections=[] if request.args.get('legacy')=='1' else cpp_lessons.chapter_sections(id),video_progress=cpp_lessons.coverage(g.user['id']),assistant_config=assistant.widget({'kind':'cpp_lesson','chapter_id':id},c['title']+' · C++ 讲解'))

@bp.get('/practice/<id>')
def practice(id):
    task,c=task_or_404(id);db=get_db();draft=db.execute('SELECT * FROM cpp_drafts WHERE user_id=? AND task_id=?',(g.user['id'],id)).fetchone()
    expire(db)
    runs=db.execute('SELECT * FROM cpp_runs WHERE user_id=? AND task_id=? ORDER BY started_at DESC LIMIT 12',(g.user['id'],id)).fetchall()
    return render_template('cpp_practice.html',chapter=c,task=public_task(TASKS[id]),draft=draft,runs=runs,labels=LABELS,
        config={'task':id,'user':g.user['id'],'csrf':session['csrf'],'reflection_required':bool(task.get('reflection_required')),'version':draft['version'] if draft else 0,'draft_url':url_for('cpp.draft',id=id),'jobs_url':url_for('cpp.run',id=id),'active':next((r['id'] for r in runs if r['status']=='running'),None)},
        assistant_config=assistant.widget({'kind':'cpp_practice','chapter_id':c['id'],'task_id':id},task['title']+' · C++ 练习'))

def text_fields(data):
    if not isinstance(data,dict):abort(400)
    code,stdin=data.get('code'),data.get('stdin','')
    if not isinstance(code,str) or len(code.encode())>32768 or '\x00' in code:abort(400)
    if not isinstance(stdin,str) or len(stdin.encode())>16384 or '\x00' in stdin:abort(400)
    return code,stdin

@bp.post('/draft/<id>')
def draft(id):
    task_or_404(id);data=request.get_json();code,stdin=text_fields(data)
    if type(data.get('version')) is not int:abort(400)
    with get_db() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT * FROM cpp_drafts WHERE user_id=? AND task_id=?',(g.user['id'],id)).fetchone()
        version=row['version'] if row else 0
        if version!=data['version']:return jsonify(error='另一页面已更新草稿。请先复制当前代码，再刷新核对。',version=version),409
        db.execute('INSERT INTO cpp_drafts(user_id,task_id,code,stdin,version) VALUES(?,?,?,?,?) ON CONFLICT(user_id,task_id) DO UPDATE SET code=excluded.code,stdin=excluded.stdin,version=excluded.version,updated_at=CURRENT_TIMESTAMP',(g.user['id'],id,code,stdin,version+1))
    return jsonify(version=version+1)

def expire(db):
    with db:db.execute("UPDATE cpp_runs SET status='interrupted',result=?,finished_at=CURRENT_TIMESTAMP WHERE status='running' AND started_at<?",(dumps({'status':'interrupted','message':'服务重启或执行超时。代码与记录已保存，可以重新运行。'}),time.time()-90))

def help_used(db,uid,id):
    return bool(db.execute("SELECT 1 FROM ai_conversations c JOIN ai_messages m ON m.conversation_id=c.id WHERE c.user_id=? AND c.context_key=? AND m.role='assistant'",(uid,'cpp_practice:'+TASKS[id]['version']+':'+id)).fetchone())

@bp.post('/practice/<id>/jobs')
def run(id):
    task,_=task_or_404(id);data=request.get_json();code,stdin=text_fields(data);action=data.get('action');token=data.get('token')
    if action not in ('run','submit') or not isinstance(token,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{16,80}',token):abort(400)
    help=data.get('help','unknown');reflection=data.get('reflection','')
    if help not in ('independent','hint','unknown') or not isinstance(reflection,str) or len(reflection)>2000:abort(400)
    if action=='submit' and task.get('reflection_required') and not reflection.strip():
        return jsonify(error='请先写下数学步骤、预测或实验观察，再提交保存。'),400
    db=get_db();expire(db)
    with db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT * FROM cpp_runs WHERE user_id=? AND token=?',(g.user['id'],token)).fetchone()
        if old:
            if old['code']!=code or old['stdin']!=stdin or old['action']!=action or old['task_id']!=id:abort(409)
            return jsonify(job_data(old))
        active=db.execute("SELECT user_id FROM cpp_runs WHERE status='running'").fetchall()
        if len(active)>=2 or any(r['user_id']==g.user['id'] for r in active):return jsonify(error='已有程序在运行，请等它结束后再试。'),429
        if db.execute('SELECT COUNT(*) FROM cpp_runs WHERE user_id=? AND started_at>?',(g.user['id'],time.time()-300)).fetchone()[0]>=20:return jsonify(error='运行较频繁，请稍后再试。'),429
        if help_used(db,g.user['id'],id):help='hint'
        jid=secrets.token_urlsafe(18)
        db.execute('INSERT INTO cpp_runs(id,user_id,task_id,version,token,action,code,stdin,help,reflection,snapshot,status,started_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (jid,g.user['id'],id,task['version'],token,action,code,stdin,help,reflection,dumps(public_task(task)),'running',time.time()))
    app=current_app._get_current_object()
    if app.config['CPP_SYNC']:execute(app,jid)
    else:app.extensions['cpp_executor'].submit(execute,app,jid)
    return jsonify(job_data(db.execute('SELECT * FROM cpp_runs WHERE id=?',(jid,)).fetchone())),202

def execute(app,id):
    with app.app_context():
        db=get_db();row=db.execute('SELECT * FROM cpp_runs WHERE id=?',(id,)).fetchone()
        if not row or row['status']!='running':return
        try:
            task=TASKS[row['task_id']];observe=task.get('assessment')=='observation' and row['action']=='submit'
            result=cpp_runner.evaluate(row['code'],row['stdin'],task['cases'] if row['action']=='submit' and not observe else None)
            if observe and result['status'] not in ('unavailable','interrupted','compile_failure'):
                result.update(observed_status=result['status'],status='recorded',message='代码、运行或编译现象及你的解释已保存。开放题与实验需要核对过程，不自动判定已经掌握。')
        except Exception:
            app.logger.exception('C++ job failed: %s',id)
            result={'status':'unavailable','message':'执行环境异常。代码已保存，请稍后重试或联系管理员。'}
        with db:db.execute("UPDATE cpp_runs SET status=?,result=?,finished_at=CURRENT_TIMESTAMP WHERE id=? AND status='running'",(result['status'],dumps(result),id))

def job_data(row):
    return dict(id=row['id'],status=row['status'],label=LABELS.get(row['status'],row['status']),action=row['action'],result=json.loads(row['result']) if row['result'] else None,url=url_for('cpp.job',id=row['id']),detail_url=url_for('cpp.attempt',id=row['id']))

def owned_run(id):
    expire(get_db());row=get_db().execute('SELECT * FROM cpp_runs WHERE id=? AND user_id=?',(id,g.user['id'])).fetchone()
    if not row:abort(404)
    return row

@bp.get('/jobs/<id>')
def job(id):return jsonify(job_data(owned_run(id)))

@bp.get('/attempts/<id>')
def attempt(id):
    row=owned_run(id)
    return render_template('cpp_attempt.html',run=row,result=json.loads(row['result']) if row['result'] else {},task=json.loads(row['snapshot']),labels=LABELS)

def report_data():
    db=get_db();expire(db)
    rows=db.execute('SELECT * FROM cpp_runs WHERE user_id=? ORDER BY started_at',(g.user['id'],)).fetchall();result=[]
    for id,c in CHAPTERS.items():
        runs=[r for r in rows if r['task_id']==id];submitted=[r for r in runs if r['action']=='submit' and r['status'] not in ('running','unavailable','interrupted','compile_failure')]
        last=submitted[-1] if submitted else None;gates=checks(id);data=json.loads(last['result']) if last else {}
        status='尚未测到';advice='先完成两次推理，再独立尝试配套代码题。'
        if last:
            if last['status']=='passed':
                status='独立通过本题' if last['help']=='independent' else '提示后通过本题' if last['help']=='hint' else '已通过，独立性待确认'
                advice='换一组输入解释输出，再隔一天独立重写；单题通过不代表全章掌握。'
            elif last['status']=='compile_error':status='语法 / 类型待核对';advice='从第一条编译错误的行列开始，只改一个原因，再编译确认。'
            else:
                status='逻辑 / 边界待核对';failed=[t['label'] for t in data.get('tests',[]) if not t['passed']]
                advice=('优先手算这些情况：'+'、'.join(failed)+'。') if failed else '先用最小输入跟踪每一步，核对运行异常。'
                if any(t['status']=='timeout' for t in data.get('tests',[])):advice+='检查循环是否终止以及算法复杂度。'
        elif runs:status='已有试运行，尚未提交评测';advice='试运行只验证你提供的输入；请提交后检查其他边界。'
        gaps=[dict(question=json.loads(r['snapshot'])['question'],selected=json.loads(r['snapshot'])['options'][r['choice']],explanation=json.loads(r['snapshot'])['explanation']) for r in gates if not r['correct']]
        result.append(dict(prediction_gaps=gaps,compile_errors=sum(r['status']=='compile_error' for r in runs),chapter=c,status=status,advice=advice,last=last,result=data,attempts=len(runs),submissions=len(submitted),checks=len(gates),first_correct=sum(r['correct'] for r in gates)))
    textbook=[]
    for task in textbook_tasks():
        attempts=[r for r in rows if r['task_id']==task['id']]
        submissions=[r for r in attempts if r['action']=='submit' and r['version']==task['version'] and r['status'] not in ('running','unavailable','interrupted','compile_failure')]
        last=submissions[-1] if submissions else None
        label='尚未作答';advice=task['review_guide']
        if last:
            if task['assessment']=='observation':label='观察记录待核对';advice='对照原题目标核对代码、现象与解释。'+advice
            elif last['status']=='passed':label='独立通过输出核验' if last['help']=='independent' else '输出已通过，需核对独立性';advice='输出正确仍需说明数学步骤。'+advice
            elif last['status']=='compile_error':label='语法待核对';advice='从第一条编译诊断开始检查。'+advice
            else:label='计算或表达步骤待核对'
        elif attempts:label='已有试运行，尚未提交'
        textbook.append(dict(task=task,chapter=CHAPTERS[task['chapter']],attempts=len(attempts),last=last,status=label,advice=advice))
    tested={r['chapter']['id'] for r in result if r['last']}
    tested.update(t['task']['chapter'] for t in textbook if t['last'])
    return dict(video=cpp_lessons.report(g.user['id']),chapters=result,textbook=textbook,total_runs=len(rows),tested=len(tested),
        passed=sum(r['last'] is not None and r['last']['status']=='passed' for r in result)+sum(t['last'] is not None and t['last']['status']=='passed' for t in textbook))

def cpp_ai_report():
    result=assistant.report_data(get_db(),g.user['id'])
    result['conversations']=[c for c in result['conversations'] if c['chapter'].startswith('cpp:')]
    result['groups']=[c for c in result['groups'] if c['skill'].startswith('cpp:')]
    result['message_count']=sum(c['message_count'] for c in result['conversations'])
    return result

@bp.get('/report')
def report():return render_template('cpp_report.html',report=report_data(),ai_report=cpp_ai_report(),download=False)

@bp.get('/report/download')
def download_report():
    html=render_template('cpp_report.html',report=report_data(),ai_report=cpp_ai_report(),download=True)
    # Standalone report keeps CSS inline; no student data is sent to a third party.
    html=html.replace('<link rel="stylesheet" href="/static/site.css">','<style>'+ (Path(__file__).parent/'static/site.css').read_text()+'</style>')
    return current_app.response_class(html,headers={'Content-Disposition':'attachment; filename="cpp-learning-report.html"'},mimetype='text/html')

@bp.get('/export')
def export():
    rows=[dict(r) for r in get_db().execute('SELECT * FROM cpp_runs WHERE user_id=? ORDER BY started_at',(g.user['id'],))]
    for r in rows:
        for key in ('snapshot','result'):r[key]=json.loads(r[key]) if r[key] else None
    return jsonify(subject='cpp',user=g.user['username'],version=VERSION,video=cpp_lessons.export(g.user['id']),runs=rows,ai_conversations=[c for c in assistant.export_data(get_db(),g.user['id']) if c['chapter'].startswith('cpp:')],checkpoints=[dict(r) for r in get_db().execute('SELECT * FROM cpp_checkpoints WHERE user_id=?',(g.user['id'],))])
