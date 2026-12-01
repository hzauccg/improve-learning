import io
import html
import json
import re
import secrets
from pathlib import Path

from mathsite import cpp_runner
from mathsite.cpp_content import TEXTBOOK, TEXTBOOK_TASKS, public_task
from test_site import app, csrf, register, db
from test_cpp import post
from test_assistant import provider, config, send


def test_complete_textbook_inventory_and_all_exercise_links(app):
    assert [e['id'] for e in TEXTBOOK['examples']]==['1.'+str(i) for i in range(1,9)]
    tasks={id:t for id,t in TEXTBOOK_TASKS.items() if t['chapter']=='intro-01'}
    assert sum(t['category']=='练习' for t in tasks.values())==8
    assert sum(t['category']=='实验与思考' for t in tasks.values())==6
    c=app.test_client();register(c)
    chapter=c.get('/cpp/learn/intro-01').text
    for id,task in tasks.items():
        url='/cpp/practice/'+id
        assert '/cpp/exercises/intro-01' in chapter
        assert url in c.get('/cpp/exercises/intro-01').text
        assert url in c.get('/cpp/lessons/'+task['section']).text
        page=c.get(url);assert page.status_code==200
        assert task['prompt'] in html.unescape(page.text)
        assert 'cases' not in public_task(task) and public_task(task)['sample'] is None
        cfg=config(c,url)
        assert cfg['mode']=='practice'


def test_textbook_drafts_and_jobs_are_per_question(app,monkeypatch):
    app.config['CPP_SYNC']=True;c=app.test_client();register(c)
    first='intro-01-s02-exercise-01';second='intro-01-s02-exercise-02'
    assert post(c,'/cpp/draft/'+first,dict(code='// first',stdin='',version=0)).status_code==200
    assert '// first' not in c.get('/cpp/practice/'+second).text
    calls=[]
    def evaluate(code,stdin,cases):
        calls.append(cases);return dict(status='passed',passed=1,total=1,tests=[],compile={'stderr':''})
    monkeypatch.setattr(cpp_runner,'evaluate',evaluate)
    body=dict(code='int main(){}',stdin='',action='submit',help='independent',reflection='先求每台每天的工作量，再计算总量。',token=secrets.token_hex(16))
    assert post(c,'/cpp/practice/'+first+'/jobs',{**body,'reflection':''}).status_code==400
    response=post(c,'/cpp/practice/'+first+'/jobs',body);assert response.status_code==202
    assert post(c,'/cpp/practice/'+first+'/jobs',body).json['id']==response.json['id'] and len(calls)==1
    assert calls[0]==TEXTBOOK_TASKS[first]['cases']
    assert post(c,'/cpp/practice/'+second+'/jobs',body).status_code==409
    b=app.test_client();register(b,'other_textbook')
    assert b.get(response.json['url']).status_code==404
    report=c.get('/cpp/report').text
    assert '独立通过输出核验' in report and body['reflection'] in report
    assert body['reflection'] in c.get('/cpp/report/download').text
    saved=c.get('/cpp/export').json['runs'][0]
    assert saved['snapshot']['section']=='intro-01-s02' and saved['snapshot']['category']=='练习'


def test_chapter_exercise_entry_and_private_progress(app,monkeypatch):
    app.config['CPP_SYNC']=True;c=app.test_client();register(c)
    first='intro-01-s02-exercise-01';second='intro-01-s02-exercise-02'
    assert c.get('/cpp/exercises/unknown').status_code==404
    page=c.get('/cpp/exercises/intro-01').text
    assert '实验与思考' in page and '/cpp/practice/'+first in page
    assert '/cpp/exercises/intro-01' in c.get('/cpp/').text
    monkeypatch.setattr(cpp_runner,'evaluate',lambda *args:dict(status='passed',passed=1,total=1,tests=[]))
    body=dict(code='int main(){}',stdin='',action='run',help='independent',reflection='先计算每台效率。',token=secrets.token_hex(16))
    post(c,'/cpp/practice/'+first+'/jobs',body)
    assert '/cpp/practice/'+first in c.get('/cpp/exercises/intro-01?filter=unanswered').text
    assert '/cpp/practice/'+first not in c.get('/cpp/exercises/intro-01?filter=submitted').text
    post(c,'/cpp/practice/'+first+'/jobs',{**body,'action':'submit','token':secrets.token_hex(16)})
    submitted=c.get('/cpp/exercises/intro-01?filter=submitted').text
    assert '/cpp/practice/'+first in submitted and '/cpp/practice/'+second not in submitted
    assert '输出已通过' in submitted
    other=app.test_client();register(other,'other_exercise_progress')
    assert '/cpp/practice/'+first not in other.get('/cpp/exercises/intro-01?filter=submitted').text
    assert '/cpp/practice/basic-01' in c.get('/cpp/exercises/basic-01').text
    assert app.test_client().get('/cpp/exercises/intro-01').status_code==302


def test_expected_compile_failure_is_observation_not_wrong_answer(app,monkeypatch):
    app.config['CPP_SYNC']=True;c=app.test_client();register(c)
    id='intro-01-s03-activity-02'
    def evaluate(code,stdin,cases):
        assert cases is None
        return dict(status='compile_error',compile={'stderr':'undeclared setprecision'},diagnostics=[])
    monkeypatch.setattr(cpp_runner,'evaluate',evaluate)
    body=dict(code='// header removed',stdin='',action='submit',help='independent',reflection='删除头文件后找不到 setprecision；恢复后可编译。',token=secrets.token_hex(16))
    r=post(c,'/cpp/practice/'+id+'/jobs',body)
    assert r.json['status']=='recorded' and r.json['result']['observed_status']=='compile_error'
    report=c.get('/cpp/report').text
    assert '观察记录待核对' in report and body['reflection'] in report
    assert '语法待核对' not in report


def test_textbook_ai_binds_question_and_never_sends_grading_answers(app,provider):
    c=app.test_client();register(c)
    id='intro-01-s02-exercise-01';cfg=config(c,'/cpp/practice/'+id)
    chat=post(c,'/ai/conversations',dict(context=cfg['token'])).json
    send(c,chat,message='我不知道先求哪个量。')
    context=json.loads(provider[0]['messages'][0]['content'].split('：',1)[1])
    assert context['question']['id']==id and context['mode']=='practice'
    assert 'cases' not in context['question'] and context['question']['sample'] is None
    assert set(context['skills'])=={'cpp:intro-01-s02'}
    with db(app) as con:
        row=con.execute('SELECT * FROM ai_conversations').fetchone()
        assert row['question_id']==id and row['chapter']=='cpp:intro-01'


def test_decimal_grading_accepts_precision_but_not_nan_extra_tokens_or_wrong_value():
    case=dict(output='1.92',numeric=True)
    for value in ['1.92','1.92000000','1.92e0']:assert cpp_runner.output_matches(value,case)
    for value in ['nan','inf','1.9','1.92 2','费用1.92']:assert not cpp_runner.output_matches(value,case)
    assert not cpp_runner.output_matches('1.920',dict(output='1.92'))


def test_source_boundaries_include_cross_page_exercises_and_appendix(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    from source_plan import sources
    # Local source files are intentionally outside Git; this test checks the
    # source extraction only in authoring environments where they are present.
    if not (Path(__file__).parents[1]/'var/cpp-course/source-text/intro.txt').exists():
        import pytest;pytest.skip('local textbook source cache unavailable')
    rows={s['id']:s for s in sources() if s['chapter']=='intro-01'}
    assert '主函数' in rows['intro-01-s01']['text'] and 'A.5' in rows['intro-01-s01']['text']
    assert '58' in rows['intro-01-s02']['text'] and '例 1.6' not in rows['intro-01-s02']['text']
    assert '791' in rows['intro-01-s03']['text'] and 'setprecision' in rows['intro-01-s03']['text']


def test_textbook_video_coverage_and_per_frame_timing():
    from mathsite.cpp_lessons import COURSE
    for coverage in TEXTBOOK['coverage']:
        lesson=COURSE['sections'][coverage['section']]
        assert [e['id'] for e in lesson['examples']]==coverage['examples']
        assert set(coverage['examples'])=={id for beat in lesson['beats'] for id in beat['example_ids']}
        assert lesson['coverage']['exercises']==coverage['exercises']
        for beat,timing in zip(lesson['beats'],COURSE['clips'][lesson['id']]['timings']):
            assert len(beat['frames'])==len(timing['frames'])
            assert beat['narration']==''.join(f['narration'] for f in beat['frames'])
            assert len({json.dumps({k:f[k] for k in ('listing','active','values','console')},sort_keys=True) for f in beat['frames']})>1
