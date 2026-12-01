from mathsite import create_app


def test_https_proxy_and_cookies_are_scoped_to_loopback(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'site.sqlite3'),
        'LOCAL_HTTPS':{'url':'https://train.local:8443','certificate':str(tmp_path/'missing.crt')}})
    c=app.test_client()
    local=c.get('/login',headers={'X-Forwarded-Proto':'https'},environ_overrides={'REMOTE_ADDR':'127.0.0.1'})
    cookie=local.headers['Set-Cookie']
    assert cookie.startswith('session_https=') and '; Secure;' in cookie
    remote=c.get('/login',headers={'X-Forwarded-Proto':'https'},environ_overrides={'REMOTE_ADDR':'192.168.1.12'})
    cookie=remote.headers['Set-Cookie']
    assert cookie.startswith('session=') and '; Secure;' not in cookie
    assert '启用 HTTPS' in remote.text
    assert '启用 HTTPS' not in local.text
    assert c.get('/https').status_code==503


def test_https_setup_not_available_until_configured(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'site.sqlite3')})
    c=app.test_client()
    assert c.get('/https').status_code==404
    assert c.get('/https/root.cer').status_code==404
    response=app.test_client().get('/login',headers={'X-Forwarded-Proto':'https'})
    assert response.headers['Set-Cookie'].startswith('session=')
