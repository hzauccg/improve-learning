"""Foundation-book coverage, self-contained practice and source boundaries."""
import json
from pathlib import Path
from mathsite.cpp_content import BOOKS,TEXTBOOK_CHAPTERS,public_task
from mathsite.cpp_lessons import COURSE
from test_site import app,register


def test_basic_source_boundaries_keep_prefaces_and_shared_page_tails(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    from textbook_source import basic_sources
    book=dict(sha256='test',chapters=[dict(id='basic-01',sections=[dict(id='1.1',title='甲',page=1,pdf_page=9),dict(id='1.2',title='乙',page=2,pdf_page=10)]),dict(id='basic-02',sections=[dict(id='2.1',title='丙',page=3,pdf_page=11)])])
    pages=['']*253
    pages[8]='第一章导言\n1.1 甲\n例题的前半段'
    pages[9]='1.2 页眉\n上一节的跨页结尾\n1.2 乙\n第二节正文'
    pages[10]='第二章导言\n2.1 丙\n第三节正文'
    pages[252]='索 引\n不应进入课堂'
    rows=list(basic_sources(book,pages))
    assert '第一章导言' in rows[0]['text'] and '上一节的跨页结尾' in rows[0]['text']
    assert '第二节正文' not in rows[0]['text'] and '第二章导言' not in rows[1]['text']
    assert '第二章导言' in rows[2]['text'] and '不应进入课堂' not in rows[2]['text']


def test_basic_book_all_sections_examples_and_task_coverage():
    chapters=[c for c in TEXTBOOK_CHAPTERS if c['chapter'].startswith('basic-')]
    assert len(chapters)==9
    book=next(b for b in BOOKS if b['id']=='basic')
    for chapter,outline,count in zip(chapters,book['chapters'],[12,15,9,15,5,14,13,10,9]):
        number=int(chapter['chapter'].split('-')[1])
        assert [e['id'] for e in chapter['examples']]==[f'{number}.{n}' for n in range(1,count+1)]
        assert len(chapter['coverage'])==len(outline['sections'])
        tasks={t['id']:t for t in chapter['exercises']}
        assert set(tasks)=={id for section in chapter['coverage'] for id in section['exercises']}
        for coverage in chapter['coverage']:
            lesson=COURSE['sections'][coverage['section']]
            assert lesson['textbook_book']=='basic' and lesson['presentation']=='code-walkthrough-v1'
            assert lesson['coverage']==coverage
            assert set(coverage['examples'])=={id for beat in lesson['beats'] for id in beat['example_ids']}
            assert len(lesson['checkpoints'])>=2
        for task in tasks.values():
            public=public_task(task)
            assert 'reference_code' not in task and 'cases' not in public and public['sample'] is None
            assert task['knowledge_ids'] and set(task['knowledge_ids'])<={k['id'] for k in chapter['knowledge']}


def test_basic_lessons_exercises_are_available_and_private(app):
    client=app.test_client();assert client.get('/cpp/exercises/basic-01').status_code==302
    register(client)
    for chapter in [c for c in TEXTBOOK_CHAPTERS if c['chapter'].startswith('basic-')]:
        entry=client.get('/cpp/exercises/'+chapter['chapter']);assert entry.status_code==200
        assert '/cpp/exercises/'+chapter['chapter'] in client.get('/cpp/learn/'+chapter['chapter']).text
        for coverage in chapter['coverage']:
            page=client.get('/cpp/lessons/'+coverage['section']);assert page.status_code==200
            cfg=json.loads(page.text.split('id="cpp-video-config">')[1].split('</script>')[0])
            assert all('correct' not in g and 'feedback' not in g for g in cfg['state']['gates'])
        for task in chapter['exercises']:
            assert '/cpp/practice/'+task['id'] in entry.text
            assert client.get('/cpp/practice/'+task['id']).status_code==200


def test_histogram_grading_preserves_columns():
    from mathsite.cpp_runner import output_matches
    case=dict(output='  *\n* *\nA B\n',layout=True)
    assert output_matches('  *  \r\n* * \r\nA B\r\n',case)
    assert not output_matches('*\n* *\nA B\n',case)
    assert not output_matches('  * *\n*\nA B\n',case)
    assert output_matches('1   2\n',dict(output='1 2'))


def test_basic_submission_keeps_question_context_and_reports_feedback(app,monkeypatch):
    import secrets
    from mathsite import cpp_runner
    from mathsite.cpp_content import TEXTBOOK_TASKS
    from test_cpp import post
    from test_site import db
    task=next(t for t in TEXTBOOK_TASKS.values() if t['chapter'].startswith('basic-') and t['assessment']=='automatic')
    app.config['CPP_SYNC']=True
    client=app.test_client();register(client,'basic_practice')
    def evaluate(code,stdin,cases):
        assert cases==task['cases']
        return dict(status='wrong_answer',passed=0,total=1,tests=[dict(label='边界检查',passed=False,status='ok')])
    monkeypatch.setattr(cpp_runner,'evaluate',evaluate)
    response=post(client,'/cpp/practice/'+task['id']+'/jobs',dict(code='int main(){}',stdin='',action='submit',help='independent',reflection='先用最小输入检查边界。',token=secrets.token_hex(16)))
    assert response.status_code==202
    with db(app) as connection:
        row=connection.execute('SELECT * FROM cpp_runs WHERE task_id=?',(task['id'],)).fetchone()
        snapshot=json.loads(row['snapshot'])
        assert snapshot['section']==task['section'] and snapshot['knowledge_ids']==task['knowledge_ids']
    report=client.get('/cpp/report').text
    assert task['title'] in report and '计算或表达步骤待核对' in report
    assert '先用最小输入检查边界。' in client.get('/cpp/report/download').text
    other=app.test_client();register(other,'basic_other')
    assert other.get(response.json['url']).status_code==404
