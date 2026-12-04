"""History catalog, source links and private practice with immutable snapshots."""
import json
import secrets

from flask import Blueprint, abort, g, redirect, render_template, request, session, url_for

from . import ink
from .db import get_db
from .history_content import CHAPTERS, CURRICULUM_URL, QUESTIONS, SOURCES, TYPES

bp = Blueprint('history', __name__, url_prefix='/history')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS history_sessions (
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 plan TEXT NOT NULL, filters TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT
);
CREATE TABLE IF NOT EXISTS history_attempts (
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES history_sessions(id),
 user_id INTEGER NOT NULL REFERENCES users(id), question_id TEXT NOT NULL,
 question_snapshot TEXT NOT NULL, response TEXT NOT NULL, reasoning TEXT NOT NULL,
 grading_status TEXT NOT NULL, correct INTEGER,
 ink_submission_id INTEGER NOT NULL REFERENCES ink_submissions(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(session_id,question_id)
);
CREATE INDEX IF NOT EXISTS history_attempt_owner ON history_attempts(user_id,id);
CREATE INDEX IF NOT EXISTS history_session_owner ON history_sessions(user_id,created_at);
'''


def dump(value):
    return json.dumps(value, ensure_ascii=False)


def public_question(q):
    return {key: value for key, value in q.items() if key not in ('correct', 'explanation')}


def filters_from(args):
    return dict(chapter=args.get('chapter', '') if args.get('chapter') in CHAPTERS else '',
                type=args.get('type', '') if args.get('type') in TYPES else '',
                q=args.get('q', '').strip()[:120])


def candidates(filters):
    return [q for q in QUESTIONS
            if (not filters['chapter'] or q['chapter'] == filters['chapter'])
            and (not filters['type'] or q['type'] == filters['type'])
            and (not filters['q'] or filters['q'].casefold() in
                 (q['title'] + q['prompt'] + CHAPTERS[q['chapter']]).casefold())]


def owned(sid):
    row = get_db().execute('SELECT * FROM history_sessions WHERE id=? AND user_id=?',
                           (sid, g.user['id'])).fetchone()
    if row is None:
        abort(404)
    return row


def progress(row):
    plan = json.loads(row['plan'])
    answered = {r['question_id'] for r in get_db().execute(
        'SELECT question_id FROM history_attempts WHERE session_id=? AND user_id=?', (row['id'], g.user['id']))}
    return plan, answered, [q for q in plan if q['id'] not in answered]


@bp.before_request
def auth():
    if not g.user:
        return redirect(url_for('login'))


@bp.context_processor
def context():
    return dict(history_chapters=CHAPTERS, history_types=TYPES, curriculum_url=CURRICULUM_URL)


@bp.get('/')
def catalog():
    filters = filters_from(request.args)
    rows = candidates(filters)
    pages = max(1, (len(rows) + 11) // 12)
    page = max(1, min(request.args.get('page', 1, type=int) or 1, pages))
    recent = get_db().execute('SELECT * FROM history_sessions WHERE user_id=? ORDER BY created_at DESC,rowid DESC LIMIT 5',
                              (g.user['id'],)).fetchall()
    return render_template('history_catalog.html', filters=filters, total=len(rows), bank_total=len(QUESTIONS),
                           questions=[public_question(q) for q in rows[(page-1)*12:page*12]],
                           page=page, pages=pages, recent=recent)


@bp.get('/sources')
def sources():
    query = request.args.get('q', '').strip()[:120]
    rows = [s for s in SOURCES if query.casefold() in ' '.join(s.values()).casefold()]
    return render_template('history_sources.html', sources=rows, query=query)


@bp.post('/start')
def start():
    filters = filters_from(request.form)
    rows = candidates(filters)
    qid = request.form.get('question_id')
    if qid:
        rows = [q for q in rows if q['id'] == qid]
    if not rows:
        abort(400, description='当前筛选没有可练习题目，请调整筛选条件。')
    counts = {r['question_id']: r['n'] for r in get_db().execute(
        'SELECT question_id,count(*) n FROM history_attempts WHERE user_id=? GROUP BY question_id', (g.user['id'],))}
    rows = sorted(rows, key=lambda q: counts.get(q['id'], 0))[:6]
    sid = secrets.token_urlsafe(16)
    with get_db() as db:
        db.execute('INSERT INTO history_sessions(id,user_id,plan,filters) VALUES(?,?,?,?)',
                   (sid, g.user['id'], dump(rows), dump(filters)))
    return redirect(url_for('history.solve', sid=sid))


@bp.route('/session/<sid>', methods=['GET', 'POST'])
def solve(sid):
    row = owned(sid)
    plan, answered, todo = progress(row)
    if request.method == 'POST' and request.form.get('question_id') in answered:
        return redirect(url_for('history.feedback', sid=sid, qid=request.form['question_id']))
    if not todo:
        return redirect(url_for('history.result', sid=sid))
    q = todo[0]
    ws = ink.workspace(get_db(), g.user['id'], 'history:'+sid+':'+q['id'], q, ink.board('blank'))
    if request.method == 'POST':
        if request.form.get('question_id') != q['id']:
            abort(409, description='题目顺序已变化，请刷新。')
        response = request.form.get('response', '')
        reasoning = request.form.get('reasoning', '').strip()
        allowed = {'A', 'B', 'C', 'D', 'unsure'} if q['type'] == 'choice' else {'written', 'unsure'}
        if response not in allowed or len(reasoning) > 10000:
            abort(400, description='请选择作答方式并检查文字长度。')
        doc = ink.validate_doc(request.form.get('ink_document', ws['draft_document']))
        if response == 'written' and not reasoning and not doc['strokes']:
            abort(400, description='请留下文字或笔迹，也可以选择暂时不会。')
        with get_db() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT id FROM history_attempts WHERE session_id=? AND question_id=?',
                                  (sid, q['id'])).fetchone()
            if not existing:
                latest = db.execute('SELECT version FROM ink_workspaces WHERE id=?', (ws['id'],)).fetchone()[0]
                if request.form.get('ink_version') is not None and request.form['ink_version'] != str(latest):
                    abort(409, description='另一窗口保存了新草稿，请刷新并核对后提交。')
                iid = ink.save_snapshot(db, g.user['id'], ws, doc, dict(response=response, reasoning=reasoning),
                                        request.form.get('ink_token') or secrets.token_hex(24))
                correct = int(response == q['correct']) if q['type'] == 'choice' else None
                db.execute('''INSERT INTO history_attempts
                    (session_id,user_id,question_id,question_snapshot,response,reasoning,grading_status,correct,ink_submission_id)
                    VALUES(?,?,?,?,?,?,?,?,?)''',
                           (sid, g.user['id'], q['id'], dump(q), response, reasoning,
                            'graded' if correct is not None else 'pending', correct, iid))
                if len(answered)+1 == len(plan):
                    db.execute('UPDATE history_sessions SET completed_at=CURRENT_TIMESTAMP WHERE id=?', (sid,))
        return redirect(url_for('history.feedback', sid=sid, qid=q['id']))
    config = dict(ink.state(ws), user_id=g.user['id'], url=url_for('ink_draft', id=ws['id']),
                  csrf=session['csrf'], context=ws['context'])
    return render_template('history_question.html', q=public_question(q), sid=sid,
                           index=len(answered), count=len(plan), ink_config=config,
                           filters=json.loads(row['filters']))


@bp.get('/session/<sid>/feedback/<qid>')
def feedback(sid, qid):
    row = owned(sid)
    answer = get_db().execute('SELECT * FROM history_attempts WHERE session_id=? AND question_id=? AND user_id=?',
                              (sid, qid, g.user['id'])).fetchone()
    if answer is None:
        abort(404)
    q = json.loads(answer['question_snapshot'])
    selected = next((o['text'] for o in q['options'] if o['id'] == answer['response']),
                    '暂时不会' if answer['response'] == 'unsure' else '文字 / 手写作答')
    revisions = get_db().execute('''WITH RECURSIVE versions(id,created_at) AS (
        SELECT id,created_at FROM ink_submissions WHERE id=? AND user_id=?
        UNION ALL SELECT s.id,s.created_at FROM ink_submissions s JOIN versions v ON s.parent_id=v.id WHERE s.user_id=?
        ) SELECT * FROM versions ORDER BY id''', (answer['ink_submission_id'], g.user['id'], g.user['id'])).fetchall()
    return render_template('history_feedback.html', q=q, answer=answer, selected=selected,
                           sid=sid, filters=json.loads(row['filters']), revisions=revisions)


@bp.get('/session/<sid>/result')
def result(sid):
    row = owned(sid)
    plan, answered, todo = progress(row)
    rows = get_db().execute('SELECT * FROM history_attempts WHERE session_id=? AND user_id=? ORDER BY id',
                            (sid, g.user['id'])).fetchall()
    items = [dict(r, question_snapshot=json.loads(r['question_snapshot'])) for r in rows]
    return render_template('history_result.html', sid=sid, items=items, count=len(plan), remaining=len(todo),
                           correct=sum(r['correct'] == 1 for r in rows),
                           graded=sum(r['grading_status'] == 'graded' for r in rows),
                           filters=json.loads(row['filters']))


def export_data(user_id):
    return [dict(r, question_snapshot=json.loads(r['question_snapshot'])) for r in get_db().execute(
        'SELECT * FROM history_attempts WHERE user_id=? ORDER BY id', (user_id,))]
