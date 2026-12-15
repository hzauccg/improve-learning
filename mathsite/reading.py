"""Book shelf and standalone, offline-capable reading guides."""
from pathlib import Path
import json

from flask import Blueprint, abort, current_app, g, redirect, render_template, request, send_file, url_for


bp = Blueprint('reading', __name__, url_prefix='/reading')
GUIDE = Path(__file__).resolve().parents[1] / 'docs/reading/structures.html'
POLYA_GUIDE = Path(__file__).resolve().parents[1] / 'docs/how-to-solve-it.html'
CRYPTO_GUIDE = GUIDE.with_name('rsa-to-ecc.html')
CRYPTO_MANIFEST = GUIDE.with_name('rsa-to-ecc-sources.json')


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


@bp.get('/rsa-to-ecc')
def rsa_to_ecc():
    if request.args.get('download') == '1':
        return send_file(CRYPTO_GUIDE, as_attachment=True, download_name='rsa-to-ecc.html')
    navigation = render_template('reading_navigation.html', download_endpoint='reading.rsa_to_ecc',
                                 bundle_endpoint='reading.crypto_bundle')
    return CRYPTO_GUIDE.read_text(encoding='utf-8').replace('<!-- site-navigation -->', navigation, 1)


def crypto_asset(filename):
    """Only manifest-selected files inside the archive can be served."""
    folder = (Path(current_app.config['READING_ASSET_DIR']) / 'rsa-to-ecc').resolve()
    path = (folder / filename).resolve()
    if path.parent != folder or not path.is_file():
        abort(404)
    return path


@bp.get('/rsa-to-ecc/sources/<int:number>')
def crypto_source(number):
    manifest = json.loads(CRYPTO_MANIFEST.read_text(encoding='utf-8'))
    reference = next((r for r in manifest['references'] if r['number'] == number), None)
    if reference is None:
        abort(404)
    asset = next(a for a in manifest['assets'] if a['url'] == reference['base_url'])
    if asset['status'] not in ('downloaded', 'extracted'):
        abort(404)
    download = request.args.get('download') == '1'
    filename = asset['filename'] if download else asset.get('readable_filename', asset['filename'])
    mimetype = 'application/pdf' if asset['kind'] == 'pdf' else (
        'application/octet-stream' if download else 'text/html')
    response = send_file(crypto_asset(filename), mimetype=mimetype, as_attachment=download,
                         download_name=filename, conditional=True)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    if asset['kind'] == 'html':
        response.headers['Content-Security-Policy'] = (
            "sandbox; default-src 'none'; style-src 'unsafe-inline'; "
            "img-src data:; base-uri 'none'; form-action 'none'")
    return response


@bp.get('/rsa-to-ecc/bundle')
def crypto_bundle():
    return send_file(crypto_asset('rsa-to-ecc-offline.zip'), as_attachment=True,
                     download_name='rsa-to-ecc-offline.zip', conditional=True)


@bp.get('/rsa-to-ecc/manifest')
def crypto_manifest():
    return send_file(CRYPTO_MANIFEST, as_attachment=True, download_name=CRYPTO_MANIFEST.name)


@bp.get('/investment-valuation')
def investment_valuation():
    return book_guide('investment-valuation', 'reading.investment_valuation')


@bp.get('/wanli-1587')
def wanli_1587():
    return book_guide('wanli-1587', 'reading.wanli_1587')


@bp.get('/neftci-ch02-no-arbitrage')
def neftci_no_arbitrage():
    return book_guide('neftci-ch02-no-arbitrage', 'reading.neftci_no_arbitrage')


@bp.get('/rl-finance-ch05')
def rl_finance_ch05():
    return book_guide('rl-finance-ch05', 'reading.rl_finance_ch05')


def book_guide(slug, endpoint):
    guide = GUIDE.with_name(slug + '.html')
    if request.args.get('download') == '1':
        return send_file(guide, as_attachment=True, download_name=slug + '.html')
    navigation = render_template('reading_navigation.html', download_endpoint=endpoint)
    return guide.read_text(encoding='utf-8').replace('<!-- site-navigation -->', navigation, 1)
