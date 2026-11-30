"""Immutable, proportion-preserving answer-paper backgrounds from stem images only."""
import base64
import hashlib
import math
import re
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image
from . import ink

MEDIA = Path(__file__).resolve().parents[1] / 'docs/初中数学/exams/media'

class StemImages(HTMLParser):
    def __init__(self):
        super().__init__();self.paths=[];self.labels={};self.paragraphs=[];self.p_images=[];self.p_text=[]

    def handle_starttag(self,tag,attrs):
        if tag=='p':self.p_images=[];self.p_text=[]
        if tag!='img':return
        attrs=dict(attrs);src=attrs.get('src','')
        if not re.fullmatch(r'media/p\d{2}/image\d+\.jpeg',src):return
        width=re.search(r'width:\s*([\d.]+)px',attrs.get('style',''))
        # The source uses narrow images for decorative brackets around the year
        # and reference data. These are not geometry diagrams.
        if width and float(width[1])<12:return
        self.paths.append(src[6:])
        self.p_images.append(src[6:])

    def handle_data(self,text):
        self.p_text.append(text)

    def handle_endtag(self,tag):
        if tag!='p':return
        text=''.join(self.p_text)
        # Only attach option letters when the original explicitly supplies A–D
        # for a four-image row. Never infer option meaning from image content.
        letters=re.findall(r'(?:^|\s)([ABCD])[.．、]',text)
        if re.fullmatch(r'\s*A\s+B\s+C\s+D\s*',text) or letters==list('ABCD'):
            row=self.p_images or (self.paragraphs[-1] if self.paragraphs else [])
            if len(row)==4:self.labels.update(zip(row,['选项 '+letter for letter in 'ABCD']))
        self.paragraphs.append(self.p_images[:])

@lru_cache(maxsize=128)
def figure_board(stem_html):
    parser=StemImages();parser.feed(stem_html);figures=[]
    for path in dict.fromkeys(parser.paths):
        raw=(MEDIA/path).read_bytes()
        with Image.open(MEDIA/path) as image:
            w,h=image.size
        if min(w,h)<20:continue
        figures.append((path,raw,w,h))
    if not figures:return ink.board()
    count=len(figures);cols=1 if count==1 else 2 if count<=4 else 3
    rows=math.ceil(count/cols);cell_w=920/cols;cell_h=470/rows
    elements=[]
    for i,(path,raw,w,h) in enumerate(figures):
        x=40+(i%cols)*cell_w;y=30+(i//cols)*cell_h
        scale=min((cell_w-40)/w,(cell_h-48)/h,2.5)
        width=round(w*scale,3);height=round(h*scale,3)
        elements.append(dict(type='text',x=x+16,y=y+24,text=parser.labels.get(path,f'题干配图 {i+1}')))
        elements.append(dict(type='image',x=round(x+(cell_w-width)/2,3),y=round(y+38+(cell_h-48-height)/2,3),
            width=width,height=height,source=path,src='data:image/jpeg;base64,'+base64.b64encode(raw).decode()))
    identity=hashlib.sha256(stem_html.encode()+b''.join(f[1] for f in figures)).hexdigest()[:20]
    return dict(id='real-figures-v1-'+identity,width=ink.WIDTH,height=ink.HEIGHT,elements=elements)
