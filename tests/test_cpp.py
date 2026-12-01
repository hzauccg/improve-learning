import json
import secrets
import time
from test_site import app,csrf,register,db
from mathsite import cpp_runner
from mathsite.cpp_content import BOOKS,CHAPTERS,TASKS,VERSION

def post(c,path,data):return c.post(path,json=data,headers={'X-CSRF-Token':csrf(c)})
def job(c,**kw):
    data=dict(code='int main(){}',stdin='',action='submit',help='independent',token=secrets.token_hex(16));data.update(kw)
    return post(c,'/cpp/practice/intro-01/jobs',data)

def test_subjects_catalog_lessons_and_source_index(app,monkeypatch):
    # Preserve the legacy chapter prediction flow for historical deployments.
    from mathsite import cpp_lessons
    monkeypatch.setattr(cpp_lessons,'COURSE',dict(sections={},clips={}))
    c=app.test_client();assert c.get('/cpp/').status_code==302
    assert post(c,'/cpp/draft/intro-01',{}).status_code==401
    register(c);assert '数学' in c.get('/').text and 'C++ 编程' in c.get('/').text
    assert c.get('/subjects/math').status_code==200
    assert len(CHAPTERS)==24 and len(TASKS)==24 and sum(len(c['sections']) for c in CHAPTERS.values())==133
    for b in BOOKS:
        for ch in b['chapters']:
            assert ch['page']<b['pages']
            for s in ch['sources']:assert 1<=s['pdf_page']<=b['pages']
    for id in CHAPTERS:
        assert c.get('/cpp/learn/'+id).status_code==200
        assert c.get('/cpp/practice/'+id).status_code==200
    ch=CHAPTERS['intro-01'];html=c.get('/cpp/learn/intro-01').text
    assert ch['steps'][0]['derive'] not in html and ch['steps'][1]['question'] not in html
    assert c.post('/cpp/learn/intro-01',data={'csrf':csrf(c),'step':1,'choice':0}).status_code==409
    r=c.post('/cpp/learn/intro-01',data={'csrf':csrf(c),'step':0,'choice':1},follow_redirects=True)
    assert '这次预测需要修正' in r.text and ch['steps'][0]['derive'] in r.text
    assert ch['steps'][1]['question'] not in r.text
    assert ch['steps'][1]['question'] in c.get('/cpp/learn/intro-01').text
    c.post('/cpp/learn/intro-01',data={'csrf':csrf(c),'step':0,'choice':0})
    with db(app) as con:assert con.execute('SELECT COUNT(*) FROM cpp_checkpoints').fetchone()[0]==1
    assert c.get('/cpp/books/intro').status_code==503
    assert c.get('/cpp/books/nope').status_code==404

def test_drafts_conflicts_isolation_and_validation(app):
    a,b=app.test_client(),app.test_client();register(a,'cpp_a');register(b,'cpp_b')
    assert post(a,'/cpp/draft/intro-01',dict(code='// mine',stdin='1',version=0)).json['version']==1
    assert post(a,'/cpp/draft/intro-01',dict(code='// stale',stdin='',version=0)).status_code==409
    assert '// mine' not in b.get('/cpp/practice/intro-01').text
    assert post(a,'/cpp/draft/intro-01',dict(code='x'*32769,stdin='',version=1)).status_code==400
    assert post(a,'/cpp/draft/intro-01',dict(code='x',stdin='',version=True)).status_code==400
    assert post(a,'/cpp/draft/unknown',dict(code='x',version=0)).status_code==404
    assert '// mine' in a.get('/cpp/practice/intro-01').text

def test_jobs_idempotency_private_tests_reports_and_failures(app,monkeypatch):
    app.config['CPP_SYNC']=True;c=app.test_client();register(c)
    calls=[]
    def evaluate(code,stdin,cases):
        calls.append((code,stdin,cases));return dict(status='failed',passed=1,total=2,tests=[dict(index=1,label='普通分装',passed=True,status='passed',ms=1),dict(index=2,label='零数量',passed=False,status='wrong_answer',ms=1)],compile={'stderr':''},diagnostics=[])
    monkeypatch.setattr(cpp_runner,'evaluate',evaluate)
    assert '尚未测到' in c.get('/cpp/report').text
    token=secrets.token_hex(16);r=job(c,token=token,code='// answer');assert r.status_code==202
    jid=r.json['id'];assert job(c,token=token,code='// answer').json['id']==jid and len(calls)==1
    assert job(c,token=token,code='// changed').status_code==409
    assert calls[0][2]==TASKS['intro-01']['cases']
    assert '逻辑 / 边界待核对' in c.get('/cpp/report').text and '零数量' in c.get('/cpp/report').text
    assert c.get('/cpp/report/download').status_code==200
    assert c.get('/cpp/attempts/'+jid).status_code==200
    b=app.test_client();register(b,'other_cpp');assert b.get('/cpp/jobs/'+jid).status_code==404
    assert b.get('/cpp/attempts/'+jid).status_code==404
    exported=c.get('/cpp/export').json;assert exported['runs'][0]['code']=='// answer'
    assert 'cases' not in exported['runs'][0]['snapshot']
    monkeypatch.setattr(cpp_runner,'evaluate',lambda *args:dict(status='passed',passed=4,total=4,tests=[],compile={'stderr':''},diagnostics=[]))
    job(c);report=c.get('/cpp/report').text;assert '独立通过本题' in report and '2 次' in report
    # Infrastructure errors never overwrite evidence from an actual grading result.
    monkeypatch.setattr(cpp_runner,'evaluate',lambda *args:dict(status='unavailable'))
    job(c);assert '独立通过本题' in c.get('/cpp/report').text

def test_runtime_only_is_not_mastery_and_stale_jobs_expire(app,monkeypatch):
    app.config['CPP_SYNC']=True;c=app.test_client();register(c)
    monkeypatch.setattr(cpp_runner,'evaluate',lambda *args:dict(status='ok',stdout='0',stderr='',ms=1))
    r=job(c,action='run');assert '已有试运行，尚未提交评测' in c.get('/cpp/report').text
    with db(app) as con:con.execute("UPDATE cpp_runs SET status='running',started_at=? WHERE id=?",(time.time()-100,r.json['id']))
    assert c.get('/cpp/jobs/'+r.json['id']).json['status']=='interrupted'

def test_cpp_ai_context_and_code_evidence(app):
    from mathsite.assistant import signer
    c=app.test_client();register(c)
    with c.session_transaction() as session:uid=session['user_id']
    with app.app_context():token=signer().dumps(dict(user_id=uid,kind='cpp_practice',chapter_id='intro-01'))
    r=post(c,'/ai/conversations',dict(context=token));assert r.status_code==200
    with db(app) as con:
        row=con.execute('SELECT * FROM ai_conversations').fetchone();context=json.loads(row['context_snapshot'])
        assert row['mode']=='practice' and context['skills']=={'cpp:intro-01':'编程如此简单'}
        assert 'cases' not in context['question']
    with app.test_request_context('/cpp/'):
        from flask import g
        from mathsite.assistant import evidence_for
        g.user={'id':uid}
        evidence,image=evidence_for(row,dict(attach=True,code='// hi',stdin='3'))
        assert evidence['fields']['code']=='// hi' and image is None
    # Reporting AI help cannot be bypassed by self-reporting independent work.
    with db(app) as con:
        con.execute("INSERT INTO ai_messages(conversation_id,role,content) VALUES(?,'assistant','先检查变量类型')",(row['id'],))
    app.config['CPP_SYNC']=True
    from unittest.mock import patch
    with patch.object(cpp_runner,'evaluate',return_value={'status':'passed','tests':[],'passed':1,'total':1}):job(c)
    assert '提示后通过本题' in c.get('/cpp/report').text
    assert len(c.get('/cpp/export').json['ai_conversations'])==1
