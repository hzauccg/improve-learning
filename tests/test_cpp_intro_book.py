"""Complete introductory textbook coverage and independent practice entry."""
import json
from pathlib import Path

from mathsite.cpp_content import TEXTBOOK, TEXTBOOK_CHAPTERS, TEXTBOOK_TASKS, public_task
from mathsite.cpp_lessons import COURSE
from test_site import app,register


def test_entire_intro_book_has_original_examples_and_tasks():
    chapters=[c for c in TEXTBOOK_CHAPTERS if c['chapter'].startswith('intro-')]
    assert len(chapters)==5
    assert TEXTBOOK_CHAPTERS[0]==TEXTBOOK
    for chapter,count in zip(chapters,[8,32,29,39,32]):
        number=int(chapter['chapter'].split('-')[1])
        assert [e['id'] for e in chapter['examples']]==[f'{number}.{n}' for n in range(1,count+1)]
        tasks={t['id']:t for t in chapter['exercises']}
        assert set(tasks)=={id for s in chapter['coverage'] for id in s['exercises']}
        for coverage in chapter['coverage']:
            section=COURSE['sections'][coverage['section']]
            assert section['presentation']=='code-walkthrough-v1'
            assert section['coverage']['exercises']==coverage['exercises']
            assert [e['id'] for e in section['examples']]==coverage['examples']
            assert set(coverage['examples'])=={id for b in section['beats'] for id in b['example_ids']}
        for task in tasks.values():
            assert task['section'].startswith(chapter['chapter']+'-s')
            assert 'reference_code' not in task
            public=public_task(task)
            assert 'cases' not in public and public['sample'] is None
            if number>1:
                assert task['knowledge_ids']
                assert set(task['knowledge_ids'])<={k['id'] for k in chapter['knowledge']}


def test_all_intro_chapter_exercise_links_and_prompts(app):
    client=app.test_client();register(client)
    for chapter in TEXTBOOK_CHAPTERS:
        response=client.get('/cpp/exercises/'+chapter['chapter'])
        assert response.status_code==200
        for task in chapter['exercises']:
            assert '/cpp/practice/'+task['id'] in response.text
            assert client.get('/cpp/practice/'+task['id']).status_code==200


def test_authoring_constraints_do_not_modify_shared_string_schema(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    import author_intro,author_course
    assert author_course.S=={'type':'string'}
    assert author_intro.F['properties']['narration']['minLength']==60
    assert author_intro.B['properties']['title']['maxLength']==24
    assert 'minLength' not in author_intro.F['properties']['listing_label']
