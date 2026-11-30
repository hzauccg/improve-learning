import json
import re
from pathlib import Path
from test_site import app,csrf,register,db

COURSE=json.loads((Path(__file__).resolve().parents[1]/'docs/初中数学/lessons/pythagorean/data/video-course.json').read_text())

def config(c,unit='s01'):
    html=c.get('/learn/'+unit).text
    return json.loads(re.search(r'<script id="guided-config" type="application/json">(.*?)</script>',html,re.S)[1])

def post(c,url,data):
    return c.post(url,json=data,headers={'X-CSRF-Token':csrf(c)})

def choose(c,cfg,gate,choice,token):
    return post(c,cfg['answerUrl'],dict(fingerprint=cfg['fingerprint'],checkpoint_id=gate['id'],choice_id=choice,token=token))

def acknowledge(c,cfg,answer):
    return post(c,cfg['continueUrl'],dict(fingerprint=cfg['fingerprint'],answer_id=answer['id']))

def test_order_feedback_acknowledgement_reload_and_retry(app):
    c=app.test_client();register(c);cfg=config(c);unit=COURSE['units'][0];first=unit['checkpoints'][0]
    assert 'explanation' not in cfg['phases']
    assert all('correct' not in g and all('feedback' not in o for o in g['options']) for g in cfg['gates'])
    assert choose(c,cfg,unit['checkpoints'][1],'A','skip-token-0123456789').status_code==409
    assert choose(c,cfg,first,'INVALID','bad-token-0123456789').status_code==400
    wrong=next(o['id'] for o in first['options'] if o['id']!=first['correct'])
    result=choose(c,cfg,first,wrong,'retry-token-0123456789')
    assert result.status_code==200 and result.json['answer']['correct'] is False
    assert result.json['answer']['feedback']==next(o['feedback'] for o in first['options'] if o['id']==wrong)
    assert 'explanation' not in result.json['state']['phases']
    restored=config(c)
    assert restored['answers']['k1']['acknowledged'] is False
    assert choose(c,cfg,first,wrong,'retry-token-0123456789').json['answer']['id']==result.json['answer']['id']
    assert choose(c,cfg,first,first['correct'],'retry-token-0123456789').status_code==409
    assert choose(c,cfg,first,first['correct'],'other-token-0123456789').status_code==409
    assert post(c,cfg['completeUrl'],{'fingerprint':cfg['fingerprint']}).status_code==409
    continued=acknowledge(c,cfg,result.json['answer'])
    assert continued.status_code==200 and 'explanation' in continued.json['state']['phases']
    assert acknowledge(c,cfg,result.json['answer']).status_code==200
    with db(app) as con:
        row=con.execute('SELECT * FROM lesson_checkpoint_answers').fetchone()
        assert row['acknowledged_at'] and row['correct']==0
        assert json.loads(row['question_snapshot'])['context']==unit['beats']['intro']
        assert con.execute('SELECT COUNT(*) FROM lesson_checkpoint_answers').fetchone()[0]==1
    exported=c.get('/export').json
    assert exported['guided_answers'][0]['choice_id']==wrong and exported['guided_answers'][0]['feedback']
    assert exported['answers']==[]  # Guided choices must not inflate independent practice scores.

def test_choice_records_are_private_and_versioned(app):
    a,b=app.test_client(),app.test_client();register(a,'guide_a');register(b,'guide_b');cfg=config(a);gate=COURSE['units'][0]['checkpoints'][0]
    result=choose(a,cfg,gate,gate['correct'],'private-token-0123456789')
    assert acknowledge(b,cfg,result.json['answer']).status_code==404
    assert config(b)['answers']=={} and b.get('/export').json['guided_answers']==[]
    bad=dict(cfg,fingerprint='stale-version')
    assert choose(a,bad,gate,'A','stale-token-0123456789').status_code==409
    assert a.post(cfg['answerUrl'],json={}).status_code==400

def test_all_units_complete_only_after_feedback_and_export_evidence(app):
    c=app.test_client();register(c)
    for unit in COURSE['units']:
        cfg=config(c,unit['id'])
        for gate in unit['checkpoints']:
            result=choose(c,cfg,gate,gate['correct'],f'{unit["id"]}-{gate["id"]}-unique-token-123456')
            assert result.status_code==200
            assert acknowledge(c,cfg,result.json['answer']).status_code==200
        assert config(c,unit['id'])['complete'] is False
        assert post(c,cfg['completeUrl'],{'fingerprint':cfg['fingerprint']}).status_code==200
        assert post(c,cfg['completeUrl'],{'fingerprint':cfg['fingerprint']}).status_code==200
        assert config(c,unit['id'])['complete'] is True
    data=c.get('/export').json
    assert len(data['guided_answers'])==26 and len(data['guided_completions'])==12
    report=c.get('/report').text
    assert '暂无客观结果' in report and '讲解中的推导选择与卡点' in report
    assert '不计入独立练习得分率' in report
    assert '讲解中的推导选择与卡点' in c.get('/report?download=1').text
