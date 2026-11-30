import base64
import json
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image
from mathsite import ink
from mathsite.exam_figures import figure_board, MEDIA
from test_site import app, register, csrf, db
from test_real_exams import start_real, submit_real
from test_ink import DOC, workspace, save
from test_assistant import provider, config as ai_config, send

SOURCE=json.loads((MEDIA.parent/'data/exams.json').read_text())
QUESTIONS={q['id']:q for p in SOURCE['papers'] for q in p['questions']}

def images(board):
    return [e for e in board['elements'] if e['type']=='image']

def test_all_stem_figures_keep_bytes_proportions_and_writing_space():
    count=0
    for q in QUESTIONS.values():
        board=figure_board(q['stemHtml']);panels=images(board)
        if panels:count+=1
        for panel in panels:
            raw=base64.b64decode(panel['src'].split(',',1)[1])
            assert raw==(MEDIA/panel['source']).read_bytes()
            assert 'media/'+panel['source'] in q['stemHtml']
            with Image.open(BytesIO(raw)) as im:
                assert abs(panel['width']/panel['height']-im.width/im.height)<.001
            assert panel['x']>=0 and panel['x']+panel['width']<=1000
            assert panel['y']>=0 and panel['y']+panel['height']<=500
    assert count>400
    assert len(images(figure_board(QUESTIONS['p01-q5']['stemHtml'])))==4
    assert len(images(figure_board(QUESTIONS['p21-q25']['stemHtml'])))==5 # no decorative brackets
    assert len(images(figure_board(QUESTIONS['p31-q2']['stemHtml'])))==5
    assert [e['text'] for e in figure_board(QUESTIONS['p31-q2']['stemHtml'])['elements'] if e['type']=='text']==['题干配图 1','选项 A','选项 B','选项 C','选项 D']
    assert [e['text'] for e in figure_board(QUESTIONS['p01-q7']['stemHtml'])['elements'] if e['type']=='text']==['选项 A','选项 B','选项 C','选项 D']
    assert not images(figure_board(QUESTIONS['p01-q1']['stemHtml']))

def test_canvas_background_survives_clear_submit_export_and_revision(app):
    c=app.test_client();register(c);url=start_real(c,'p01-q2');ws=workspace(c,url)
    assert len(images(ws['background']))==1
    saved=save(c,ws);assert saved.status_code==200
    cleared=save(c,ws,version=saved.json['version'],document=ink.empty_doc())
    assert cleared.status_code==200 and cleared.json['background']==ws['background']
    result=submit_real(c,url,'p01-q2',response='B',ink_document=json.dumps(DOC),ink_version=str(cleared.json['version']))
    assert result.status_code==302
    record=c.get('/export').json['handwriting'][0]
    assert record['background']==ws['background'] and record['document']==DOC
    svg=ET.fromstring(record['snapshot_svg'])
    assert len(svg.findall('{http://www.w3.org/2000/svg}image'))==1
    response=c.get('/ink/submissions/'+str(record['id'])+'/image.svg')
    assert 'img-src data:' in response.headers['Content-Security-Policy']
    revision=workspace(c,'/ink/submissions/'+str(record['id'])+'/revise')
    assert revision['background']==ws['background'] and revision['document']==DOC
    png=Image.open(BytesIO(ink.png_snapshot(ink.empty_doc(),ws['background']))).convert('RGB')
    box=images(ws['background'])[0]
    crop=png.crop((round(box['x']),round(box['y']),round(box['x']+box['width']),round(box['y']+box['height'])))
    assert sum(max(p)<100 for p in crop.get_flattened_data())>500

def test_legacy_draft_and_revision_gain_figures_without_rewriting_original(app):
    c=app.test_client();register(c);url=start_real(c,'p01-q2');ws=workspace(c,url)
    with db(app) as d:
        d.execute('UPDATE ink_workspaces SET background=?,draft_document=?,draft_fields=? WHERE id=?',
            (json.dumps(ink.board()),json.dumps(DOC),json.dumps({'reasoning':'LEGACY_DRAFT'}),ws['id']))
    updated=workspace(c,url)
    assert updated['document']==DOC and updated['fields']['reasoning']=='LEGACY_DRAFT'
    assert updated['version']==ws['version']+1 and images(updated['background'])
    assert workspace(c,url)['version']==updated['version']
    result=submit_real(c,url,'p01-q2',ink_document=json.dumps(DOC),ink_version=str(updated['version']))
    with db(app) as d:
        record=d.execute('SELECT * FROM ink_submissions').fetchone();id=record['id']
        old_svg=ink.svg_snapshot(DOC,ink.board())
        d.execute('UPDATE ink_submissions SET background=?,snapshot_svg=? WHERE id=?',(json.dumps(ink.board()),old_svg,id))
    revised=workspace(c,'/ink/submissions/'+str(id)+'/revise')
    assert images(revised['background']) and revised['document']==DOC
    assert c.get('/ink/submissions/'+str(id)+'/image.svg').text==old_svg

def test_ai_opt_in_attachment_includes_diagram_without_sending_base64_as_text(app,provider):
    c=app.test_client();register(c);url=start_real(c,'p01-q2');cfg=ai_config(c,url)
    chat=c.post('/ai/conversations',json={'context':cfg['token']},headers={'X-CSRF-Token':csrf(c)}).json
    response=send(c,chat,message='请看图中这两个角。',attach=True,document=DOC,fields={})
    assert response.status_code==202
    assert 'data:image' not in provider[0]['messages'][0]['content']
    last=provider[0]['messages'][-1]['content']
    assert any(p['type']=='input_image' for p in last)
    with db(app) as d:
        row=d.execute("SELECT evidence,image_png FROM ai_messages WHERE role='user'").fetchone()
        assert images(json.loads(row['evidence'])['background']) and row['image_png']
