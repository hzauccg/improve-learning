import json
import re
import sqlite3
import pytest
from mathsite import create_app
from mathsite.content import BY_ID, QUESTIONS, SKILLS
from mathsite.analysis import summarize

@pytest.fixture
def app(tmp_path):
    return create_app({'TESTING':True,'SECRET_KEY':'test-only-secret','DATABASE':str(tmp_path/'records.sqlite3')})

def csrf(c):
    c.get('/login')
    with c.session_transaction() as s: return s['csrf']

def register(c,name='student_one'):
    return c.post('/register',data={'csrf':csrf(c),'username':name,'password':'test-password-123','confirm':'test-password-123'},follow_redirects=True)

def start(c,mode='condition'):
    return c.post('/practice',data={'csrf':csrf(c),'mode':mode}).location.rsplit('/',1)[-1]

def submit(c,sid,qid,**kw):
    data={'csrf':csrf(c),'question_id':qid,'response':BY_ID[qid]['correct'],'help':'independent','confidence':'high','reasoning':'测试记录，不是真实学生作答。'}
    data.update(kw)
    return c.post('/practice/'+sid,data=data)

def db(app):
    con=sqlite3.connect(app.config['DATABASE']);con.row_factory=sqlite3.Row
    return con

def test_empty_account_does_not_invent_diagnosis(app):
    c=app.test_client();assert c.get('/report').status_code==302
    assert register(c).status_code==200
    assert '尚未测到' in c.get('/report').text
    assert '还没有练习证据' in c.get('/report').text
    assert '0%' not in c.get('/report').text.split('最近客观作答得分率')[1].split('</strong>')[0]

def test_auth_csrf_and_password_hash(app):
    c=app.test_client();assert c.post('/register',data={'username':'bad'}).status_code==400
    register(c)
    with db(app) as con:
        value=con.execute('SELECT password_hash FROM users').fetchone()[0]
        assert value!='test-password-123' and value.startswith('scrypt:')
    c.post('/logout',data={'csrf':csrf(c)})
    assert c.get('/export').status_code==302
    assert c.post('/login',data={'csrf':csrf(c),'username':'student_one','password':'wrong'}).status_code==200
    assert c.get('/report').status_code==302
    assert c.post('/login',data={'csrf':csrf(c),'username':'student_one','password':'test-password-123'}).status_code==302

def test_practice_idempotency_order_feedback_and_persistence(app):
    c=app.test_client();register(c);sid=start(c)
    page=c.get('/practice/'+sid).text
    assert BY_ID['P03']['explanation'] not in page
    assert BY_ID['P03']['hint'] not in page
    assert submit(c,sid,'P04').status_code==400
    first=submit(c,sid,'P03');assert first.status_code==302
    assert submit(c,sid,'P03').location==first.location
    assert '本次结果正确' in c.get(first.location).text
    assert submit(c,sid,'P04',response='0').status_code==302
    assert c.get('/practice/'+sid).location.endswith('/result')
    with db(app) as con:
        assert con.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==2
        assert con.execute('SELECT completed_at FROM practice_sessions').fetchone()[0]
    fresh=create_app({'TESTING':True,'SECRET_KEY':'test-only-secret','DATABASE':app.config['DATABASE']})
    assert fresh.test_client().get('/healthz').json['status']=='ok'
    with db(fresh) as con: assert con.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==2
    exported=c.get('/export').json
    assert len(exported['answers'])==2 and exported['answers'][0]['question_snapshot']['correct']==BY_ID['P03']['correct']
    assert '待核对卡点' in c.get('/report').text

def test_hint_is_server_recorded_and_cannot_be_undone_by_form(app):
    c=app.test_client();register(c);sid=start(c)
    c.post('/practice/'+sid,data={'csrf':csrf(c),'question_id':'P03','action':'hint'})
    submit(c,sid,'P03',hint_used='0')
    with db(app) as con: assert con.execute('SELECT hint_used FROM answers').fetchone()[0]==1
    assert '提示后完成' in c.get('/report').text

def test_users_cannot_read_or_change_other_students(app):
    a,b=app.test_client(),app.test_client();register(a,'student_a');sid=start(a);submit(a,sid,'P03')
    register(b,'student_b')
    for path in [f'/practice/{sid}',f'/practice/{sid}/result',f'/practice/{sid}/feedback/P03']:
        assert b.get(path).status_code==404
    assert submit(b,sid,'P04').status_code==404
    assert b.get('/export').json['answers']==[]

def test_lesson_gate_save_and_no_keyword_grading(app):
    c=app.test_client();register(c)
    denied=c.get('/learn/s01?phase=explanation').text
    assert 's01-explanation.mp4' not in denied and 's01-intro.mp4' in denied
    c.post('/learn/s01',data={'csrf':csrf(c),'action':'hint'})
    response=c.post('/learn/s01',data={'csrf':csrf(c),'answer':'<script>alert(1)</script>','action':'submit'})
    assert response.location.endswith('phase=explanation')
    html=c.get(response.location).text
    assert 's01-explanation.mp4' not in html and '&lt;script&gt;' in html  # Notes do not bypass the guided choice gate.
    with db(app) as con:
        row=con.execute('SELECT * FROM lesson_answers').fetchone()
        assert row['hint_used']==1 and row['answer']=='<script>alert(1)</script>'
    assert '自由回答尚未评阅' in html
    assert c.get('/export').json['lesson_answers'][0]['answer']=='<script>alert(1)</script>'

def test_weighted_latest_evidence_and_not_equating_blanks_with_failure():
    def a(id,qid,points,max_points,skill='direct',help='independent',hint=0):
        return dict(id=id,question_id=qid,skill=skill,points=points,max_points=max_points,correct=int(points>0),help=help,hint_used=hint)
    report=summarize([a(1,'A',0,3),a(2,'A',3,3),a(3,'B',0,7)])
    assert report['percent']==30 and report['unique_questions']==2 and report['total_answers']==3
    assert report['skills'][0]['status']=='尚未测到'
    assert next(s for s in report['skills'] if s['id']=='direct')['status']=='待核对卡点'
    report=summarize([a(1,'A',3,3,help='unknown')])
    assert next(s for s in report['skills'] if s['id']=='direct')['status']=='独立性待确认'

def test_media_range_and_path_allowlist(app):
    c=app.test_client();register(c)
    r=c.get('/media/s01-intro.mp4',headers={'Range':'bytes=0-99'})
    assert r.status_code==206 and len(r.data)==100 and 'bytes 0-99/' in r.headers['Content-Range']
    assert c.get('/media/session-secret').status_code==404
    assert c.get('/vendor/katex/../../mathsite/content.py').status_code==404

def test_question_bank_and_report_download(app):
    assert len(QUESTIONS)==29 and len(BY_ID)==29
    for key in SKILLS: assert len([q for q in QUESTIONS if q['skill']==key and q.get('type')!='handwriting'])==2
    for q in QUESTIONS:
        assert q['points']>0
        if q.get('type')!='handwriting': assert q['correct'] in [o['id'] for o in q['options']]
    c=app.test_client();register(c)
    for page in ['/','/chapters/pythagorean','/practice','/report','/learn/s01','/geometry']:
        assert c.get(page).status_code==200
    response=c.get('/report?download=1')
    assert 'attachment' in response.headers['Content-Disposition']
    assert '<style>' in response.text and '/static/site.css' not in response.text
    assert '/vendor/katex/katex.min.js' not in response.text

def test_repeated_correct_answer_is_not_new_independent_evidence():
    rows=[dict(id=i,question_id='P01',skill='prerequisite',points=3,max_points=3,correct=1,help='independent',hint_used=0) for i in [1,2]]
    assert summarize(rows)['skills'][0]['status']=='原题重做正确'
