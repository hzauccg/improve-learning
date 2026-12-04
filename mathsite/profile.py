"""Personal navigation and account-owned practice history from saved attempts."""
import json

from flask import Blueprint, g, redirect, render_template, request, url_for

from .db import get_db

bp = Blueprint('profile', __name__, url_prefix='/profile')
KINDS = {'math': '数学练习', 'real': '真题实盘', 'cpp': 'C++ 编程', 'history': '初中历史'}
TABLES = {'math': 'answers', 'real': 'exam_attempts', 'cpp': 'cpp_runs', 'history': 'history_attempts'}
PAGE_SIZE = 20


@bp.before_request
def require_login():
    if not g.user:
        return redirect(url_for('login'))


def history_query(kind=''):
    # Table names come only from this allowlist; every branch scopes its owner.
    selected = [kind] if kind in KINDS else list(KINDS)
    query = ' UNION ALL '.join(
        f"SELECT '{key}' kind, id record_id, created_at, rowid sequence "
        f"FROM {TABLES[key]} WHERE user_id=?" for key in selected
    )
    return query, [g.user['id']] * len(selected)


@bp.get('')
@bp.get('/')
def overview():
    db = get_db()
    favorites = db.execute('SELECT COUNT(*) FROM question_favorites WHERE user_id=?', (g.user['id'],)).fetchone()[0]
    query, params = history_query()
    attempts = db.execute('SELECT COUNT(*) FROM (' + query + ')', params).fetchone()[0]
    return render_template('profile.html', favorite_count=favorites, history_count=attempts)


def history_item(entry):
    kind = entry['kind']
    row = get_db().execute(
        f'SELECT * FROM {TABLES[kind]} WHERE id=? AND user_id=?',
        (entry['record_id'], g.user['id']),
    ).fetchone()
    snapshot = json.loads(row['snapshot'] if kind == 'cpp' else row['question_snapshot'])
    item = dict(kind=kind, title=snapshot.get('title') or row['task_id' if kind == 'cpp' else 'question_id'],
                created_at=row['created_at'], tone='neutral', detail='')
    if kind == 'cpp':
        from .cpp import LABELS
        item.update(url=url_for('cpp.attempt', id=row['id']),
                    action='试运行' if row['action'] == 'run' else '提交评测',
                    status=LABELS.get(row['status'], '状态待确认'))
    else:
        item.update(action='提交作答', url=url_for(
            {'math': 'feedback', 'real': 'real.feedback', 'history': 'history.feedback'}[kind],
            **({'id': row['session_id']} if kind == 'math' else {'sid': row['session_id']}),
            qid=row['question_id'],
        ))
        if row['grading_status'] != 'graded':
            item['status'] = '待评阅'
        else:
            item['status'] = '结果正确' if row['correct'] else '结果有误'
            if row['response'] == 'unsure':
                item['status'] = '暂时不会'
            item['tone'] = 'good' if row['correct'] else 'warning'
            earned, possible = ((row['points'], row['max_points']) if kind == 'math' else
                                (row['earned'], row['max_score']) if kind == 'real' else (None, None))
            if earned is not None and possible is not None:
                item['detail'] = f'{earned:g} / {possible:g} 分'
    return item


@bp.get('/history')
def history():
    kind = request.args.get('kind', '')
    if kind not in KINDS:
        kind = ''
    query, params = history_query(kind)
    db = get_db()
    total = db.execute('SELECT COUNT(*) FROM (' + query + ')', params).fetchone()[0]
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(1, min(request.args.get('page', 1, type=int) or 1, pages))
    entries = db.execute(
        'SELECT * FROM (' + query + ') ORDER BY created_at DESC, kind, sequence DESC LIMIT ? OFFSET ?',
        params + [PAGE_SIZE, (page - 1) * PAGE_SIZE],
    ).fetchall()
    return render_template('practice_history.html', items=[history_item(row) for row in entries],
                           kinds=KINDS, kind=kind, total=total, page=page, pages=pages)
