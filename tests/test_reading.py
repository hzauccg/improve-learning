from pathlib import Path

from test_site import app, register


def test_reading_requires_login_and_has_site_entries(app):
    client = app.test_client()
    for path in ('/reading/', '/reading/structures', '/reading/structures?download=1',
                 '/reading/how-to-solve-it', '/reading/how-to-solve-it?download=1',
                 '/methods', '/methods/how-to-solve-it'):
        response = client.get(path)
        assert response.status_code == 302
        assert response.location.endswith('/login')
    register(client)
    assert '/reading/' in client.get('/').text
    shelf = client.get('/reading/')
    assert shelf.status_code == 200
    assert '/reading/structures' in shelf.text
    assert '/reading/how-to-solve-it' in shelf.text
    assert '怎样解题' in shelf.text
    assert '数学报告' not in shelf.text
    assert 'aria-current="page">读书' in shelf.text


def test_online_guide_and_offline_download_share_complete_content(app):
    client = app.test_client()
    register(client, 'reading_user')
    online = client.get('/reading/structures')
    assert online.status_code == 200
    assert '/reading/' in online.text and 'reading_user' in online.text
    assert '<!-- site-navigation -->' not in online.text
    offline = client.get('/reading/structures?download=1')
    assert offline.status_code == 200
    assert 'attachment; filename=structures.html' == offline.headers['Content-Disposition']
    source = Path(__file__).resolve().parents[1] / 'docs/reading/structures.html'
    assert offline.data == source.read_bytes()
    assert 'reading_user' not in offline.text
    for number in range(1, 17):
        assert f'id="ch{number}"' in online.text
        assert f'id="ch{number}"' in offline.text
    assert '<script src=' not in offline.text
    assert '原书 PDF 315–327 页' in online.text


def test_polya_reader_preserves_old_links_downloads_and_notebook_identity(app):
    client = app.test_client()
    register(client, 'polya_reader')
    old_catalog = client.get('/methods')
    assert old_catalog.status_code == 302
    assert old_catalog.location == '/reading/#how-to-solve-it'
    online = client.get('/reading/how-to-solve-it')
    legacy = client.get('/methods/how-to-solve-it')
    assert online.status_code == legacy.status_code == 200
    assert online.data == legacy.data
    with client.session_transaction() as session:
        user_id = session['user_id']
    assert f'data-notes-key="polya-solving-notes-v1:user:{user_id}"' in online.text
    assert '读书书架' in online.text and '/reading/how-to-solve-it?download=1' in online.text
    assert online.text.count('data-favorite-slot="method"') == 8
    assert 'favorites-config' in online.text
    for anchor in ('box', 'jugs', 'square', 'triangle', 'cubes',
                   'practice-a', 'practice-b', 'practice-c', 'notebook'):
        assert f'id="{anchor}"' in online.text
    source = Path(__file__).resolve().parents[1] / 'docs/how-to-solve-it.html'
    for path in ('/reading/how-to-solve-it?download=1', '/methods/how-to-solve-it?download=1'):
        offline = client.get(path)
        assert offline.status_code == 200
        assert offline.data == source.read_bytes()
        assert offline.headers['Content-Disposition'] == 'attachment; filename=how-to-solve-it.html'
        assert 'favorites-config' not in offline.text
        assert 'polya_reader' not in offline.text
    from mathsite.favorites import resolve
    with app.test_request_context('/'):
        assert resolve('method', 'box')['url'] == '/reading/how-to-solve-it#box'
    home = client.get('/').text
    assert '《怎样解题》' in home
    assert 'href="/methods"' not in home
