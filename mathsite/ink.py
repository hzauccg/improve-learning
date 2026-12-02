"""Validated vector ink, immutable snapshots and additive SQLite workspaces."""
import json
import base64
import math
import re
import xml.etree.ElementTree as ET
from io import BytesIO
from flask import abort

WIDTH, HEIGHT = 1000, 720
DEFAULT_HEIGHT, MAX_HEIGHT = HEIGHT * 2, HEIGHT * 20
COLORS = {'#18344d', '#2563b8', '#b34058'}

def board(kind='blank'):
    elements=[]
    def line(points): elements.append({'type':'path','points':points})
    def label(x,y,text): elements.append({'type':'text','x':x,'y':y,'text':text})
    def length(a,b,text,offset=30):
        dx,dy=b[0]-a[0],b[1]-a[1]
        size=math.hypot(dx,dy);nx,ny=-dy/size,dx/size
        mid=[(a[0]+b[0])/2,(a[1]+b[1])/2]
        x,y=mid[0]+nx*offset,mid[1]+ny*offset
        clearance=max(13,abs(nx)*7*len(text)+4)
        line([mid,[x-nx*math.copysign(clearance,offset),y-ny*math.copysign(clearance,offset)]])
        label(x-7*len(text),y+8,text)
    if kind=='triangle':
        line([[180,120],[180,370],[780,370],[180,120]])
        line([[180,350],[200,350],[200,370]])
        for x,y,t in [(152,106,'A'),(152,400,'B'),(790,400,'C')]: label(x,y,t)
        length([180,120],[180,370],'5',34);length([180,370],[780,370],'12',34)
    elif kind=='proof':
        line([[270,70],[670,70],[670,470],[270,470],[270,70]])
        length([270,70],[670,70],'a + b',-30);length([670,70],[670,470],'a + b',-48)
    elif kind=='auxiliary':
        line([[200,100],[800,350],[200,350],[320,260],[200,100]])
        line([[311.6,248.8],[300.4,257.2],[308.8,268.4]])
        for x,y,t in [(174,85,'A'),(818,360,'B'),(170,377,'C'),(340,263,'D')]: label(x,y,t)
        a,b,c,d=[200,100],[800,350],[200,350],[320,260]
        length(a,b,'13',-28);length(c,b,'12',32);length(a,d,'4',-24);length(d,c,'3',-24)
    return {'id':kind+('-v2' if kind in ('triangle','proof','auxiliary') else '-v1'),'width':WIDTH,'height':HEIGHT,'elements':elements}

def empty_doc():
    return {'schema':1,'width':WIDTH,'height':DEFAULT_HEIGHT,'grid':True,'strokes':[]}

def validate_doc(value):
    if isinstance(value,str):
        if len(value)>1500000: abort(413)
        try: value=json.loads(value)
        except (ValueError,TypeError): abort(400,description='无法读取笔迹，请先保存本机备份。')
    if not isinstance(value,dict) or value.get('schema')!=1 or value.get('width')!=WIDTH:
        abort(400,description='笔迹格式或画布版本不匹配。')
    height=value.get('height')
    if type(height) is not int or not HEIGHT<=height<=MAX_HEIGHT:
        abort(400,description='笔迹格式或画布版本不匹配。')
    strokes=value.get('strokes')
    if not isinstance(strokes,list) or len(strokes)>1500: abort(400,description='笔迹过多，请分步提交。')
    clean=[];count=0;ids=set()
    for stroke in strokes:
        if not isinstance(stroke,dict): abort(400)
        id=stroke.get('id');color=stroke.get('color');width=stroke.get('width');points=stroke.get('points');kind=stroke.get('tool')
        if not isinstance(id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',id) or id in ids or not isinstance(color,str) or color not in COLORS or kind not in ('pen','line'):
            abort(400,description='笔迹包含无效的画笔参数。')
        ids.add(id)
        if isinstance(width,bool) or not isinstance(width,(int,float)) or not math.isfinite(width) or not 1<=width<=12: abort(400)
        if not isinstance(points,list) or not 1<=len(points)<=12000 or (kind=='line' and len(points)!=2): abort(400)
        count+=len(points)
        if count>40000: abort(413,description='本页笔迹较多，请先下载备份后分步整理。')
        for point in points:
            if not isinstance(point,list) or len(point)!=3 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in point): abort(400)
            if not (0<=point[0]<=WIDTH and 0<=point[1]<=height and 0<=point[2]<=1): abort(400)
        clean.append({'id':id,'color':color,'width':width,'tool':kind,'points':points})
    return {'schema':1,'width':WIDTH,'height':height,'grid':value.get('grid') is True,'strokes':clean}

def validate_fields(fields):
    if not isinstance(fields,dict): abort(400)
    allowed={'reasoning','answer','response','confidence','help','uncertain','note'}
    result={}
    for key,value in fields.items():
        if key not in allowed or not isinstance(value,str) or len(value)>10000: abort(400)
        result[key]=value
    return result

def svg_snapshot(doc, background):
    # Only validated numeric paths and server-authored labels enter SVG; no submitted XML.
    height=doc['height']
    root=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'0 0 {WIDTH} {height}','width':str(WIDTH),'height':str(height)})
    ET.SubElement(root,'rect',{'width':str(WIDTH),'height':str(height),'fill':'#fffef9'})
    if doc['grid']:
        path=' '.join([f'M{x} 0V{height}' for x in range(0,WIDTH+1,25)]+[f'M0 {y}H{WIDTH}' for y in range(0,height+1,25)])
        ET.SubElement(root,'path',{'d':path,'stroke':'#e5edf2','stroke-width':'1','fill':'none'})
    for item in background['elements']:
        if item['type']=='image':
            ET.SubElement(root,'image',{'x':str(item['x']),'y':str(item['y']),'width':str(item['width']),'height':str(item['height']),
                'href':item['src'],'preserveAspectRatio':'xMidYMid meet'})
        elif item['type']=='path':
            ET.SubElement(root,'polyline',{'points':' '.join(f'{p[0]},{p[1]}' for p in item['points']),'fill':'none','stroke':'#8b9aaa','stroke-width':'3'})
        else:
            el=ET.SubElement(root,'text',{'x':str(item['x']),'y':str(item['y']),'fill':'#61758a','font-size':'25','font-family':'sans-serif'});el.text=item['text']
    for s in doc['strokes']:
        pts=s['points']
        if len(pts)==1:
            ET.SubElement(root,'circle',{'cx':str(pts[0][0]),'cy':str(pts[0][1]),'r':str(s['width']/2),'fill':s['color']})
        else:
            ET.SubElement(root,'polyline',{'points':' '.join(f'{p[0]},{p[1]}' for p in pts),'fill':'none','stroke':s['color'],'stroke-width':str(s['width']),'stroke-linecap':'round','stroke-linejoin':'round'})
    return ET.tostring(root,encoding='unicode')

def png_snapshot(doc, background):
    """Render validated vector ink for vision input; no client image decoding."""
    from PIL import Image, ImageDraw, ImageFont
    height=doc['height']
    image=Image.new('RGB',(WIDTH,height),'#fffef9');draw=ImageDraw.Draw(image)
    if doc['grid']:
        for x in range(0,WIDTH+1,25): draw.line([(x,0),(x,height)],fill='#e5edf2')
        for y in range(0,height+1,25): draw.line([(0,y),(WIDTH,y)],fill='#e5edf2')
    font=ImageFont.load_default(size=24)
    for item in background['elements']:
        if item['type']=='image':
            with Image.open(BytesIO(base64.b64decode(item['src'].split(',',1)[1]))) as source:
                source=source.convert('RGB').resize((round(item['width']),round(item['height'])),Image.Resampling.LANCZOS)
                image.paste(source,(round(item['x']),round(item['y'])))
        elif item['type']=='path': draw.line([tuple(p) for p in item['points']],fill='#8b9aaa',width=3)
        else: draw.text((item['x'],item['y']-24),item['text'],fill='#61758a',font=font)
    for stroke in doc['strokes']:
        points=[tuple(p[:2]) for p in stroke['points']];width=max(1,round(stroke['width']))
        if len(points)>1: draw.line(points,fill=stroke['color'],width=width,joint='curve')
        for x,y in (points[0],points[-1]):
            r=width/2;draw.ellipse((x-r,y-r,x+r,y+r),fill=stroke['color'])
    output=BytesIO();image.save(output,format='PNG');return output.getvalue()

def workspace(db,user_id,context,snapshot,background,seed=None):
    db.execute('INSERT OR IGNORE INTO ink_workspaces(user_id,context,question_snapshot,background,draft_document,draft_fields) VALUES(?,?,?,?,?,?)',
        (user_id,context,json.dumps(snapshot,ensure_ascii=False),json.dumps(background,ensure_ascii=False),json.dumps(seed or empty_doc()),'{}'))
    row=db.execute('SELECT * FROM ink_workspaces WHERE user_id=? AND context=?',(user_id,context)).fetchone()
    # Only label positions changed in v2; preserve geometry, ink coordinates and immutable submissions.
    previous=json.loads(row['background'])
    if background.get('id') in ('triangle-v2','proof-v2','auxiliary-v2') and previous.get('id')==background['id'].replace('-v2','-v1'):
        db.execute('UPDATE ink_workspaces SET background=? WHERE id=?',(json.dumps(background,ensure_ascii=False),row['id']))
    if background.get('id','').startswith('real-figures-') and previous.get('id')=='blank-v1':
        # Existing strokes/fields stay at their exact coordinates. Saved submissions
        # remain immutable; a stale browser must reconcile the new draft version.
        db.execute('UPDATE ink_workspaces SET background=?,version=version+1 WHERE id=?',(json.dumps(background,ensure_ascii=False),row['id']))
    db.commit()
    return db.execute('SELECT * FROM ink_workspaces WHERE id=?',(row['id'],)).fetchone()

def state(row):
    return {'id':row['id'],'version':row['version'],'document':json.loads(row['draft_document']),'fields':json.loads(row['draft_fields']),'background':json.loads(row['background']),'updated_at':row['updated_at']}

def save_snapshot(db,user_id,ws,doc,fields,token,answer_id=None,lesson_id=None,parent_id=None):
    if not isinstance(token,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{16,80}',token): abort(400,description='提交标识无效，请刷新后重试。')
    old=db.execute('SELECT * FROM ink_submissions WHERE user_id=? AND token=?',(user_id,token)).fetchone()
    if old:
        if old['workspace_id']!=ws['id'] or old['answer_id']!=answer_id or old['lesson_answer_id']!=lesson_id or old['parent_id']!=parent_id: abort(409,description='提交标识已用于另一份作答。')
        if json.loads(old['document'])!=doc or json.loads(old['fields'])!=fields: abort(409,description='这次提交已经保存，请另存新的订正版本。')
        return old['id']
    cur=db.execute('INSERT INTO ink_submissions(user_id,workspace_id,answer_id,lesson_answer_id,parent_id,token,document,fields,question_snapshot,background,snapshot_svg) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
        (user_id,ws['id'],answer_id,lesson_id,parent_id,token,json.dumps(doc),json.dumps(fields,ensure_ascii=False),ws['question_snapshot'],ws['background'],svg_snapshot(doc,json.loads(ws['background']))))
    changed=db.execute('UPDATE ink_workspaces SET draft_document=?,draft_fields=?,version=version+1,updated_at=CURRENT_TIMESTAMP WHERE id=? AND version=?',(json.dumps(doc),json.dumps(fields,ensure_ascii=False),ws['id'],ws['version']))
    if not changed.rowcount: abort(409,description='提交期间另一设备更新了草稿，请核对版本后重试。')
    return cur.lastrowid
