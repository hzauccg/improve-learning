"""Local HTTPS bootstrap and distinct secure sessions behind the loopback Caddy proxy."""
import hashlib
import json
from pathlib import Path
import ssl

from flask import Blueprint, abort, current_app, render_template, request, Response
from flask.sessions import SecureCookieSessionInterface

bp = Blueprint('https_setup', __name__)


class LocalHTTPS:
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        if environ.get('REMOTE_ADDR') in ('127.0.0.1', '::1') and environ.get('HTTP_X_FORWARDED_PROTO') == 'https':
            environ['wsgi.url_scheme'] = 'https'
        return self.app(environ, start_response)


class SiteSessions(SecureCookieSessionInterface):
    def get_cookie_name(self, app):
        return super().get_cookie_name(app) + ('_https' if request.is_secure else '')

    def get_cookie_secure(self, app):
        return request.is_secure or super().get_cookie_secure(app)


def init_app(app, data):
    config = Path(data) / 'https/site.json'
    if config.is_file():
        app.config.setdefault('LOCAL_HTTPS', json.loads(config.read_text()))
    app.session_interface = SiteSessions()
    if app.config.get('LOCAL_HTTPS'):
        app.wsgi_app = LocalHTTPS(app.wsgi_app)
    app.register_blueprint(bp)
    app.context_processor(lambda: {'local_https': app.config.get('LOCAL_HTTPS')})


def certificate():
    settings = current_app.config.get('LOCAL_HTTPS')
    if not settings:
        abort(404)
    try:
        pem = Path(settings['certificate']).read_text()
        return ssl.PEM_cert_to_DER_cert(pem)
    except (OSError, ValueError):
        abort(503, description='HTTPS 证书正在准备，请稍后重试。')


@bp.get('/https')
def setup():
    der = certificate()
    return render_template('https_setup.html', fingerprint=hashlib.sha256(der).hexdigest().upper())


@bp.get('/https/root.cer')
def root_certificate():
    return Response(certificate(), mimetype='application/x-x509-ca-cert',
        headers={'Content-Disposition':'attachment; filename="learning-local-root.cer"'})
