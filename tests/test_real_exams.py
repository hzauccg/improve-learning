import json
import re
import hashlib
from pathlib import Path
from mathsite import create_app, real_exams
from test_site import app, csrf, register, db
from test_ink import DOC
from test_assistant import provider, config as ai_config, send


def start_real(c,qid=None,**filters):
    data=dict(csrf=csrf(c),**filters)
    if qid:data['question_id']=qid
    result=c.post('/real/start',data=data)
    assert result.status_code==302
    c.get(result.location)
    return result.location


def submit_real(c,url,qid,response='A',**extra):
    return c.post(url,data=dict(csrf=csrf(c),question_id=qid,response=response,**extra))


def test_catalog_import_completeness_provenance_and_idempotence(app):
    source=json.loads((real_exams.ROOT/'data/exams.json').read_text())
    supplement=json.loads((real_exams.ROOT/'data/exams-shenzhen-grade8.json').read_text())
    extra=[q for p in supplement['papers'] for q in p['questions']]
    with db(app) as d:
        assert d.execute('SELECT count(*) FROM exam_questions').fetchone()[0]==795+len(extra)
        assert d.execute('SELECT count(*) FROM exam_questions WHERE missing=0').fetchone()[0]==793+sum(not q['missing'] for q in extra)
        assert d.execute('SELECT sum(total_score) FROM exam_papers').fetchone()[0]==4080+sum(p['totalScore'] for p in supplement['papers'])
        assert d.execute('SELECT count(*) FROM exam_question_knowledge').fetchone()[0]==2012+sum(len(q['knowledgeIds'])+len(q['topicIds']) for q in extra)
        assert d.execute('SELECT count(*) FROM exam_questions WHERE correct_choice IS NOT NULL').fetchone()[0]==305
        for p in source['papers']+supplement['papers']:
            assert hashlib.sha256((real_exams.ROOT/p['sourceFile']).read_bytes()).hexdigest()==p['sha256']
            for q in p['questions']:
                stored=d.execute('SELECT * FROM exam_questions WHERE id=?',(q['id'],)).fetchone()
                assert json.loads(stored['source_json'])==q
                links={r[0] for r in d.execute('SELECT knowledge_id FROM exam_question_knowledge WHERE question_id=?',(q['id'],))}
                assert links==set(q['knowledgeIds']+q['topicIds'])
                for path in re.findall(r'src="([^"]+)"',q['stemHtml']+q['answerHtml']):
                    assert (real_exams.ROOT/path).is_file()
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as d:assert d.execute('SELECT count(*) FROM exam_imports').fetchone()[0]==1


def test_filtering_no_answer_leak_and_private_submissions(app):
    c=app.test_client();assert c.get('/real/').status_code==302
    register(c)
    assert '深圳八年级' in c.get('/real/').text and '实盘' in c.get('/').text
    assert c.get('/real/?chapter=not-a-chapter').status_code==400
    url=start_real(c,chapter='c:20',knowledge='20.1.1')
    sid=url.rsplit('/',1)[-1]
    with db(app) as d:
        plan=json.loads(d.execute('SELECT plan FROM exam_sessions WHERE id=?',(sid,)).fetchone()[0])
        assert 1<=len(plan)<=6
        assert all(q['chapterId']=='c:20' and '20.1.1' in q['knowledgeIds'] for q in plan)
    page=c.get(url).text
    assert 'answerHtml' not in page and 'correct_choice' not in page and plan[0]['answerHtml'] not in page
    assert c.get(url+'/feedback/'+plan[0]['id']).status_code==404
    other=app.test_client();register(other,'another_real_student')
    assert other.get(url).status_code==404
    assert other.get(url+'/result').status_code==404
    assert c.post('/real/start',data={}).status_code==400
    with db(app) as d:missing=d.execute('SELECT id FROM exam_questions WHERE missing=1').fetchone()[0]
    assert c.post('/real/start',data={'csrf':csrf(c),'question_id':missing}).status_code==400


def test_choice_feedback_retry_repractice_weighted_report(app):
    c=app.test_client();register(c);url=start_real(c,'p01-q1')
    first=submit_real(c,url,'p01-q1',response='B',reasoning='测试原稿，不代表真实学生。')
    assert first.status_code==302 and '选项需要修正' in c.get(first.location).text
    assert submit_real(c,url,'p01-q1',response='A').location==first.location
    next_url=start_real(c,'p01-q1');submit_real(c,next_url,'p01-q1',response='A')
    with app.test_request_context():
        with db(app) as d:uid=d.execute('SELECT id FROM users').fetchone()[0]
        data=real_exams.report_data(uid)
        assert data['total']==2 and data['possible']==2 and data['earned']==0
        assert data['gaps'][0]['wrong']==1
    exported=c.get('/export').json
    assert len(exported['real_exam_attempts'])==2 and exported['answers']==[]
    assert exported['real_exam_attempts'][0]['response']=='B'
    assert exported['real_exam_attempts'][0]['question_snapshot']['sourceTags']
    assert '实盘真题记录' in c.get('/report?download=1').text
    assert '选项正确' in c.get(next_url+'/result').text


def test_written_pending_ink_revision_feedback_and_restore(app):
    c=app.test_client();register(c)
    with db(app) as d:qid=d.execute("SELECT id FROM exam_questions WHERE type='解答题' AND missing=0 LIMIT 1").fetchone()[0]
    url=start_real(c,qid)
    assert submit_real(c,url,qid,response='').status_code==400
    page=c.get(url).text;cfg=json.loads(re.search(r'<script id="ink-config" type="application/json">(.*?)</script>',page,re.S)[1])
    saved=c.post(cfg['url'],json={'version':cfg['version'],'document':DOC,'fields':{'response':'测试答案'}},headers={'X-CSRF-Token':csrf(c)})
    assert saved.status_code==200
    assert submit_real(c,url,qid,response='',ink_document=json.dumps(DOC),ink_version=str(cfg['version'])).status_code==409
    restored=json.loads(re.search(r'<script id="ink-config" type="application/json">(.*?)</script>',c.get(url).text,re.S)[1])
    assert restored['fields']['response']=='测试答案'
    result=submit_real(c,url,qid,response='',ink_document=json.dumps(DOC),ink_version=str(saved.json['version']))
    assert result.status_code==302 and '等待评阅' in c.get(result.location).text
    with db(app) as d:
        a=d.execute('SELECT * FROM exam_attempts').fetchone()
        assert a['grading_status']=='pending' and a['correct'] is None and a['earned'] is None
        iid=a['ink_submission_id']
    assert c.post(cfg['url'],json={'version':saved.json['version']+1,'document':DOC,'fields':{}},headers={'X-CSRF-Token':csrf(c)}).status_code==410
    assert c.get('/ink/submissions/'+str(iid)+'/revise').status_code==200
    c.post('/ink/submissions/'+str(iid)+'/revise',data={'csrf':csrf(c),'note':'测试订正：补充说明依据。'})
    assert '订正版本' in c.get(result.location).text
    assert c.post(result.location,data={'csrf':csrf(c),'self_review':'stuck'}).status_code==302
    assert '仍有卡点' in c.get('/report').text
    fresh=create_app({'TESTING':True,'SECRET_KEY':'test-only-secret','DATABASE':app.config['DATABASE']})
    with db(fresh) as d:assert d.execute('SELECT count(*) FROM exam_attempts').fetchone()[0]==1


def test_unknown_score_not_zero_and_all_session_questions_saved(app):
    c=app.test_client();register(c)
    with db(app) as d:
        row=d.execute("SELECT * FROM exam_questions WHERE id='p01-q1'").fetchone()
        snapshot=json.loads(row['source_json']);snapshot['score']=None
        d.execute('UPDATE exam_questions SET score=NULL,source_json=? WHERE id=?',(json.dumps(snapshot),row['id']));d.commit()
    url=start_real(c,row['id']);submit_real(c,url,row['id'],response=row['correct_choice'])
    with db(app) as d:
        a=d.execute('SELECT * FROM exam_attempts').fetchone()
        assert a['correct']==1 and a['earned'] is None and a['max_score'] is None
    url=start_real(c,type='选择题',paper='p01');sid=url.rsplit('/',1)[-1]
    with db(app) as d:plan=json.loads(d.execute('SELECT plan FROM exam_sessions WHERE id=?',(sid,)).fetchone()[0])
    assert submit_real(c,url,plan[-1]['id']).status_code==409
    for q in plan:
        c.get(url);assert submit_real(c,url,q['id'],response=q['correct']).status_code==302
    assert c.get(url).location.endswith('/result')
    assert '这一轮已完成' in c.get(url+'/result').text


def test_real_ai_binds_question_knowledge_and_diagrams(app,provider):
    c=app.test_client();register(c);url=start_real(c,'p01-q2');cfg=ai_config(c,url)
    assert cfg['mode']=='practice'
    result=c.post('/ai/conversations',json={'context':cfg['token']},headers={'X-CSRF-Token':csrf(c)})
    assert result.status_code==200
    chat=result.json
    assert send(c,chat,message='两个角的关系怎样判断？').status_code==202
    context=json.loads(provider[0]['messages'][0]['content'].split('：',1)[1])
    assert context['mode']=='practice' and context['question']['id']=='p01-q2'
    assert '7.1.1' in context['skills'] and 'answerHtml' not in context['question']
    assert any(part.get('type')=='input_image' for m in provider[0]['messages'] if isinstance(m['content'],list) for part in m['content'])
    assert provider[1]['name']=='practice_reply_check'
    submit_real(c,url,'p01-q2',response='B')
    with db(app) as d:
        assert d.execute('SELECT hint_used FROM exam_attempts').fetchone()[0]==1
        assert d.execute('SELECT chapter FROM ai_conversations').fetchone()[0]=='c:7'
    assert '两个角的关系怎样判断' in c.get('/report?download=1').text


def test_catalog_update_and_rollback_preserve_old_attempts(app,tmp_path,monkeypatch):
    c=app.test_client();register(c);url=start_real(c,'p01-q1');submit_real(c,url,'p01-q1',response='A')
    original=(real_exams.ROOT/'data/exams.json').read_bytes()
    target=tmp_path/'catalog';(target/'data').mkdir(parents=True)
    changed=json.loads(original);changed['papers'][0]['questions'][0]['stemText']='IMPORT_TEST_ONLY changed catalog wording'
    file=target/'data/exams.json';file.write_text(json.dumps(changed))
    monkeypatch.setattr(real_exams,'ROOT',target)
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as d:
        assert 'IMPORT_TEST_ONLY' in d.execute("SELECT source_json FROM exam_questions WHERE id='p01-q1'").fetchone()[0]
        assert 'IMPORT_TEST_ONLY' not in d.execute('SELECT question_snapshot FROM exam_attempts').fetchone()[0]
    file.write_bytes(original);real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as d:
        assert 'IMPORT_TEST_ONLY' not in d.execute("SELECT source_json FROM exam_questions WHERE id='p01-q1'").fetchone()[0]
        assert d.execute('SELECT count(*) FROM exam_attempts').fetchone()[0]==1
