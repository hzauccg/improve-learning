import json
import re
from collections import Counter
from urllib.parse import urlsplit

from mathsite import create_app, ink
from mathsite.history_content import BY_ID, CHAPTERS, QUESTIONS, SOURCES
from test_site import app, csrf, db, register


def start_history(c, **filters):
    response = c.post('/history/start', data=dict(csrf=csrf(c), **filters))
    assert response.status_code == 302
    return response.location


def submit_history(c, url, qid, **changes):
    data = dict(csrf=csrf(c), question_id=qid, response=BY_ID[qid]['correct'] or 'written',
                reasoning='先确认时间和主体，再把结论与材料证据对应。')
    data.update(changes)
    return c.post(url, data=data)


def test_history_content_and_sources_are_explicit():
    assert len(BY_ID) == len(QUESTIONS) == 30
    assert Counter(q['chapter'] for q in QUESTIONS) == {key: 5 for key in CHAPTERS}
    assert Counter(q['type'] for q in QUESTIONS) == {'choice': 24, 'written': 6}
    for q in QUESTIONS:
        assert q['origin'] == '本站自编' and q['explanation'] and q['version']
        if q['type'] == 'choice':
            assert {o['id'] for o in q['options']} == set('ABCD')
            assert len({o['text'] for o in q['options']}) == 4
            assert q['correct'] in 'ABCD'
        else:
            assert q['correct'] is None and not q['options']
    assert len(SOURCES) == 5 and all(urlsplit(s['url']).scheme == 'https' for s in SOURCES)


def test_history_catalog_search_pagination_navigation_and_source_search(app):
    c = app.test_client()
    for path in ['/history/', '/history/sources', '/history/session/unknown']:
        assert c.get(path).location.endswith('/login')
    register(c)
    assert '初中历史' in c.get('/').text
    html = c.get('/history/').text
    assert '30 道入门练习' in html and '本站自编' in html
    assert '数学报告' not in html
    ids = lambda page: re.findall(r'name="question_id" value="([^"]+)"', page)
    assert len(ids(html)) == 12
    assert not set(ids(html)) & set(ids(c.get('/history/?page=2').text))
    assert len(ids(c.get('/history/?page=999').text)) == 6
    assert len(ids(c.get('/history/?chapter=world-modern&type=choice').text)) == 4
    assert ids(c.get('/history/?q=科举').text) == ['china-ancient-04']
    assert '没有匹配' in c.get('/history/?q=nonexistent').text
    assert ids(c.get('/history/?chapter=bad&type=bad&page=bad').text) == ids(html)
    for q in QUESTIONS:
        assert q['explanation'] not in html
    page = c.get('/history/sources?q=湖北').text
    assert SOURCES[0]['url'] in page and SOURCES[1]['url'] not in page
    assert '尚未作为完整真题导入' in page
    assert '&lt;script&gt;' in c.get('/history/sources?q=<script>').text
    assert c.post('/history/start', data={'question_id': 'china-ancient-01'}).status_code == 400
    assert c.post('/history/start', data={'csrf': csrf(c), 'question_id': 'bad'}).status_code == 400


def test_history_choice_snapshot_idempotency_and_private_history(app, monkeypatch):
    c = app.test_client(); register(c)
    qid = 'china-ancient-01'
    url = start_history(c, question_id=qid, chapter='china-ancient', q='农耕')
    html = c.get(url).text
    assert BY_ID[qid]['explanation'] not in html
    assert c.get(url+'/feedback/'+qid).status_code == 404
    assert submit_history(c, url, 'china-ancient-02').status_code == 409
    assert submit_history(c, url, qid, response='invalid').status_code == 400
    old = BY_ID[qid].copy()
    monkeypatch.setitem(BY_ID[qid], 'correct', 'D')
    monkeypatch.setitem(BY_ID[qid], 'explanation', 'New content must not replace saved session content.')
    response = submit_history(c, url, qid, response=old['correct'], reasoning='<script>evidence</script>')
    assert response.status_code == 302
    assert submit_history(c, url, qid, response='B').location == response.location
    html = c.get(response.location).text
    assert '本次结果正确' in html and old['explanation'] in html and '&lt;script&gt;evidence&lt;/script&gt;' in html
    assert 'New content must not' not in html
    assert 'chapter=china-ancient' in html
    assert c.get(url).location.endswith('/result')
    assert '选择题答对 1 / 1' in c.get(url+'/result').text
    assert response.location in c.get('/profile/history?kind=history').text
    assert '1 条练习记录' in c.get('/profile').text
    exported = c.get('/export').json['history_attempts']
    assert len(exported) == 1 and exported[0]['question_snapshot']['correct'] == old['correct']
    other = app.test_client(); register(other, 'another_historian')
    for path in [url, url+'/result', response.location, f"/ink/submissions/{exported[0]['ink_submission_id']}/revise"]:
        assert other.get(path).status_code == 404
    assert not other.get('/export').json['history_attempts']
    assert response.location not in other.get('/profile/history?kind=history').text
    with db(app) as con:
        assert con.execute('SELECT completed_at FROM history_sessions').fetchone()[0]
    # Additive migration and restarts preserve the submitted snapshot.
    fresh = create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': app.config['DATABASE']})
    with db(fresh) as con:
        assert con.execute('SELECT COUNT(*) FROM history_attempts').fetchone()[0] == 1
        assert con.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0] == 12


def test_history_written_ink_conflict_lock_and_revision(app):
    c = app.test_client(); register(c)
    qid = 'world-ancient-05'
    url = start_history(c, question_id=qid)
    c.get(url)
    assert submit_history(c, url, qid, reasoning='').status_code == 400
    with db(app) as con:
        ws = con.execute('SELECT * FROM ink_workspaces WHERE context LIKE ?', ('history:%',)).fetchone()
    drawing = ink.empty_doc()
    drawing['height'] = 2160
    drawing['strokes'] = [dict(id='history-stroke-1', tool='pen', color='#18344d', width=3.5, points=[[50, 1600, .5], [100, 1640, .5]])]
    saved = c.post(f"/ink/workspaces/{ws['id']}", json=dict(version=ws['version'], document=drawing, fields={'reasoning': '草稿'}),
                   headers={'X-CSRF-Token': csrf(c)})
    assert saved.status_code == 200
    assert submit_history(c, url, qid, ink_version=str(ws['version'])).status_code == 409
    response = submit_history(c, url, qid, ink_version=str(saved.json['version']), reasoning='')
    assert response.status_code == 302
    assert '待评阅' in c.get(response.location).text
    assert '结果有误' not in c.get('/profile/history?kind=history').text
    assert '材料题待评阅 1' in c.get(url+'/result').text
    assert c.post(f"/ink/workspaces/{ws['id']}", json=dict(version=saved.json['version'], document=drawing),
                  headers={'X-CSRF-Token': csrf(c)}).status_code == 410
    with db(app) as con:
        answer = con.execute('SELECT * FROM history_attempts').fetchone()
        assert answer['correct'] is None and answer['grading_status'] == 'pending'
        original = con.execute('SELECT * FROM ink_submissions WHERE id=?', (answer['ink_submission_id'],)).fetchone()
        assert json.loads(original['document'])['height'] == 2160
    revise = f"/ink/submissions/{original['id']}/revise"
    assert c.get(revise).status_code == 200
    fixed = c.post(revise, data={'csrf': csrf(c), 'note': '注意公民身份的限制。'})
    assert fixed.location == response.location
    assert '原稿与订正版本（2）' in c.get(response.location).text
    with db(app) as con:
        assert dict(con.execute('SELECT * FROM ink_submissions WHERE id=?', (original['id'],)).fetchone()) == dict(original)
        assert con.execute('SELECT COUNT(*) FROM history_attempts').fetchone()[0] == 1


def test_history_favorite_and_round_selection(app):
    c = app.test_client(); register(c)
    qid = 'china-modern-03'
    assert c.post('/favorites/set', json=dict(kind='history', target=qid, saved=True),
                  headers={'X-CSRF-Token': csrf(c)}).status_code == 200
    assert BY_ID[qid]['title'] in c.get('/favorites/?subject=history').text
    assert BY_ID[qid]['explanation'] not in c.get('/favorites/?subject=history').text
    with db(app) as con:
        fid = con.execute('SELECT id FROM question_favorites').fetchone()[0]
    url = c.post(f'/favorites/{fid}/practice', data={'csrf': csrf(c)}).location
    assert url.startswith('/history/session/') and c.get(url).status_code == 200
    assert submit_history(c, url, qid).status_code == 302
    round_url = start_history(c, chapter='china-modern', type='choice')
    with db(app) as con:
        plan = json.loads(con.execute('SELECT plan FROM history_sessions WHERE id=?', (round_url.rsplit('/', 1)[-1],)).fetchone()[0])
    assert len(plan) == 4 and plan[-1]['id'] == qid
    for q in plan:
        assert submit_history(c, round_url, q['id']).status_code == 302
    assert '选择题答对 4 / 4' in c.get(round_url+'/result').text
