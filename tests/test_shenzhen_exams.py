import hashlib
import importlib.util
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from mathsite import real_exams
from test_site import app, register, db, csrf
from test_real_exams import start_real, submit_real

ROOT = real_exams.ROOT
DATA = json.loads((ROOT/'data/exams-shenzhen-grade8.json').read_text())


def test_review_and_media_are_complete():
    base=json.loads((ROOT/'data/exams.json').read_text())
    known={i['id']:i for i in base['items']}
    questions=[q for p in DATA['papers'] for q in p['questions']]
    assert len(questions)==162
    assert sum(q['missing'] for q in questions)==6
    assert {p['examYear'] for p in DATA['papers']}=={2024,2025,2026}
    for p in DATA['papers']:
        assert hashlib.sha256((ROOT/p['sourceFile']).read_bytes()).hexdigest()==p['sha256']
        assert [q['number'] for q in p['questions']]==list(range(1,p['questionCount']+1))
        for q in p['questions']:
            assert q['mappingStatus']=='reviewed' and q['knowledgeIds'] and q['reviewNote']
            assert q['primaryId']==q['knowledgeIds'][0]
            assert q['chapterId']=='c:'+str(known[q['primaryId']]['chapter'])
            assert {m['target'] for m in q['mapping']}==set(q['knowledgeIds']+q['topicIds'])
            assert all(k in known for k in q['knowledgeIds']+q['topicIds'])
            assert q['answerStatus']=='unavailable' and q['answerText']==''
            soup=BeautifulSoup(q['stemHtml'],'html.parser')
            assert not soup.select('script,iframe,object,embed,input,mfenced')
            assert not any(a.startswith('on') for t in soup.find_all(True) for a in t.attrs)
            for image in soup.select('img'):
                assert re.fullmatch(r'media/p\d{2}/image\d+\.jpeg',image['src'])
                assert (ROOT/image['src']).is_file()
            if q['type']=='选择题': assert len(soup.select('.op-item'))==4


def test_filtered_practice_pending_grade_and_idempotence(app):
    c=app.test_client();register(c)
    page=c.get('/real/?collection=shenzhen-grade8-2024-2026&year=2026&semester=上&examType=期中')
    assert page.status_code==200 and '当前找到 20 道题' in page.text
    assert '深圳麒麟中学' in page.text
    assert '知识点识别依据' in page.text
    assert c.get('/real/?year=2027').status_code==400
    assert c.post('/real/start',data=dict(csrf=csrf(c),question_id='p37-q4')).status_code==400
    url=start_real(c,'p40-q1')
    assert '原卷答案待补充' in c.get(url).text
    result=submit_real(c,url,'p40-q1',response='D')
    assert result.status_code==302
    with db(app) as d:
        before=d.execute('SELECT question_snapshot FROM exam_attempts').fetchone()[0]
        assert d.execute('SELECT grading_status FROM exam_attempts').fetchone()[0]=='pending'
        count=d.execute('SELECT count(*) FROM exam_questions').fetchone()[0]
    real_exams.import_catalog(app.config['DATABASE'])
    with db(app) as d:
        assert d.execute('SELECT count(*) FROM exam_questions').fetchone()[0]==count
        assert d.execute('SELECT question_snapshot FROM exam_attempts').fetchone()[0]==before
        assert d.execute('SELECT count(*) FROM exam_imports').fetchone()[0]==1
    assert c.get('/real/media/p40/image1.jpeg').status_code==200


def test_extractor_preserves_math_and_removes_active_content():
    spec=importlib.util.spec_from_file_location('sz_import',Path(__file__).resolve().parents[1]/'scripts/import_shenzhen_exams.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    from urllib.parse import quote
    mml='<math><mfenced open="{" close=""><mfrac><mi>x</mi><mn>2</mn></mfrac></mfenced></math>'
    src='https://math.21cnjy.com/math2svg/mml2svg?mml='+quote(mml)
    raw=BeautifulSoup('<div><script>alert(1)</script><img onerror="bad()" src="'+src+'"><input></div>','html.parser').div
    clean=module.clean(raw,'p99',{},False)
    assert clean.math.mfrac and clean.math.mo.get_text()=='{'
    assert not clean.select('mfenced,script,input,img')
    assert '________' in clean.get_text()
