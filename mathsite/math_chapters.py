"""Textbook-based mathematics lessons and practice using the shared answer system."""
import json
import secrets
from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from .db import get_db
from . import ink
from .math_chapter_content import CHAPTERS, UNITS, QUESTIONS, VERSION

bp = Blueprint('math_chapters', __name__, url_prefix='/math')
SCHEMA = '''CREATE TABLE IF NOT EXISTS math_unit_completions(
    user_id INTEGER NOT NULL REFERENCES users(id),
    unit_id TEXT NOT NULL,
    version TEXT NOT NULL,
    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(user_id,unit_id,version)
);'''


@bp.before_request
def require_user():
    if not g.user:
        return redirect(url_for('login'))


def chapter_units(chapter_id):
    return [u for u in UNITS.values() if u['chapter'] == chapter_id]


def completed_units():
    return {r['unit_id'] for r in get_db().execute(
        'SELECT unit_id FROM math_unit_completions WHERE user_id=? AND version=?',
        (g.user['id'], VERSION))}


@bp.get('/chapters/<chapter_id>')
def chapter(chapter_id):
    if chapter_id not in CHAPTERS:
        abort(404)
    return render_template('math_chapter.html', chapter=CHAPTERS[chapter_id],
                           units=chapter_units(chapter_id), completed=completed_units())


@bp.route('/learn/<unit_id>', methods=['GET', 'POST'])
def learn(unit_id):
    unit = UNITS.get(unit_id)
    if unit is None:
        abort(404)
    if request.method == 'POST':
        if request.form.get('action') != 'read':
            abort(400)
        with get_db() as db:
            db.execute('INSERT OR IGNORE INTO math_unit_completions(user_id,unit_id,version) VALUES(?,?,?)',
                       (g.user['id'], unit_id, VERSION))
        return redirect(url_for('.learn', unit_id=unit_id))
    units = chapter_units(unit['chapter'])
    index = units.index(unit)
    return render_template('math_lesson.html', unit=unit, chapter=CHAPTERS[unit['chapter']],
                           completed=unit_id in completed_units(), index=index,
                           previous=units[index-1] if index else None,
                           next_unit=units[index+1] if index+1 < len(units) else None)


def start_session(questions, chapter_id, mode):
    """Freeze question and board snapshots before the first question is opened."""
    sid = secrets.token_urlsafe(16)
    with get_db() as db:
        db.execute('INSERT INTO practice_sessions(id,user_id,chapter,plan,mode) VALUES(?,?,?,?,?)',
                   (sid, g.user['id'], chapter_id, json.dumps([q['id'] for q in questions]), mode))
    for q in questions:
        background = q.get('board', 'blank')
        ink.workspace(get_db(), g.user['id'], 'practice:'+sid+':'+q['id'], q,
                      background if isinstance(background, dict) else ink.board(background))
    return redirect(url_for('question', id=sid))


@bp.route('/chapters/<chapter_id>/practice', methods=['GET', 'POST'])
def practice(chapter_id):
    if chapter_id not in CHAPTERS:
        abort(404)
    units = chapter_units(chapter_id)
    selected_unit = request.values.get('unit', '')
    kind = request.values.get('kind', 'choice')
    if selected_unit and selected_unit not in {u['id'] for u in units}:
        abort(400)
    if kind not in ('choice', 'handwriting'):
        abort(400)
    if request.method == 'POST':
        candidates = [q for q in QUESTIONS if q['chapter'] == chapter_id
                      and (not selected_unit or q['unit_id'] == selected_unit)
                      and (q.get('type') == 'handwriting') == (kind == 'handwriting')]
        counts = {r['question_id']: r['n'] for r in get_db().execute(
            'SELECT question_id,COUNT(*) n FROM answers WHERE user_id=? GROUP BY question_id', (g.user['id'],))}
        # Rotate unseen variants; a chapter round samples all six knowledge points.
        candidates.sort(key=lambda q: (counts.get(q['id'], 0), q['level'], q['id']))
        chosen = []
        for unit in units:
            match = next((q for q in candidates if q['unit_id'] == unit['id']), None)
            if match:
                chosen.append(match)
        chosen.extend(q for q in candidates if q not in chosen)
        return start_session(chosen[:6], chapter_id, 'handwriting' if kind == 'handwriting' else selected_unit or 'mixed')
    return render_template('math_practice.html', chapter=CHAPTERS[chapter_id], units=units,
                           selected_unit=selected_unit, kind=kind)
