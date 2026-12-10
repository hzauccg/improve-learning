"""Book shelf and standalone, offline-capable reading guides."""
from pathlib import Path

from flask import Blueprint, g, redirect, render_template, request, send_file, url_for


bp = Blueprint('reading', __name__, url_prefix='/reading')
GUIDE = Path(__file__).resolve().parents[1] / 'docs/reading/structures.html'


@bp.before_request
def require_login():
    if not g.user:
        return redirect(url_for('login'))


@bp.get('/')
def catalog():
    return render_template('reading_catalog.html')


@bp.get('/structures')
def structures():
    if request.args.get('download') == '1':
        return send_file(GUIDE, as_attachment=True, download_name='structures.html')
    navigation = render_template('reading_navigation.html')
    return GUIDE.read_text(encoding='utf-8').replace('<!-- site-navigation -->', navigation, 1)
