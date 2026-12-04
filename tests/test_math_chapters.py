import copy
import json
import re
from test_site import app, csrf, register, db
from test_favorites import save
from test_assistant import open_chat
from mathsite import create_app
from mathsite.content import QUESTIONS as ORIGINAL
from mathsite.math_chapter_content import CHAPTERS, UNITS, QUESTIONS, BY_ID


def start(c, chapter='real-numbers', unit='', kind='choice'):
    return c.post('/math/chapters/'+chapter+'/practice', data=dict(csrf=csrf(c), unit=unit, kind=kind))


def submit(c, url, q, **overrides):
    data=dict(csrf=csrf(c),question_id=q['id'],response=q['correct'] or 'written',
              reasoning='测试作答记录，不是真实学习证据。',help='independent',confidence='high')
    data.update(overrides)
    return c.post(url,data=data)


def test_catalog_lessons_and_reading_are_separate_from_answers(app):
    c=app.test_client()
    assert c.get('/math/chapters/real-numbers').status_code==302
    register(c)
    home=c.get('/subjects/math').text
    assert len(ORIGINAL)==29 and len(QUESTIONS)==36 and len(BY_ID)==36
    assert len(UNITS)==12
    for chapter in CHAPTERS:
        path='/math/chapters/'+chapter
        assert path in home
        page=c.get(path)
        assert page.status_code==200
        assert 'chapter=c:'+str(CHAPTERS[chapter]['number']) in page.text
        assert len([q for q in QUESTIONS if q['chapter']==chapter])==18
    for unit in UNITS.values():
        path='/math/learn/'+unit['id']
        assert c.get(path).status_code==200
        for _ in range(2):
            assert c.post(path,data=dict(csrf=csrf(c),action='read')).status_code==302
    with db(app) as con:
        assert con.execute('SELECT COUNT(*) FROM math_unit_completions').fetchone()[0]==12
        assert con.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==0
        assert con.execute('SELECT COUNT(*) FROM lesson_completions').fetchone()[0]==0
    assert len(c.get('/export').json['math_reading_progress'])==12
    other=app.test_client();register(other,'other_reader')
    assert other.get('/export').json['math_reading_progress']==[]
    assert c.post('/math/learn/real-roots',data={'action':'read'}).status_code==400
    assert c.get('/math/learn/not-a-unit').status_code==404
    assert c.get('/math/chapters/not-a-chapter').status_code==404
    assert start(c,unit='coord-pair').status_code==400
    assert start(c,kind='invalid').status_code==400


def test_practice_snapshots_rotation_report_history_and_ai(app,monkeypatch):
    c=app.test_client();register(c)
    first=start(c);assert first.status_code==302
    sid=first.location.rsplit('/',1)[-1]
    with db(app) as con:
        plan=json.loads(con.execute('SELECT plan FROM practice_sessions WHERE id=?',(sid,)).fetchone()[0])
        assert len({BY_ID[q]['unit_id'] for q in plan})==6
        assert con.execute('SELECT COUNT(*) FROM ink_workspaces').fetchone()[0]==6
    q=copy.deepcopy(BY_ID[plan[0]])
    monkeypatch.setitem(BY_ID[q['id']],'correct','3' if q['correct']!='3' else '0')
    monkeypatch.setitem(BY_ID[q['id']],'explanation','Changed content must not overwrite the saved question.')
    page=c.get(first.location).text
    assert q['explanation'] not in page
    assert '/math/chapters/real-numbers/practice' in page
    chat=open_chat(c,first.location)
    with db(app) as con:
        context=json.loads(con.execute('SELECT context_snapshot FROM ai_conversations WHERE id=?',(chat['id'],)).fetchone()[0])
        assert context['chapter']=='real-numbers'
        assert context['skills'][q['skill']]==UNITS[q['skill']]['title']
        assert 'correct' not in context['question']
    feedback=submit(c,first.location,q)
    assert '本次结果正确' in c.get(feedback.location).text
    assert q['explanation'] in c.get(feedback.location).text
    assert '/math/learn/'+q['unit_id'] in c.get(feedback.location).text
    assert submit(c,first.location,q).location==feedback.location
    for qid in plan[1:]:
        assert submit(c,first.location,BY_ID[qid]).status_code==302
    assert c.get(first.location).location.endswith('/result')
    assert c.get(first.location+'/result').status_code==200
    assert c.get('/report').status_code==200
    assert q['title'] in c.get('/profile/history?subject=math').text
    exported=c.get('/export').json
    assert len(exported['answers'])==6
    assert exported['answers'][0]['question_snapshot']['correct']==q['correct']
    second=start(c)
    with db(app) as con:
        other=json.loads(con.execute('SELECT plan FROM practice_sessions WHERE id=?',(second.location.rsplit('/',1)[-1],)).fetchone()[0])
        assert not set(plan)&set(other)
    fresh=create_app({'TESTING':True,'SECRET_KEY':app.config['SECRET_KEY'],'DATABASE':app.config['DATABASE']})
    with db(fresh) as con:
        assert con.execute('SELECT COUNT(*) FROM answers').fetchone()[0]==6
        assert con.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0]==12


def test_coordinates_handwriting_favorites_and_ownership(app):
    c=app.test_client();register(c)
    first=start(c,'coordinates','coord-pair','handwriting')
    q=BY_ID['C03'];sid=first.location.rsplit('/',1)[-1]
    assert c.get(first.location).status_code==200
    with db(app) as con:
        background=json.loads(con.execute('SELECT background FROM ink_workspaces WHERE context=?',('practice:'+sid+':C03',)).fetchone()[0])
        assert background['id']=='coordinate-plane-v1'
        assert any(e.get('text')=='-5' for e in background['elements'])
    assert submit(c,first.location,q,reasoning='').status_code==400
    feedback=submit(c,first.location,q)
    assert '手写原稿已保存 · 待评阅' in c.get(feedback.location).text
    assert c.get('/report').status_code==200
    with db(app) as con:
        answer=con.execute('SELECT * FROM answers').fetchone()
        assert answer['grading_status']=='pending'
        submission=con.execute('SELECT * FROM ink_submissions').fetchone()
    assert c.get('/ink/submissions/'+str(submission['id'])+'/revise').status_code==200
    save(c,'math','C03')
    assert '平面直角坐标系' in c.get('/favorites/?subject=math').text
    with db(app) as con:
        fid=con.execute('SELECT id FROM question_favorites').fetchone()[0]
    repeat=c.post('/favorites/'+str(fid)+'/practice',data=dict(csrf=csrf(c)))
    assert repeat.location!=first.location
    assert 'name="question_id" value="C03"' in c.get(repeat.location).text
    other=app.test_client();register(other,'other_solver')
    for path in [first.location,first.location+'/result',feedback.location]:
        assert other.get(path).status_code==404
    assert submit(other,first.location,q).status_code==404
    assert other.get('/export').json['answers']==[]
    assert other.post('/favorites/'+str(fid)+'/practice',data=dict(csrf=csrf(other))).status_code==404


def test_report_recommendation_dispatches_to_matching_chapter(app):
    c=app.test_client();register(c)
    r=c.post('/practice',data=dict(csrf=csrf(c),mode='coord-translate'))
    assert r.status_code==302
    sid=r.location.rsplit('/',1)[-1]
    with db(app) as con:
        row=con.execute('SELECT * FROM practice_sessions WHERE id=?',(sid,)).fetchone()
        assert row['chapter']=='coordinates'
        assert json.loads(row['plan'])==['C13','C14']
