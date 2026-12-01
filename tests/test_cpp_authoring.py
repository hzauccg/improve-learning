"""The offline course producer stops on terminal SSE events, without waiting for EOF."""
import json
from pathlib import Path


def test_completed_stream_does_not_wait_for_connection_close(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    import author_course
    response={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{"status":"ok"}'}]}]}
    class Stream:
        headers={'Content-Type':'text/event-stream'}
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def __iter__(self):
            yield b'data: '+json.dumps(dict(type='response.completed',response=response)).encode()+b'\n'
            raise AssertionError('A completed response must not wait for another stream event')
    monkeypatch.setattr(author_course,'api_key',lambda **kw:'test-only')
    monkeypatch.setattr(author_course.urllib.request,'urlopen',lambda *args,**kw:Stream())
    assert author_course.request('test',max_output_tokens=100)=={'status':'ok'}


def test_generated_listing_lines_keep_indentation_and_highlight_numbers(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    import author_intro
    frame=dict(listing=['int value = 1;', '', '    ++value;'],active=[1,3])
    author_intro.fix_highlights([dict(frames=[frame])])
    assert frame['listing']=='int value = 1;\n\n    ++value;'
    assert frame['active']==[1,3]
    assert author_intro.F['properties']['listing']['maxItems']==10


def test_exhausted_credits_stop_retries(monkeypatch):
    import pytest
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/'scripts/cpp'))
    from api_errors import check_credit,CreditBalanceError
    for code in ['credit_balance_exhausted','insufficient_quota']:
        with pytest.raises(CreditBalanceError):check_credit(dict(code=code))
    check_credit(dict(code='rate_limit_exceeded'))


def test_file_example_displays_input_and_actual_output_safely():
    from jinja2 import Environment,FileSystemLoader,select_autoescape
    env=Environment(loader=FileSystemLoader(Path(__file__).parents[1]/'mathsite/templates'),autoescape=select_autoescape(['html']))
    variant=dict(name='文件倒序',note='临时目录核验',code='int main(){}',stdin='',mode='run',stdout='',input_files={'reverse.in':'3\n1 2 3'},files={'reverse.out':'3 2 1\n<script>not html</script>'})
    example=dict(label='例5.5',title='倒序输出',page=117,prompt='读取文件并倒序写入。',variants=[variant])
    html=env.get_template('cpp_textbook_examples.html').render(lesson=dict(examples=[example],edition_notes=[]))
    assert 'reverse.in' in html and 'reverse.out' in html and '3 2 1' in html
    assert '&lt;script&gt;' in html and '<script>' not in html
