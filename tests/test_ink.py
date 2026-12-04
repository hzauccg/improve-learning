import copy
import json
import re
import sqlite3
import pytest
from mathsite import create_app
from mathsite import ink
from mathsite.db import SCHEMA, init_db
from test_site import app, csrf, register, start, db

DOC={'schema':1,'width':1000,'height':720,'grid':True,'strokes':[{'id':'test_line','tool':'line','color':'#2563b8','width':3.5,'points':[[200,100,.5],[200,350,.5]]}]}

def workspace(c,url):
    html=c.get(url).text
    return json.loads(re.search(r'<script id="ink-config" type="application/json">(.*?)</script>',html,re.S)[1])

def save(c,ws,version=None,document=None,fields=None):
    return c.post(ws['url'],json={'version':ws['version'] if version is None else version,'document':document or DOC,'fields':fields or {'reasoning':'TEST_ONLY，不是真实学生作答。'}},headers={'X-CSRF-Token':csrf(c)})

def submit_written(c,sid,ws,token='0123456789abcdef0123456789abcdef',doc=DOC,**extra):
    data={'csrf':csrf(c),'question_id':'H01','response':'written','ink_document':json.dumps(doc),'ink_token':token,'ink_version':str(ws['version'])}
    data.update(extra)
    return c.post('/practice/'+sid,data=data)

def test_migration_preserves_existing_records_and_is_repeatable(tmp_path):
    path=tmp_path/'old.sqlite3'
    conn=sqlite3.connect(path);conn.executescript(SCHEMA)
    conn.execute("INSERT INTO users(username,password_hash) VALUES('old_user','hash-kept')")
    conn.execute("INSERT INTO practice_sessions(id,user_id,chapter,plan,mode) VALUES('old',1,'pythagorean','[\"P01\"]','mixed')")
    conn.execute("INSERT INTO answers(session_id,user_id,question_id,question_snapshot,skill,response,reasoning,confidence,help,correct,points,max_points) VALUES('old',1,'P01','{}','prerequisite','1','old reasoning','high','independent',1,3,3)")
    conn.commit();conn.close()
    init_db(path);init_db(path)
    conn=sqlite3.connect(path)
    assert conn.execute('SELECT reasoning,points,grading_status FROM answers').fetchone()==('old reasoning',3,'graded')
    assert conn.execute('SELECT version FROM schema_migrations ORDER BY version').fetchall()==[(1,),(2,),(3,),(4,),(5,),(6,),(7,),(8,),(9,),(10,),(11,),(12,)]
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

def test_drafts_cas_csrf_and_account_isolation(app):
    a,b=app.test_client(),app.test_client();register(a,'writer_a');sid=start(a,'handwriting');ws=workspace(a,'/practice/'+sid)
    assert 'correct' not in ws and ws['background']['id']=='triangle-v2'
    assert a.post(ws['url'],json={'version':0,'document':DOC,'fields':{}}).status_code==400
    result=save(a,ws);assert result.status_code==200 and result.json['version']==1
    stale=save(a,ws);assert stale.status_code==409 and stale.json['state']['document']==DOC
    new=workspace(a,'/practice/'+sid);assert new['version']==1 and new['document']==DOC
    register(b,'writer_b');assert b.get(ws['url']).status_code==404 and save(b,ws).status_code==404
    bad=a.post(ws['url'],json={'version':1,'document':DOC,'fields':{'correct':'1'}},headers={'X-CSRF-Token':csrf(a)})
    assert bad.status_code==400

def test_written_submission_is_immutable_pending_and_exported(app):
    c=app.test_client();register(c);sid=start(c,'handwriting');ws=workspace(c,'/practice/'+sid)
    assert submit_written(c,sid,ws,doc=ink.empty_doc()).status_code==400
    result=submit_written(c,sid,ws);assert result.status_code==302
    assert submit_written(c,sid,ws).status_code==302
    with db(app) as conn:
        row=conn.execute('SELECT * FROM answers').fetchone();assert row['grading_status']=='pending'
        assert conn.execute('SELECT COUNT(*) FROM ink_submissions').fetchone()[0]==1
        image=conn.execute('SELECT snapshot_svg FROM ink_submissions').fetchone()[0]
        assert '200,100 200,350' in image and '180,120' in image
    assert save(c,ws,version=1).status_code==410
    page=c.get(result.location).text;assert '手写原稿已保存' in page and '不计入客观题得分率' in page
    report=c.get('/report').text;assert '手写证据待评阅' in report and '暂无客观结果' in report
    data=c.get('/export').json;assert data['schema']==3 and data['handwriting'][0]['document']==DOC
    assert 'snapshot_svg' in data['handwriting'][0]
    downloaded=c.get('/report?download=1').text;assert 'data:image/svg+xml;base64,' in downloaded
    assert '<link rel="stylesheet"' not in downloaded and '<script defer' not in downloaded

def test_label_refresh_preserves_draft_coordinates_and_revision(app):
    c=app.test_client();register(c);sid=start(c,'handwriting');ws=workspace(c,'/practice/'+sid)
    assert save(c,ws).status_code==200
    legacy=copy.deepcopy(ws['background']);legacy['id']='triangle-v1'
    legacy['elements']=[{'type':'path','points':[[180,120],[180,370],[780,370],[180,120]]},
                        {'type':'text','x':135,'y':250,'text':'5'}]
    with db(app) as conn:
        conn.execute('UPDATE ink_workspaces SET background=? WHERE id=?',(json.dumps(legacy),ws['id']))
    refreshed=workspace(c,'/practice/'+sid)
    assert refreshed['background']['id']=='triangle-v2'
    assert refreshed['background']['elements'][0]==legacy['elements'][0]
    assert refreshed['document']==DOC and refreshed['version']==1
    assert refreshed['fields']['reasoning']=='TEST_ONLY，不是真实学生作答。'
    again=workspace(c,'/practice/'+sid)
    assert again['background']==refreshed['background'] and again['document']==DOC

def test_revision_preserves_first_evidence_and_is_idempotent(app):
    c=app.test_client();register(c);sid=start(c,'handwriting');ws=workspace(c,'/practice/'+sid);submit_written(c,sid,ws)
    first=c.get('/ink/submissions/1/image.svg').data
    edit=workspace(c,'/ink/submissions/1/revise');assert edit['document']==DOC
    modified=copy.deepcopy(DOC);modified['strokes'][0]['points'][1]=[600,400,.5]
    data={'csrf':csrf(c),'ink_document':json.dumps(modified),'ink_version':str(edit['version']),'ink_token':'revision0123456789abcdef','note':'TEST_ONLY 订正说明 <script>alert(1)</script>'}
    assert c.post('/ink/submissions/1/revise',data=data).status_code==302
    # Network retry of the same request must not create another revision.
    assert c.post('/ink/submissions/1/revise',data=data).status_code==302
    assert c.get('/ink/submissions/1/image.svg').data==first
    with db(app) as conn:
        assert conn.execute('SELECT COUNT(*) FROM ink_submissions').fetchone()[0]==2
        assert conn.execute('SELECT parent_id FROM ink_submissions WHERE id=2').fetchone()[0]==1
        assert conn.execute('SELECT grading_status FROM answers').fetchone()[0]=='pending'
    assert '&lt;script&gt;' in c.get('/report').text
    b=app.test_client();register(b,'other_student')
    for suffix in ['image.svg','download','revise']: assert b.get('/ink/submissions/1/'+suffix).status_code==404

def test_final_submission_detects_stale_draft(app):
    c=app.test_client();register(c);sid=start(c,'handwriting');ws=workspace(c,'/practice/'+sid)
    save(c,ws)
    assert submit_written(c,sid,ws).status_code==409
    with db(app) as conn: assert conn.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==0
    ws['version']=1;assert submit_written(c,sid,ws).status_code==302

def test_lesson_accepts_ink_without_text_and_gates_explanation(app):
    c=app.test_client();register(c);ws=workspace(c,'/learn/s02')
    r=c.post('/learn/s02',data={'csrf':csrf(c),'action':'submit','ink_document':json.dumps(DOC),'ink_token':'lesson0123456789abcdef','ink_version':str(ws['version'])})
    assert r.status_code==302 and 'phase=explanation' in r.location
    assert '已提交手写思路' in c.get(r.location).text
    with db(app) as conn:
        assert conn.execute('SELECT COUNT(*) FROM lesson_answers').fetchone()[0]==1
        assert conn.execute('SELECT lesson_answer_id FROM ink_submissions').fetchone()[0]==1

def test_answered_lesson_reopens_and_accepts_a_new_version(app):
    c=app.test_client();register(c);ws=workspace(c,'/learn/s02')
    first={'csrf':csrf(c),'action':'submit','answer':'TEST_ONLY first answer','ink_document':json.dumps(DOC),'ink_token':'first0123456789abcdef','ink_version':str(ws['version'])}
    assert c.post('/learn/s02',data=first).status_code==302
    original=c.get('/ink/submissions/1/image.svg').data
    assert c.get('/chapters/pythagorean').status_code==200
    reopened=workspace(c,'/learn/s02')
    assert reopened['document']==DOC and reopened['fields']['answer']=='TEST_ONLY first answer'
    revised=copy.deepcopy(DOC);revised['strokes'][0]['points'][1]=[600,400,.5]
    second={**first,'answer':'TEST_ONLY new answer','ink_document':json.dumps(revised),'ink_token':'second0123456789abcdef','ink_version':str(reopened['version'])}
    result=c.post('/learn/s02',data=second)
    assert result.status_code==302 and 'phase=explanation' in result.location
    assert 'TEST_ONLY new answer' in c.get(result.location).text
    assert c.get('/ink/submissions/1/image.svg').data==original
    with db(app) as conn:
        assert conn.execute('SELECT COUNT(*) FROM lesson_answers').fetchone()[0]==2
        assert conn.execute('SELECT COUNT(*) FROM ink_submissions').fetchone()[0]==2

@pytest.mark.parametrize('mutation',[
    lambda d:d.update(width=500),
    lambda d:d.update(height=719),
    lambda d:d.update(height=ink.MAX_HEIGHT+1),
    lambda d:d.update(height=720.5),
    lambda d:d.update(height=True),
    lambda d:d.update(height='1440'),
    lambda d:d['strokes'][0].update(color='url(https://evil.example)'),
    lambda d:d['strokes'][0].update(color=[]),
    lambda d:d['strokes'][0].update(id='<script>'),
    lambda d:d['strokes'][0]['points'][0].__setitem__(0,float('nan')),
    lambda d:d['strokes'][0]['points'][0].__setitem__(1,721),
    lambda d:d['strokes'][0].update(width=True),
    lambda d:d['strokes'].append(copy.deepcopy(d['strokes'][0])),
])
def test_malformed_ink_is_rejected(app,mutation):
    c=app.test_client();register(c);ws=workspace(c,'/learn/s01');doc=copy.deepcopy(DOC);mutation(doc)
    assert save(c,ws,document=doc).status_code==400
    assert c.get(ws['url']).json['version']==0

def test_server_snapshot_is_vector_image_with_no_active_content(app):
    with app.app_context():
        valid=ink.validate_doc(DOC);result=ink.svg_snapshot(valid,ink.board('auxiliary'))
        assert '<script' not in result and '<image' not in result and '<foreignObject' not in result
        assert '200,100 800,350 200,350 320,260 200,100' in result


def test_extended_paper_roundtrip_submission_export_and_revision(app):
    c=app.test_client();register(c);sid=start(c,'handwriting');ws=workspace(c,'/practice/'+sid)
    assert ws['document']['height']==1440
    extended=copy.deepcopy(DOC);extended['height']=2160
    extended['strokes'].append(dict(id='lower_line',tool='line',color='#18344d',width=4,points=[[300,1800,.5],[700,1900,.5]]))
    saved=save(c,ws,document=extended)
    assert saved.status_code==200 and saved.json['document']==extended
    restored=workspace(c,'/practice/'+sid)
    assert restored['document']==extended and restored['background']==ws['background']
    conflict=save(c,ws,document=DOC)
    assert conflict.status_code==409 and conflict.json['state']['document']==extended
    assert submit_written(c,sid,restored,doc=extended).status_code==302
    data=c.get('/export').json['handwriting'][0];id=data['id']
    assert data['document']==extended
    original=c.get(f'/ink/submissions/{id}/image.svg').text
    assert 'viewBox="0 0 1000 2160"' in original and '300,1800 700,1900' in original
    assert c.get(f'/ink/submissions/{id}/download').json['document']==extended
    revision=workspace(c,f'/ink/submissions/{id}/revise')
    assert revision['document']==extended
    revised=copy.deepcopy(extended);revised['height']=2880
    revised['strokes'][-1]['points'][1]=[700,2500,.5]
    result=c.post(f'/ink/submissions/{id}/revise',data=dict(csrf=csrf(c),ink_document=json.dumps(revised),ink_version=str(revision['version']),ink_token='longpaperrevision0123456789',note='在新增空间继续订正'))
    assert result.status_code==302
    assert c.get(f'/ink/submissions/{id}/image.svg').text==original
    assert c.get('/export').json['handwriting'][-1]['document']==revised


def test_extended_svg_and_ai_png_include_bottom_ink(app):
    from io import BytesIO
    from PIL import Image
    import xml.etree.ElementTree as ET
    doc=copy.deepcopy(DOC);doc['height']=ink.MAX_HEIGHT;doc['grid']=False
    doc['strokes'][0]['points']=[[200,ink.MAX_HEIGHT-80,.5],[800,ink.MAX_HEIGHT-80,.5]]
    with app.app_context():
        validated=ink.validate_doc(doc)
        svg=ET.fromstring(ink.svg_snapshot(validated,ink.board('triangle')))
        assert svg.attrib['viewBox']==f'0 0 1000 {ink.MAX_HEIGHT}'
        assert svg[0].attrib['height']==str(ink.MAX_HEIGHT)
        png=Image.open(BytesIO(ink.png_snapshot(validated,ink.board('triangle'))))
        assert png.size==(1000,ink.MAX_HEIGHT)
        assert png.getpixel((500,ink.MAX_HEIGHT-80))==(37,99,184)
        assert png.getpixel((500,ink.MAX_HEIGHT-20))==(255,254,249)
