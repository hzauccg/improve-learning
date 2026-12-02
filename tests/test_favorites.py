import json
from test_site import app, csrf, register, db
from mathsite import create_app
from mathsite.cpp_content import ALL_TASKS, CHAPTERS
from mathsite.cpp_lessons import COURSE
from mathsite.favorites import resolve


def save(client,kind,target,saved=True,**extra):
    return client.post('/favorites/set',json=dict(kind=kind,target=target,saved=saved,**extra),headers={'X-CSRF-Token':csrf(client)})


def sources(app):
    course,manifest=app.extensions['favorite_course'];s=next(iter(COURSE['sections'].values()));u=course['units'][0]
    with db(app) as con: real=con.execute('SELECT id FROM exam_questions WHERE missing=0 ORDER BY id LIMIT 1').fetchone()[0]
    return [('real',real),('math','P01'),('math','H01'),('cpp','intro-01'),
            ('cpp',next(k for k in ALL_TASKS if k not in CHAPTERS)),
            ('cpp-gate',s['id']+':'+s['fingerprint']+':0'),
            ('cpp-example',s['id']+':'+s['fingerprint']+':'+s['examples'][0]['id']),
            ('math-gate',u['id']+':'+manifest['fingerprint']+':'+u['checkpoints'][0]['id']),
            ('math-lesson',u['id']),('cpp-step','intro-01:0'),('method','practice-a'),('method','box')]


def test_all_sources_idempotency_and_persistent_account_isolation(app):
    a,b=app.test_client(),app.test_client();register(a,'collector_a');register(b,'collector_b')
    for kind,target in sources(app):
        r=save(a,kind,target);assert r.status_code==200,(kind,target,r.text)
        assert save(a,kind,target).status_code==200
    with db(app) as con:
        rows=con.execute('SELECT * FROM question_favorites').fetchall();assert len(rows)==len(sources(app))
        assert con.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==0
        assert con.execute('SELECT COUNT(*) FROM cpp_runs').fetchone()[0]==0
        assert con.execute('SELECT COUNT(*) FROM lesson_checkpoint_answers').fetchone()[0]==0
    assert not b.get('/favorites/export').json['questions']
    assert '已收藏' in a.get('/cpp/practice/intro-01').text
    assert 'data-favorite-kind="cpp" data-favorite-target="intro-01" aria-pressed="false"' in b.get('/cpp/practice/intro-01').text
    assert save(b,'math','P01',False).status_code==200
    assert len(a.get('/favorites/export').json['questions'])==len(rows)
    assert b.post('/favorites/'+str(rows[0]['id'])+'/practice',data={'csrf':csrf(b)}).status_code==404
    fresh=create_app({'TESTING':True,'SECRET_KEY':app.config['SECRET_KEY'],'DATABASE':app.config['DATABASE']})
    c=fresh.test_client()
    assert c.post('/login',data={'csrf':csrf(c),'username':'collector_a','password':'test-password-123'}).status_code==302
    assert len(c.get('/favorites/export').json['questions'])==len(rows)
    assert save(a,'math','P01',False).status_code==200
    assert save(a,'math','P01',False).status_code==200
    assert len(c.get('/favorites/export').json['questions'])==len(rows)-1


def test_validation_csrf_unavailable_and_snapshot_safety(app):
    c=app.test_client()
    assert c.get('/favorites/').status_code==302
    assert save(c,'math','P01').status_code==401
    register(c)
    assert c.post('/favorites/set',json={'kind':'math','target':'P01','saved':True}).status_code==400
    for kind,target,saved in [('math','P01','yes'),('bogus','P01',True),('math',[],True),('math','x'*241,True)]:
        assert save(c,kind,target,saved).status_code==400
    for kind,target in [('math','missing'),('cpp-gate','intro-01-s01:old:0'),('method','../../etc/passwd')]:
        assert save(c,kind,target).status_code==404
    assert save(c,'math','P01',url='https://untrusted.test',title='<script>evil</script>',answer='secret').status_code==200
    exported=c.get('/favorites/export').json['questions'][0]
    assert 'url' not in exported and 'answer' not in exported and 'evil' not in exported['title']
    assert '<script>evil' not in c.get('/favorites/').text
    kind,target=next(x for x in sources(app) if x[0]=='cpp-gate');save(c,kind,target)
    sid=target.split(':')[0];section=COURSE['sections'][sid];old=section['fingerprint']
    try:
        section['fingerprint']='changed'
        assert '题目已更新或暂不可用' in c.get('/favorites/').text
        assert save(c,kind,target,False).status_code==200
    finally:section['fingerprint']=old


def test_repractice_specific_math_and_real_without_overwriting_old_attempts(app):
    c=app.test_client();register(c)
    for kind,target in [x for x in sources(app) if x[0] in ('math','real')]:
        save(c,kind,target)
        with db(app) as con: fid=con.execute('SELECT id FROM question_favorites WHERE kind=? AND target=?',(kind,target)).fetchone()[0]
        r=c.post(f'/favorites/{fid}/practice',data={'csrf':csrf(c)});assert r.status_code==302
        page=c.get(r.location);assert page.status_code==200
        assert f'name="question_id" value="{target}"' in page.text
        r2=c.post(f'/favorites/{fid}/practice',data={'csrf':csrf(c)});assert r2.location!=r.location
        with db(app) as con:
            table='practice_sessions' if kind=='math' else 'exam_sessions'
            plan=json.loads(con.execute('SELECT plan FROM '+table+' WHERE id=?',(r.location.rsplit('/',1)[-1],)).fetchone()[0])
            assert len(plan)==1
            assert (plan[0] if kind=='math' else plan[0]['id'])==target


def test_catalog_filters_pagination_and_all_cpp_task_resolvers(app):
    c=app.test_client();register(c)
    from mathsite.content import QUESTIONS
    for q in QUESTIONS:assert save(c,'math',q['id']).status_code==200
    save(c,'cpp','intro-01');save(c,'method','practice-c')
    assert '下一页' in c.get('/favorites/').text
    assert '分装与余数' in c.get('/favorites/?subject=cpp').text
    assert '勾股定理' not in c.get('/favorites/?subject=cpp').text.split('favorite-item')[1]
    assert '分装与余数' not in c.get('/favorites/?subject=math').text
    assert '用分段计数重述题目' in c.get('/favorites/?q=分段计数').text
    assert c.get('/favorites/?page=bad').status_code==200
    assert c.get('/favorites/?chapter=%27%20OR%201%3D1').status_code==200
    with app.test_request_context('/'):
        for target in ALL_TASKS:
            item=resolve('cpp',target);assert item and item['url'].endswith('/'+target),target


def test_buttons_on_every_question_surface_and_offline_guide_stays_offline(app):
    c=app.test_client();register(c)
    for path in ['/real/','/cpp/exercises/intro-01','/cpp/practice/intro-01','/cpp/lessons/intro-01-s01','/learn/s01','/methods/how-to-solve-it']:
        page=c.get(path);assert page.status_code==200
        assert 'favorites-config' in page.text and '/favorites/' in page.text
    html=c.get('/cpp/lessons/intro-01-s01').text
    assert 'cpp-gate-favorite' in html and 'data-favorite-kind="cpp-example"' in html
    assert 'guided-favorite' in c.get('/learn/s01').text
    online=c.get('/methods/how-to-solve-it').text
    assert online.count('data-favorite-slot="method"')==8
    offline=c.get('/methods/how-to-solve-it?download=1').text
    assert 'favorites-config' not in offline and 'src="/static/favorites.js"' not in offline


def test_method_previews_contain_questions_without_solutions(app):
    c=app.test_client();register(c)
    for target in ('box','jugs','square','triangle','cubes','practice-a','practice-b','practice-c'):
        assert save(c,'method',target).status_code==200
    questions={q['target']:q['prompt'] for q in c.get('/favorites/export').json['questions']}
    assert '中心到任一顶点' in questions['practice-a'] and '6.5' not in questions['practice-a']
    assert '44 枚硬币' in questions['practice-b'] and '45' not in questions['practice-b']
    assert '2989' in questions['practice-c'] and '1024' not in questions['practice-c']
    assert '空间对角线长' in questions['box']
    assert '练习 C' in c.get('/favorites/?q=2989').text
    assert c.get('/export').json['favorites']==c.get('/favorites/export').json['questions']


def test_legacy_favorite_links_show_questions_and_keep_sequential_unlocking(app):
    c=app.test_client();register(c)
    with app.test_request_context('/'):
        url=resolve('cpp-step','intro-01:1')['url']
    page=c.get(url)
    assert 'id="step-0"' in page.text and 'id="step-1"' not in page.text
    assert 'data-favorite-target="intro-01:0"' in page.text
    assert CHAPTERS['intro-01']['steps'][0]['explanation'] not in page.text
    assert c.post(url,data={'csrf':csrf(c),'step':'1','choice':'0'}).status_code==409
    response=c.post(url,data={'csrf':csrf(c),'step':'0','choice':'0'})
    assert 'legacy=1' in response.location
    feedback=c.get(response.location)
    assert CHAPTERS['intro-01']['steps'][0]['explanation'] in feedback.text
    assert 'legacy=1#step-1' in feedback.text
    next_page=c.get('/cpp/learn/intro-01?legacy=1#step-1')
    assert 'id="step-1"' in next_page.text
    assert 'data-favorite-target="intro-01:1"' in next_page.text
