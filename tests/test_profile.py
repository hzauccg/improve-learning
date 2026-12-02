import json
import re

from test_site import app, csrf, register, db, start, submit
from test_real_exams import start_real, submit_real
from test_cpp import job
from mathsite import cpp_runner


def history_links(html):
    return re.findall(r'href="([^"]+)">查看当次作答', html)


def test_profile_navigation_login_and_empty_state(app):
    c=app.test_client()
    for path in ['/profile','/profile/','/profile/history']:
        assert c.get(path).location.endswith('/login')
    register(c)
    page=c.get('/profile')
    assert page.status_code==200
    assert '0 道收藏题目' in page.text and '0 条练习记录' in page.text
    assert 'href="/favorites/"' in page.text and 'href="/profile/history"' in page.text
    for path in ['/','/subjects/math','/cpp/','/methods/how-to-solve-it','/favorites/']:
        html=c.get(path).text
        assert re.search(r'href="/profile/?"',html),path
        assert '个人中心' in html
    assert '还没有练习记录' in c.get('/profile/history').text
    assert not history_links(c.get('/profile/history').text)
    assert '/profile' not in c.get('/methods/how-to-solve-it?download=1').text
    assert 'class="profile-entry"' not in c.get('/report?download=1').text


def test_history_saved_attempts_filters_details_and_account_isolation(app,monkeypatch):
    c=app.test_client();register(c,'history_owner')
    app.config['CPP_SYNC']=True
    monkeypatch.setattr(cpp_runner,'evaluate',lambda *args: dict(status='ok',stdout='42',compile={}))
    sid=start(c);math_response=submit(c,sid,'P03')
    real_url=start_real(c,'p01-q1');real_response=submit_real(c,real_url,'p01-q1',response='B')
    cpp_response=job(c,action='run');cpp_id=cpp_response.json['id']
    assert c.post('/favorites/set',json={'kind':'math','target':'P03','saved':True},headers={'X-CSRF-Token':csrf(c)}).status_code==200
    with db(app) as con:
        con.execute("UPDATE answers SET created_at='2026-12-01 08:00:00'")
        con.execute("UPDATE exam_attempts SET created_at='2026-12-01 09:00:00'")
        con.execute("UPDATE cpp_runs SET created_at='2026-12-01 10:00:00'")
    html=c.get('/profile/history').text
    expected=[f'/cpp/attempts/{cpp_id}',real_response.location,math_response.location]
    assert history_links(html)==expected
    assert '试运行' in html and '运行完成' in html and '结果正确' in html and '结果有误' in html
    for link in expected:assert c.get(link).status_code==200
    for kind,link in zip(['cpp','real','math'],expected):
        assert history_links(c.get('/profile/history?kind='+kind).text)==[link]
    assert '1 道收藏题目' in c.get('/profile').text and '3 条练习记录' in c.get('/profile').text
    # The reader never submits an answer or creates a new run.
    assert history_links(c.get('/profile/history?kind=bogus&page=bad').text)==expected
    assert history_links(c.get('/profile/history?page=-1').text)==expected
    other=app.test_client();register(other,'history_other')
    assert not history_links(other.get('/profile/history?user_id=1').text)
    assert '0 条练习记录' in other.get('/profile').text
    for link in expected:assert other.get(link).status_code==404


def test_history_pagination_keeps_repeated_attempts_and_snapshot_titles(app):
    c=app.test_client();register(c)
    # Each round is a separate attempt, even when the question and timestamp match.
    links=[]
    for _ in range(22):
        sid=start(c);links.append(submit(c,sid,'P03').location)
    with db(app) as con:
        con.execute("UPDATE answers SET created_at='2026-12-01 08:00:00'")
        latest=con.execute('SELECT id,question_snapshot FROM answers ORDER BY id DESC LIMIT 1').fetchone()
        snapshot=json.loads(latest['question_snapshot']);snapshot['title']='<script>historical title</script>'
        con.execute('UPDATE answers SET question_snapshot=? WHERE id=?',(json.dumps(snapshot),latest['id']))
    first=c.get('/profile/history?kind=math').text
    second=c.get('/profile/history?kind=math&page=2').text
    assert history_links(first)==list(reversed(links))[:20]
    assert history_links(second)==list(reversed(links))[20:]
    assert 'kind=math&amp;page=2' in first and '下一页' in first
    assert '&lt;script&gt;historical title&lt;/script&gt;' in first
    assert '<script>historical title</script>' not in first
    assert history_links(c.get('/profile/history?kind=math&page=999').text)==history_links(second)


def test_pending_handwriting_is_not_shown_as_wrong(app):
    c=app.test_client();register(c)
    sid=start(c,mode='handwriting')
    response=c.post('/practice/'+sid,data={'csrf':csrf(c),'question_id':'H01','response':'written','reasoning':'保留手写题的文字推理。'})
    assert response.status_code==302
    html=c.get('/profile/history?kind=math').text
    assert history_links(html)==[response.location]
    assert '待评阅' in html and '结果有误' not in html and '0 /' not in html
