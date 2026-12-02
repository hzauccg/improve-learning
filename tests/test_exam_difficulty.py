import copy
import json
import re
from urllib.parse import parse_qs, urlsplit

from mathsite import exam_difficulty, real_exams
from test_site import app, csrf, register, db
from test_real_exams import start_real, submit_real
from test_real_navigation import form_for, returned


def question_ids(html):
    return re.findall(r'name="question_id" value="([^"]+)"', html)


def test_every_available_question_is_rated_with_versioned_basis(app):
    with db(app) as con:
        rows=con.execute('''SELECT q.id,q.missing,q.revision,q.source_json,d.* FROM exam_questions q
            JOIN exam_difficulty d ON d.question_id=q.id ORDER BY q.id''').fetchall()
        assert len(rows)==957
        for row in rows:
            q=json.loads(row['source_json']);rating=exam_difficulty.estimate(q)
            assert row['source_revision']==row['revision']
            assert row['rubric_version']==exam_difficulty.VERSION
            assert row['score']==rating['score']
            assert json.loads(row['basis_json'])==rating['basis']
            assert (row['score'] is None)==bool(row['missing'])
            if not row['missing']:assert 1<=row['score']<=10
        assert sum(row['score'] is not None for row in rows)==949
        before=[dict(row) for row in con.execute('SELECT * FROM exam_difficulty ORDER BY question_id')]
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as con:
        assert [dict(row) for row in con.execute('SELECT * FROM exam_difficulty ORDER BY question_id')]==before


def test_rubric_is_content_based_and_does_not_treat_exponents_as_parts(app):
    with db(app) as con:
        questions={row['id']:json.loads(row['source_json']) for row in con.execute('SELECT * FROM exam_questions')}
    easy=exam_difficulty.estimate(questions['p01-q16'])
    hard=exam_difficulty.estimate(questions['p01-q27'])
    assert easy['score']<=2 and hard['score']>=7
    assert exam_difficulty.estimate(questions['p33-q22'])['score']>=7
    assert exam_difficulty.estimate(questions['p33-q16'])['features']['subquestions']==2
    changed=copy.deepcopy(questions['p01-q27'])
    changed.update(number=1,score=1,answerText='',answerHtml='',answerStatus='unavailable')
    assert exam_difficulty.estimate(changed)==hard
    changed['stemText']+='背景资料介绍。'*100
    assert exam_difficulty.estimate(changed)==hard
    changed['missing']=True
    assert exam_difficulty.estimate(changed)['score'] is None


def test_catalog_orders_globally_before_pagination_and_keeps_filters(app):
    c=app.test_client();register(c)
    for order,direction in [('difficulty_asc','ASC'),('difficulty_desc','DESC')]:
        with db(app) as con:
            expected=[r[0] for r in con.execute(f'''SELECT q.id FROM exam_questions q JOIN exam_difficulty d ON d.question_id=q.id
                WHERE q.missing=0 ORDER BY d.score {direction},q.paper_id,q.number''')]
        for page in [1,2]:
            html=c.get(f'/real/?sort={order}&page={page}').text
            assert question_ids(html)==expected[(page-1)*20:page*20]
            assert '预估难度' in html and '难度评分依据' in html and '尚未经逐题教师复核' in html
            assert f'name="sort" value="{order}"' in html
            assert f'sort={order}' in html
        html=c.get(f'/real/?sort={order}&paper=p01&type=解答题').text
        with db(app) as con:
            selected=[r[0] for r in con.execute(f'''SELECT q.id FROM exam_questions q JOIN exam_difficulty d ON d.question_id=q.id
                WHERE q.missing=0 AND q.paper_id='p01' AND q.type='解答题' ORDER BY d.score {direction},q.paper_id,q.number''')]
        assert question_ids(html)==selected
    assert c.get('/real/?sort=score;DROP%20TABLE%20users').status_code==400
    assert c.post('/real/start',data=dict(csrf=csrf(c),sort='not-supported')).status_code==400
    # Missing/obsolete ratings sort last even when a newer question is pending rerating.
    with db(app) as con:con.execute("DELETE FROM exam_difficulty WHERE question_id='p01-q1'")
    for order in ('difficulty_asc','difficulty_desc'):
        html=c.get('/real/?paper=p01&page=2&sort='+order).text
        assert question_ids(html)[-1]=='p01-q1' and '难度待评定' in html


def test_round_uses_selected_order_and_return_links_keep_it(app):
    c=app.test_client();register(c)
    selection=dict(sort='difficulty_desc',paper='p01')
    expected=question_ids(c.get('/real/?sort=difficulty_desc&paper=p01').text)[:6]
    form=form_for(c,selection,False)
    started=c.post(form['action'],data=form['fields']);assert started.status_code==302
    sid=started.location.rsplit('/',1)[-1]
    with db(app) as con:
        plan=json.loads(con.execute('SELECT plan FROM exam_sessions WHERE id=?',(sid,)).fetchone()[0])
    assert [q['id'] for q in plan]==expected
    assert all(q['difficulty']['estimated'] for q in plan)
    assert parse_qs(urlsplit(returned(c.get(started.location).text)).query)=={'sort':['difficulty_desc'],'paper':['p01']}
    submitted=submit_real(c,started.location,plan[0]['id'],response='unsure')
    assert submitted.status_code==302
    assert parse_qs(urlsplit(returned(c.get(submitted.location).text)).query)['sort']==['difficulty_desc']
    next_round=c.post('/real/start',data=dict(csrf=csrf(c),**selection)).location
    with db(app) as con:
        next_plan=json.loads(con.execute('SELECT plan FROM exam_sessions WHERE id=?',(next_round.rsplit('/',1)[-1],)).fetchone()[0])
    assert plan[0]['id'] not in [q['id'] for q in next_plan], 'unattempted questions still take priority'
    public=real_exams.public_question(plan[0])
    assert 'answerHtml' not in public and 'correct' not in public
    assert 'features' not in public['difficulty']


def test_rerating_does_not_rewrite_saved_rounds_or_attempts(app,monkeypatch):
    c=app.test_client();register(c);url=start_real(c,'p01-q1')
    submit_real(c,url,'p01-q1',response='A')
    with db(app) as con:
        plan=con.execute('SELECT plan FROM exam_sessions').fetchone()[0]
        attempt=con.execute('SELECT question_snapshot FROM exam_attempts').fetchone()[0]
        # A changed question revision invalidates only that question's rating.
        con.execute("UPDATE exam_questions SET revision='changed' WHERE id='p01-q1'")
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as con:
        assert con.execute("SELECT source_revision FROM exam_difficulty WHERE question_id='p01-q1'").fetchone()[0]=='changed'
        con.execute("UPDATE exam_difficulty SET updated_at='2000-01-01 00:00:00'")
    monkeypatch.setattr(exam_difficulty,'VERSION','test-rubric-v2')
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as con:
        assert {r[0] for r in con.execute('SELECT rubric_version FROM exam_difficulty')}=={'test-rubric-v2'}
        assert con.execute('SELECT plan FROM exam_sessions').fetchone()[0]==plan
        assert con.execute('SELECT question_snapshot FROM exam_attempts').fetchone()[0]==attempt
        assert con.execute("SELECT COUNT(*) FROM exam_difficulty WHERE updated_at='2000-01-01 00:00:00'").fetchone()[0]==0
