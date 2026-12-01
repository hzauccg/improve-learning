import json
import secrets
import pytest
from test_site import app,csrf,register,db
from test_cpp import post
from mathsite import cpp_lessons
@pytest.fixture
def course(app,monkeypatch,tmp_path):
    gate=lambda after:dict(after=after,question='先预测下一步',options=['一次','两次','三次'],correct=1,feedback=['请检查初值','两次的依据正确','请检查边界'])
    section=dict(id='intro-01-s01',chapter='intro-01',number='1.1',title='程序设计概念',fingerprint='test-course-v1',hook='怎样让步骤成为程序？',prerequisite='输入与输出',objectives=['编译与执行'],takeaway='先编译再运行',pitfalls=['不要混淆文本与输出'],code='int main(){}',stdin='',stdout='',beats=[dict(title='步骤'+str(i),narration='解释'+str(i),screen='状态'+str(i),frames=[dict(caption='当前',nodes=[dict(id='x',label='x=1',x=18,y=20,tone='blue')],edges=[]),dict(caption='下一步',nodes=[dict(id='x',label='x=2',x=50,y=20,tone='gold')],edges=[])]) for i in range(6)],checkpoints=[gate(1),gate(4)])
    clip=dict(file='example-123.mp4',duration=60.,timings=[dict(start=i*10,end=i*10+9.5) for i in range(6)],sha256='test')
    monkeypatch.setattr(cpp_lessons,'COURSE',dict(sections={section['id']:section},clips={section['id']:clip}))
    app.config['CPP_MEDIA_DIR']=str(tmp_path);(tmp_path/clip['file']).write_bytes(b'0123456789')
    return section,clip

def answer(c,gate,choice=1,**extra):return post(c,'/cpp/lessons/intro-01-s01/answer',dict(fingerprint='test-course-v1',gate=gate,choice=choice,token=secrets.token_hex(16),**extra))
def state(c):return c.get('/cpp/lessons/intro-01-s01/state').json

def test_video_visibility_order_retry_and_ack(app,course):
    c=app.test_client();assert c.get('/cpp/lessons/intro-01-s01').status_code==302
    register(c);page=c.get('/cpp/lessons/intro-01-s01');assert page.status_code==200 and '<video' in page.text
    cfg=json.loads(page.text.split('id="cpp-video-config">')[1].split('</script>')[0]);assert cfg['state']['unlocked']==2
    assert 'correct' not in cfg['state']['gates'][0] and 'feedback' not in cfg['state']['gates'][0]
    assert answer(c,1).status_code==409
    token=secrets.token_hex(16);payload=dict(fingerprint='test-course-v1',gate=0,choice=0,token=token)
    result=post(c,'/cpp/lessons/intro-01-s01/answer',payload);assert result.status_code==200
    first=result.json['answers']['0'];assert not first['correct'] and not first['acknowledged']
    assert post(c,'/cpp/lessons/intro-01-s01/answer',payload).json['answers']['0']['id']==first['id']
    assert post(c,'/cpp/lessons/intro-01-s01/answer',dict(payload,choice=1)).status_code==409
    assert state(c)['unlocked']==2
    result=post(c,'/cpp/lessons/intro-01-s01/continue',dict(fingerprint='test-course-v1',answer_id=first['id']))
    assert result.json['unlocked']==5
    assert answer(c,1).status_code==200
    second=state(c)['answers']['1'];post(c,'/cpp/lessons/intro-01-s01/continue',dict(fingerprint='test-course-v1',answer_id=second['id']))
    assert state(c)['unlocked']==6
    assert '视频讲解中的思考记录' in c.get('/cpp/report').text
    assert '先预测下一步' in c.get('/cpp/report').text
    assert len(c.get('/cpp/export').json['video']['answers'])==2

def test_progress_cannot_skip_gates_and_is_owned(app,course):
    a,b=app.test_client(),app.test_client();register(a,'video_a');register(b,'video_b')
    result=post(a,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='test-course-v1',position=60,complete=True))
    assert result.json['position']==19.75 and not result.json['complete']
    row=answer(a,0).json['answers']['0']
    assert post(b,'/cpp/lessons/intro-01-s01/continue',dict(fingerprint='test-course-v1',answer_id=row['id'])).status_code==404
    assert state(b)['answers']=={}
    assert post(a,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='old',position=2)).status_code==409
    for bad in (-1,float('nan'),True):assert post(a,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='test-course-v1',position=bad)).status_code==400
    for gate in (0,1):
        if gate:answer(a,gate)
        row=state(a)['answers'][str(gate)];post(a,'/cpp/lessons/intro-01-s01/continue',dict(fingerprint='test-course-v1',answer_id=row['id']))
    assert post(a,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='test-course-v1',position=59.8,complete=True)).json['complete']
    assert state(a)['complete'] and not state(b)['complete']

def test_video_range_chapter_entry_and_missing_media(app,course):
    c=app.test_client();register(c)
    r=c.get('/cpp/lessons/media/example-123.mp4',headers={'Range':'bytes=2-5'});assert r.status_code==206 and r.data==b'2345'
    assert c.get('/cpp/lessons/media/unknown.mp4').status_code==404
    assert '/cpp/lessons/intro-01-s01' in c.get('/cpp/learn/intro-01').text
    assert '无需先阅读教材' in c.get('/cpp/learn/intro-01').text
    app.config['CPP_MEDIA_DIR']='/private/tmp/absent-cpp-video-test';assert c.get('/cpp/lessons/media/example-123.mp4').status_code==503

def test_video_ai_context_records_specific_section_and_is_owned(app,course):
    from mathsite.assistant import signer
    c=app.test_client();register(c,'video_ai')
    with c.session_transaction() as session:uid=session['user_id']
    with app.app_context():token=signer().dumps(dict(user_id=uid,kind='cpp_video',section_id='intro-01-s01'))
    r=post(c,'/ai/conversations',dict(context=token));assert r.status_code==200
    with db(app) as con:
        row=con.execute('SELECT * FROM ai_conversations WHERE user_id=?',(uid,)).fetchone()
        context=json.loads(row['context_snapshot'])
        assert row['mode']=='teaching' and context['lesson']['id']=='intro-01-s01'
        assert context['skills']=={'cpp:intro-01-s01':'程序设计概念'}
    other=app.test_client();register(other,'video_ai_other')
    assert post(other,'/ai/conversations',dict(context=token)).status_code==404
    assert len(c.get('/cpp/export').json['ai_conversations'])==1

def test_speech_timeline_uses_pcm_not_streaming_header(tmp_path):
    import importlib.util,struct,wave
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('cpp_media_builder',Path(__file__).parents[1]/'scripts/cpp/build_media.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    path=tmp_path/'streaming.wav'
    with wave.open(str(path),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b'\0'*4800)
    raw=bytearray(path.read_bytes());raw[4:8]=struct.pack('<I',0xffffffff);index=raw.index(b'data');raw[index+4:index+8]=struct.pack('<I',0xffffffff);path.write_bytes(raw)
    shape,data,seconds=module.read_audio(path)
    assert seconds==.1 and len(data)==4800 and shape==(1,2,24000)

def test_printed_pages_account_for_omitted_blanks():
    from mathsite.cpp_content import CHAPTERS
    # The advanced scan loses four blank leaves; one global offset misses
    # the start of Gaussian elimination and other concepts.
    assert CHAPTERS['advanced-03']['pdf_page']==68
    assert CHAPTERS['advanced-04']['pdf_page']==81
    assert CHAPTERS['advanced-06']['pdf_page']==152
    assert CHAPTERS['advanced-09']['pdf_page']==227
    assert CHAPTERS['advanced-10']['sections'][2]['pdf_page']==268

def test_code_video_timeline_uses_each_spoken_frame(tmp_path,monkeypatch):
    import hashlib,importlib.util,wave
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('code_media_builder',Path(__file__).parents[1]/'scripts/cpp/build_media.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    for name in ('OUT','JOBS','MEDIA'):
        folder=tmp_path/name;folder.mkdir();monkeypatch.setattr(module,name,folder)
    lesson=dict(number='1.1',title='代码追踪',presentation='code-walkthrough-v1',beats=[dict(narration='一二',frames=[dict(narration='一'),dict(narration='二')]),dict(narration='三四',frames=[dict(narration='三'),dict(narration='四')])])
    path=module.OUT/'test.json';path.write_text(json.dumps(lesson))
    path.with_suffix('.review.json').write_text(json.dumps(dict(approved=True,sha256=hashlib.sha256(path.read_bytes()).hexdigest())))
    def speech(text):
        file=tmp_path/(text+'.wav');duration={'一':.1,'二':.2,'三':.3,'四':.4}[text]
        with wave.open(str(file),'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(1000);w.writeframes(b'\0'*round(duration*2000))
        return file
    monkeypatch.setattr(module,'speech',speech)
    clip=module.prepare('test')
    assert clip['renderer']=='code'
    assert clip['timings'][0]['frames']==pytest.approx([0,.35])
    assert clip['timings'][0]['end']==pytest.approx(.55)
    assert clip['timings'][1]['frames']==pytest.approx([1.25,1.8])
    assert clip['timings'][1]['end']==pytest.approx(2.2)
    assert module.read_audio(module.JOBS/'test.wav')[2]==pytest.approx(2.9)

def test_complete_published_course_and_chapter_links(app,monkeypatch):
    from mathsite.cpp_content import BOOKS
    from pathlib import Path
    path=Path(__file__).parents[1]/'mathsite/data/cpp-course.json'
    if not path.exists():pytest.skip('Course still being produced')
    course=json.loads(path.read_text())
    monkeypatch.syspath_prepend(str(path.parents[2]/'scripts/cpp'))
    from author_course import validate
    expected={ch['id']+'-s'+str(i+1).zfill(2) for b in BOOKS for ch in b['chapters'] for i,_ in enumerate(ch['sections'])}
    assert set(course['sections'])==set(course['clips'])==expected
    c=app.test_client();register(c)
    for book in BOOKS:
        for ch in book['chapters']:
            page=c.get('/cpp/learn/'+ch['id']);assert page.status_code==200
            for i,_ in enumerate(ch['sections']):
                id=ch['id']+'-s'+str(i+1).zfill(2)
                assert '/cpp/lessons/'+id in page.text
                s=course['sections'][id];clip=course['clips'][id]
                validate(s)
                assert len(s['beats'])==len(clip['timings']) and clip['duration']>clip['timings'][-1]['end']
                assert 2<=len(s['checkpoints'])<=6 if s.get('textbook_book') else len(s['checkpoints'])==2
                for q in s['checkpoints']:
                    assert clip['timings'][q['after']]['end']+.25<clip['timings'][q['after']+1]['start']
                assert c.get('/cpp/lessons/'+id).status_code==200


def test_more_than_two_predictions_must_all_be_acknowledged(app,course):
    section,clip=course
    section['checkpoints']=[dict(section['checkpoints'][0],after=i) for i in (0,2,4)]
    c=app.test_client();register(c,'several_predictions')
    for gate,unlocked in [(0,3),(1,5),(2,6)]:
        r=answer(c,gate)
        assert r.status_code==200
        row=r.json['answers'][str(gate)]
        progress=post(c,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='test-course-v1',position=60,complete=True))
        assert not progress.json['complete']
        result=post(c,'/cpp/lessons/intro-01-s01/continue',dict(fingerprint='test-course-v1',answer_id=row['id']))
        assert result.json['unlocked']==unlocked
    assert post(c,'/cpp/lessons/intro-01-s01/progress',dict(fingerprint='test-course-v1',position=60,complete=True)).json['complete']
    assert len(c.get('/cpp/export').json['video']['answers'])==3
