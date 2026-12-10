"""Account-owned bookmarks of canonical questions, never answers or session IDs."""
import json
import re
import secrets
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, session, url_for
from markupsafe import Markup, escape
from .db import get_db

bp = Blueprint('favorites', __name__, url_prefix='/favorites')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS question_favorites (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 kind TEXT NOT NULL, target TEXT NOT NULL, subject TEXT NOT NULL,
 chapter TEXT NOT NULL, title TEXT NOT NULL, prompt TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,kind,target)
);
CREATE INDEX IF NOT EXISTS favorites_owner ON question_favorites(user_id,id DESC);
'''
KINDS = {'real':'真题实盘', 'math':'数学练习', 'math-gate':'数学视频思考题',
         'math-lesson':'数学讲解提问', 'cpp':'编程练习与实验', 'cpp-gate':'编程视频思考题',
         'cpp-example':'编程教材例题', 'cpp-step':'编程章节预测', 'method':'学习方法例题与练习', 'history':'历史练习'}
SUBJECTS = {'math':'数学', 'cpp':'C++ 编程', 'methods':'学习方法', 'history':'初中历史'}

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]
    def handle_data(self, data): self.parts.append(data)
    def handle_starttag(self, tag, attrs):
        if tag=='img': self.parts.append(dict(attrs).get('alt','〔题图〕'))

def plain(value):
    p=PlainText(); p.feed(value); return ' '.join(p.parts).strip()

@lru_cache(maxsize=4)
def method_questions(mtime):
    # Read only titles and prompts, never the expandable solutions.
    text=(Path(__file__).resolve().parents[1]/'docs/how-to-solve-it.html').read_text()
    items={}
    for anchor in ('box','jugs','square','triangle','cubes','practice-a','practice-b','practice-c'):
        tag='article' if anchor.startswith('practice-') else 'section'
        m=re.search(r'<'+tag+r'\b[^>]*id="'+anchor+r'"[^>]*>(.*?)</'+tag+'>',text,re.S)
        if m:
            title=re.search(r'<h[23]>(.*?)</h[23]>',m[1],re.S)
            # Only the marked question paragraph, never hints or solutions.
            prompt=re.search(r'<p data-favorite-prompt>(.*?)</p>',m[1],re.S)
            if title and prompt:
                items[anchor]=(plain(title[1]),plain(prompt[1]))
    return items

def real_row(target):
    return get_db().execute('''SELECT q.*,p.name paper_name,p.source_file paper_source,p.sha256 paper_sha
        FROM exam_questions q JOIN exam_papers p ON p.id=q.paper_id WHERE q.id=? AND q.missing=0''',(target,)).fetchone()

def resolve(kind, target):
    """Allowlisted source lookup. Returned previews contain no grading fields."""
    from .math_catalog import BY_ID, CHAPTER_TITLES
    from .cpp_content import ALL_TASKS as TASKS, CHAPTERS
    from .cpp_lessons import COURSE
    course,manifest=current_app.extensions['favorite_course']
    subject='cpp' if kind.startswith('cpp') else 'math'
    title=prompt=chapter=url=''
    if kind=='real':
        from .real_exams import question
        row=real_row(target)
        if row is None:return None
        q=question(row);title=q['title'];prompt=plain(q['stemHtml']);chapter=q['chapterId']
        ch=get_db().execute('SELECT title FROM exam_knowledge WHERE id=?',(chapter,)).fetchone()
        chapter=ch['title'] if ch else chapter
    elif kind=='history':
        from .history_content import BY_ID as HISTORY, CHAPTERS as HISTORY_CHAPTERS
        q=HISTORY.get(target)
        if not q:return None
        subject='history';title=q['title'];prompt=q['prompt'];chapter=HISTORY_CHAPTERS[q['chapter']]
    elif kind=='math':
        q=BY_ID.get(target)
        if not q:return None
        title=q['title'];prompt=q['prompt'];chapter=CHAPTER_TITLES[q.get('chapter','pythagorean')]
    elif kind in ('math-gate','math-lesson'):
        parts=target.split(':');unit=next((u for u in course['units'] if u['id']==parts[0]),None)
        if not unit:return None
        chapter='勾股定理 · '+unit['title'];title=unit['title'];prompt=unit['question']
        url=url_for('learn',unit_id=unit['id'])
        if kind=='math-gate':
            if len(parts)!=3 or parts[1]!=manifest['fingerprint']:return None
            gate=next((q for q in unit['checkpoints'] if q['id']==parts[2]),None)
            if not gate:return None
            title+=' · 思考 '+gate['id'];prompt=gate['question'];url+='#guided-video'
        elif len(parts)!=1:return None
    elif kind=='cpp':
        q=TASKS.get(target)
        if not q:return None
        c=CHAPTERS[q.get('chapter',target)];chapter=c['book_name']+'篇 · '+c['title']
        title=q['title'];prompt=q['prompt'];url=url_for('cpp.practice',id=target)
    elif kind in ('cpp-gate','cpp-example'):
        parts=target.split(':');s=COURSE['sections'].get(parts[0])
        if not s or len(parts)!=3 or parts[1]!=s['fingerprint']:return None
        c=CHAPTERS[s['chapter']];chapter=c['book_name']+'篇 · '+c['title'];url=url_for('cpp_lessons.lesson',id=s['id'])
        if kind=='cpp-gate':
            if not parts[2].isdigit() or str(int(parts[2]))!=parts[2]:return None
            index=int(parts[2])
            if index>=len(s['checkpoints']):return None
            title=s['title']+f' · 思考 {index+1}';prompt=s['checkpoints'][index]['question'];url+='#cpp-thinking'
        else:
            q=next((e for e in s.get('examples',[]) if e['id']==parts[2]),None)
            if not q:return None
            title=q['label']+' · '+q['title'];prompt=q['prompt'];url+='#example-'+q['id']
    elif kind=='cpp-step':
        parts=target.split(':');c=CHAPTERS.get(parts[0])
        if not c or len(parts)!=2 or parts[1] not in ('0','1'):return None
        index=int(parts[1]);title=c['title']+f' · 章节预测 {index+1}';prompt=c['steps'][index]['question']
        chapter=c['book_name']+'篇 · '+c['title'];url=url_for('cpp.learn',id=c['id'],legacy=1)+'#step-'+str(index)
    elif kind=='method':
        path=Path(__file__).resolve().parents[1]/'docs/how-to-solve-it.html'
        item=method_questions(path.stat().st_mtime_ns).get(target)
        if not item:return None
        subject='methods';chapter='怎样解题';title,prompt=item;url=url_for('reading.how_to_solve_it')+'#'+target
    else:return None
    return dict(kind=kind,target=target,subject=subject,chapter=chapter,title=title,prompt=prompt[:6000],url=url)

def saved_keys():
    if not hasattr(g,'favorite_keys'):
        g.favorite_keys={r['kind']+':'+r['target'] for r in get_db().execute('SELECT kind,target FROM question_favorites WHERE user_id=?',(g.user['id'],))} if g.user else set()
    return g.favorite_keys

def button(kind,target):
    if not g.user:return ''
    target=str(target); saved=kind+':'+target in saved_keys()
    return Markup('<span class="favorite-control"><button type="button" class="favorite-button" data-favorite-kind="{}" data-favorite-target="{}" aria-pressed="{}">{}</button><span class="favorite-status" role="status"></span></span>').format(
        escape(kind),escape(target),'true' if saved else 'false','★ 已收藏' if saved else '☆ 收藏题目')

@bp.before_request
def auth():
    if not g.user:
        if request.is_json:return jsonify(error='登录已过期，请重新登录后收藏。'),401
        return redirect(url_for('login'))

@bp.post('/set')
def set_favorite():
    data=request.get_json(silent=True)
    if not isinstance(data,dict):abort(400)
    kind,target,saved=data.get('kind'),data.get('target'),data.get('saved')
    if not isinstance(kind,str) or kind not in KINDS or not isinstance(target,str) or not 1<=len(target)<=240 or type(saved) is not bool:abort(400)
    if saved:
        item=resolve(kind,target)
        if item is None:return jsonify(error='题目已更新或暂不可用，请刷新题目后重试。'),404
        with get_db() as db:
            db.execute('INSERT INTO question_favorites(user_id,kind,target,subject,chapter,title,prompt) VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id,kind,target) DO NOTHING',
                       (g.user['id'],kind,target,item['subject'],item['chapter'],item['title'],item['prompt']))
    else:
        # Removed/retired questions can still be unstarred.
        with get_db() as db:db.execute('DELETE FROM question_favorites WHERE user_id=? AND kind=? AND target=?',(g.user['id'],kind,target))
    return jsonify(kind=kind,target=target,saved=saved)

@bp.get('/state')
def state():
    return jsonify(saved=sorted(saved_keys()))

@bp.get('/')
def catalog():
    subject=request.args.get('subject','');kind=request.args.get('kind','');chapter=request.args.get('chapter','');query=request.args.get('q','').strip()[:120]
    if subject not in SUBJECTS:subject=''
    if kind not in KINDS:kind=''
    clauses=['user_id=?'];params=[g.user['id']]
    for name,value in [('subject',subject),('kind',kind),('chapter',chapter)]:
        if value:clauses.append(name+'=?');params.append(value)
    if query:
        clauses.append('(instr(title,?)>0 OR instr(prompt,?)>0)');params.extend([query,query])
    where=' AND '.join(clauses);db=get_db();total=db.execute('SELECT COUNT(*) FROM question_favorites WHERE '+where,params).fetchone()[0]
    pages=max(1,(total+19)//20);page=max(1,min(request.args.get('page',1,type=int) or 1,pages))
    items=[]
    for row in db.execute('SELECT * FROM question_favorites WHERE '+where+' ORDER BY id DESC LIMIT 20 OFFSET ?',params+[(page-1)*20]):
        item=dict(row);current=resolve(row['kind'],row['target']);item['url']=current['url'] if current else None;items.append(item)
    chapters=[r[0] for r in db.execute('SELECT DISTINCT chapter FROM question_favorites WHERE user_id=? ORDER BY chapter',(g.user['id'],))]
    return render_template('favorites.html',items=items,total=total,page=page,pages=pages,subjects=SUBJECTS,kinds=KINDS,chapters=chapters,filters=dict(subject=subject,kind=kind,chapter=chapter,q=query))

@bp.post('/<int:id>/practice')
def practice(id):
    row=get_db().execute('SELECT * FROM question_favorites WHERE id=? AND user_id=?',(id,g.user['id'])).fetchone()
    if row is None:abort(404)
    if resolve(row['kind'],row['target']) is None:abort(404,description='题目已更新或暂不可练习。')
    if row['kind'] not in ('math','real','history'):abort(400)
    sid=secrets.token_urlsafe(16)
    with get_db() as db:
        if row['kind']=='history':
            from .history_content import BY_ID as HISTORY
            from .history import filters_from
            db.execute('INSERT INTO history_sessions(id,user_id,plan,filters) VALUES(?,?,?,?)',
                       (sid,g.user['id'],json.dumps([HISTORY[row['target']]],ensure_ascii=False),json.dumps(filters_from({}))))
            return redirect(url_for('history.solve',sid=sid))
        if row['kind']=='math':
            from .math_catalog import BY_ID
            q=BY_ID[row['target']];mode='handwriting' if q.get('type')=='handwriting' else q['skill']
            if q.get('chapter'):
                from .math_chapters import start_session
                return start_session([q],q['chapter'],mode)
            db.execute('INSERT INTO practice_sessions(id,user_id,chapter,plan,mode) VALUES(?,?,?,?,?)',(sid,g.user['id'],'pythagorean',json.dumps([q['id']]),mode))
            return redirect(url_for('question',id=sid))
        from .real_exams import question
        q=question(real_row(row['target']))
        db.execute('INSERT INTO exam_sessions(id,user_id,plan,filters) VALUES(?,?,?,?)',(sid,g.user['id'],json.dumps([q],ensure_ascii=False),'{}'))
        return redirect(url_for('real.solve',sid=sid))

def export_data(user_id):
    return [dict(r) for r in get_db().execute('SELECT kind,target,subject,chapter,title,prompt,created_at FROM question_favorites WHERE user_id=? ORDER BY id',(user_id,))]

@bp.get('/export')
def export():
    response=jsonify(kind='question-favorites',version=1,questions=export_data(g.user['id']))
    response.headers['Content-Disposition']='attachment; filename="question-favorites.json"'
    return response

def init_app(app,course,manifest):
    app.extensions['favorite_course']=(course,manifest)
    app.register_blueprint(bp)
    @app.context_processor
    def context():
        config=dict(url=url_for('favorites.set_favorite'),state_url=url_for('favorites.state'),csrf=session.get('csrf',''),saved=sorted(saved_keys())) if getattr(g,'user',None) else None
        return dict(favorite_button=button,favorite_config=config)
