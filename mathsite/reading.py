"""Book shelf and standalone, offline-capable reading guides."""
from pathlib import Path

from flask import Blueprint, g, redirect, render_template, request, send_file, url_for


bp = Blueprint('reading', __name__, url_prefix='/reading')
GUIDE = Path(__file__).resolve().parents[1] / 'docs/reading/structures.html'
POLYA_GUIDE = Path(__file__).resolve().parents[1] / 'docs/how-to-solve-it.html'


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


@bp.get('/how-to-solve-it')
def how_to_solve_it():
    if request.args.get('download') == '1':
        return send_file(POLYA_GUIDE, as_attachment=True, download_name='how-to-solve-it.html')
    # Keep the original notebook storage key and favorite identities across URLs.
    navigation = render_template('method_navigation.html')
    return POLYA_GUIDE.read_text(encoding='utf-8').replace('<!-- site-navigation -->', navigation, 1)
