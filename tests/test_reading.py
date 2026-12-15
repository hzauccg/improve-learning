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


def test_crypto_reader_and_sources_require_login(app):
    client = app.test_client()
    for path in ('/reading/rsa-to-ecc', '/reading/rsa-to-ecc?download=1',
                 '/reading/rsa-to-ecc/sources/2', '/reading/rsa-to-ecc/sources/1?download=1',
                 '/reading/rsa-to-ecc/bundle', '/reading/rsa-to-ecc/manifest'):
        response = client.get(path)
        assert response.status_code == 302
        assert response.location.endswith('/login')
    register(client, 'crypto_reader')
    assert '/reading/rsa-to-ecc' in client.get('/reading/').text
    online = client.get('/reading/rsa-to-ecc')
    assert online.status_code == 200
    assert 'crypto_reader' in online.text
    assert '/reading/rsa-to-ecc/bundle' in online.text
    for number in range(1, 11):
        assert f'id="ch{number}"' in online.text
    for number in range(1, 68):
        assert f'id="ref-{number}"' in online.text
    assert online.text.count('<figure>') == 7
    assert 'm<sup>e</sup>' in online.text
    assert '4a³ + 27b² ≢ 0' in online.text
    assert 'Henri Poincaré' in online.text
    assert 'SecP384r1MLKEM1024' in online.text
    assert '暂无评论' not in online.text
    offline = client.get('/reading/rsa-to-ecc?download=1')
    assert offline.data == (Path(__file__).resolve().parents[1] / 'docs/reading/rsa-to-ecc.html').read_bytes()
    assert 'crypto_reader' not in offline.text
    assert '<script src=' not in offline.text
    manifest = client.get('/reading/rsa-to-ecc/manifest')
    assert manifest.status_code == 200
    assert len(manifest.json['references']) == 67
    assert len(manifest.json['assets']) == 58


def test_crypto_archive_serving_and_missing_files(app, tmp_path):
    import json
    from mathsite.reading import CRYPTO_MANIFEST
    manifest = json.loads(CRYPTO_MANIFEST.read_text())
    assets = {a['url']: a for a in manifest['assets']}
    refs = {r['number']: r for r in manifest['references']}
    folder = tmp_path / 'reading' / 'rsa-to-ecc'
    folder.mkdir(parents=True)
    app.config['READING_ASSET_DIR'] = str(folder.parent)
    page = assets[refs[1]['base_url']]
    pdf = assets[refs[2]['base_url']]
    (folder/page['filename']).write_text('<html><script>alert(1)</script></html>')
    (folder/page['readable_filename']).write_text('<html><p>Archived readable body</p></html>')
    (folder/pdf['filename']).write_bytes(b'%PDF-1.7\nfixture')
    (folder/'rsa-to-ecc-offline.zip').write_bytes(b'PK\x03\x04fixture')
    client = app.test_client()
    register(client, 'archive_reader')
    readable = client.get('/reading/rsa-to-ecc/sources/1')
    assert readable.status_code == 200
    assert readable.mimetype == 'text/html'
    assert 'Archived readable body' in readable.text
    assert '<script>' not in readable.text
    assert "default-src 'none'" in readable.headers['Content-Security-Policy']
    assert 'sandbox' in readable.headers['Content-Security-Policy']
    raw = client.get('/reading/rsa-to-ecc/sources/1?download=1')
    assert raw.status_code == 200
    assert raw.mimetype == 'application/octet-stream'
    assert raw.headers['Content-Disposition'].startswith('attachment;')
    assert raw.headers['X-Content-Type-Options'] == 'nosniff'
    assert client.get('/reading/rsa-to-ecc/sources/2').data == b'%PDF-1.7\nfixture'
    assert client.get('/reading/rsa-to-ecc/sources/2').mimetype == 'application/pdf'
    assert client.get('/reading/rsa-to-ecc/bundle').headers['Content-Disposition'].startswith('attachment;')
    for path in ('/reading/rsa-to-ecc/sources/0', '/reading/rsa-to-ecc/sources/68',
                 '/reading/rsa-to-ecc/sources/3', '/reading/rsa-to-ecc/sources/../../session-secret'):
        assert client.get(path).status_code == 404
    (folder/pdf['filename']).unlink()
    (folder/pdf['filename']).symlink_to(tmp_path/'outside.pdf')
    (tmp_path/'outside.pdf').write_bytes(b'%PDF-private')
    assert client.get('/reading/rsa-to-ecc/sources/2').status_code == 404


def test_investment_and_wanli_readers(app):
    client = app.test_client()
    books = [('investment-valuation', '投资估值', 9), ('wanli-1587', '万历十五年', 7)]
    for slug, _, _ in books:
        for suffix in ('', '?download=1'):
            assert client.get('/reading/' + slug + suffix).location.endswith('/login')
    register(client, 'new_book_reader')
    shelf = client.get('/reading/').text
    for slug, title, count in books:
        assert title in shelf
        online = client.get('/reading/' + slug)
        assert online.status_code == 200
        assert 'new_book_reader' in online.text
        assert '<!-- site-navigation -->' not in online.text
        for n in range(1, count + 1):
            assert f'id="unit{n}"' in online.text
        offline = client.get('/reading/' + slug + '?download=1')
        assert offline.data == (Path(__file__).resolve().parents[1] / 'docs/reading' / (slug + '.html')).read_bytes()
        assert offline.headers['Content-Disposition'].startswith('attachment;')
        assert 'new_book_reader' not in offline.text
        assert '<script src=' not in offline.text
    assert 'updatePV' in client.get('/reading/investment-valuation').text
    assert '不是明朝灭亡的年份' in client.get('/reading/wanli-1587').text


def test_neftci_reader_login_navigation_and_offline_content(app):
    client = app.test_client()
    path = '/reading/neftci-ch02-no-arbitrage'
    for suffix in ('', '?download=1'):
        response = client.get(path + suffix)
        assert response.status_code == 302
        assert response.location.endswith('/login')

    register(client, 'neftci_reader')
    shelf = client.get('/reading/').text
    assert '无套利原理' in shelf
    assert f'href="{path}"' in shelf
    assert f'href="{path}#matrix-view"' in shelf
    online = client.get(path)
    assert online.status_code == 200
    assert 'neftci_reader' in online.text
    assert '读书书架' in online.text
    assert f'href="{path}?download=1"' in online.text
    assert '<!-- site-navigation -->' not in online.text

    source = Path(__file__).resolve().parents[1] / 'docs/reading/neftci-ch02-no-arbitrage.html'
    offline = client.get(path + '?download=1')
    assert offline.status_code == 200
    assert offline.data == source.read_bytes()
    assert offline.headers['Content-Disposition'] == 'attachment; filename=neftci-ch02-no-arbitrage.html'
    assert 'neftci_reader' not in offline.text
    assert '课本内容 · 中文提要' in offline.text
    assert '合成概率与无套利定理' in offline.text
    assert 'Synthetic Probabilities' in offline.text
    reading_order = [
        'proof-overview', 'principle', 'symbols', 'proof-goal', 'proof-steps',
        *(f'overview-{step}' for step in range(1, 8)), 'market',
    ]
    for page in (online.text, offline.text):
        positions = [page.index(f'id="{anchor}"') for anchor in reading_order]
        assert positions == sorted(positions)
        overview = page[positions[0]:positions[-1]]
        assert '<details' not in overview
        assert '什么是无套利原理' in overview
        assert 'Synthetic Probabilities' in overview
        assert 'Dφ = s' in overview
        matrix = page[page.index('id="matrix-view"'):page.index('id="finite-states"')]
        for anchor in ('matrix-rank', 'matrix-lab', 'cash-space', 'alternative'):
            assert f'id="{anchor}"' in matrix
        assert matrix.count('<svg ') == 2
        assert 'rank([D | s])' in matrix
        assert 'Stiemke' in matrix
    for anchor in ('proof-overview', 'market', 'state-prices', 'synthetic-probabilities', 'pricing-example', 'theorem', 'proof-forward', 'proof-reverse', 'no-state-prices', 'finite-states', 'check', 'sources'):
        assert f'id="{anchor}"' in offline.text


def test_rl_finance_chapter_reader_and_self_contained_download(app):
    client = app.test_client()
    path = '/reading/rl-finance-ch05'
    for suffix in ('', '?download=1'):
        response = client.get(path + suffix)
        assert response.status_code == 302
        assert response.location.endswith('/login')
    register(client, 'rl_chapter_reader')
    shelf = client.get('/reading/').text
    assert f'href="{path}"' in shelf
    assert f'href="{path}#banach"' in shelf
    online = client.get(path)
    assert online.status_code == 200
    assert 'rl_chapter_reader' in online.text
    assert f'href="{path}?download=1"' in online.text
    assert '<!-- site-navigation -->' not in online.text
    offline = client.get(path + '?download=1')
    source = Path(__file__).resolve().parents[1] / 'docs/reading/rl-finance-ch05.html'
    assert offline.data == source.read_bytes()
    assert offline.headers['Content-Disposition'] == 'attachment; filename=rl-finance-ch05.html'
    assert 'rl_chapter_reader' not in offline.text
    assert '<script src=' not in offline.text
    for anchor in ('banach-theorem', 'max-lemma', 'bellman-contraction-proof',
                   'optimality-upper', 'optimality-attained', 'value-iteration-theorem',
                   'stopping', 'iteration-lab', 'source-corrections', 'check'):
        assert f'id="{anchor}"' in offline.text
    assert offline.text.count('<svg ') == 7
