from pathlib import Path

from test_site import app, register


def test_reading_requires_login_and_has_site_entries(app):
    client = app.test_client()
    for path in ('/reading/', '/reading/structures', '/reading/structures?download=1'):
        response = client.get(path)
        assert response.status_code == 302
        assert response.location.endswith('/login')
    register(client)
    assert '/reading/' in client.get('/').text
    shelf = client.get('/reading/')
    assert shelf.status_code == 200
    assert '/reading/structures' in shelf.text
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
