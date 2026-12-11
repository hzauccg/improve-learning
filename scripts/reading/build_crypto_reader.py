"""Build the reader and portable ZIP from the supplied text and archived sources.

Run: conda run -n alpha1 python scripts/reading/build_crypto_reader.py
Archive inputs live under var/reading/rsa-to-ecc, outside Git.
"""
from pathlib import Path
import hashlib, html, json, re, zipfile

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / 'docs/reading'
ASSETS = ROOT / 'var/reading/rsa-to-ecc'
m = json.loads((DOC/'rsa-to-ecc-sources.json').read_text())
source = (DOC/'rsa-to-ecc.txt').read_text()
assert hashlib.sha256(source.encode()).hexdigest() == m['source_text_sha256']
assets = {a['url']: a for a in m['assets']}
references = {r['number']: r for r in m['references']}

def e(s): return html.escape(s, quote=True)

# Restore unambiguous superscripts/subscripts lost in the supplied plain-text paste.
replacements = {
 'E: y2=x3+ax\n+b (modp), 4a3+27b2⧸\n≡0 (modp).':'E: y² = x³ + ax + b (mod p), 4a³ + 27b² ≢ 0 (mod p).',
 '2O(b/√(log⁡log⁡b))=2o(b), b=⌈log2⁡p⌉.':'2<sup>O(b/√(log log b))</sup> = 2<sup>o(b)</sup>, b = ⌈log₂ p⌉.',
 'fn(x)=∑s∈{0,1}m(n)gn(x,s).':'f<sub>n</sub>(x) = ∑<sub>s ∈ {0,1}<sup>m(n)</sup></sub> g<sub>n</sub>(x,s).',
 'sA(n)=∑x∈{0,1}n(1)⁄(2n) qA(x).':'s<sub>A</sub>(n) = ∑<sub>x ∈ {0,1}<sup>n</sup></sub> (1/2<sup>n</sup>) q<sub>A</sub>(x).',
 'Prx←{0,1}n, A':'Pr<sub>x ← {0,1}<sup>n</sup>, A</sub>',
 'Pr攻击者的随机选择':'Pr<sub>攻击者的随机选择</sub>',
 'm(mφ(N))15':'m(m<sup>φ(N)</sup>)<sup>15</sup>',
 '(me)d':'(m<sup>e</sup>)<sup>d</sup>',
 'm(mp−1)(ed−1)/(p−1)':'m(m<sup>p−1</sup>)<sup>(ed−1)/(p−1)</sup>',
 'c=memodN':'c = m<sup>e</sup> mod N','m=cdmodN':'m = c<sup>d</sup> mod N',
 'memodN':'m<sup>e</sup> mod N','cdmodN':'c<sup>d</sup> mod N','rdmodN':'r<sup>d</sup> mod N','semodN':'s<sup>e</sup> mod N',
 'mφ(N)':'m<sup>φ(N)</sup>','m3120':'m<sup>3120</sup>','med':'m<sup>ed</sup>','cd≡':'c<sup>d</sup> ≡',
 'mp−1':'m<sup>p−1</sup>','mp≡':'m<sup>p</sup> ≡','mtR':'m<sup>t</sup>R','mt≡':'m<sup>t</sup> ≡',
 'a−1':'a<sup>−1</sup>','3−1':'3<sup>−1</sup>','m−1':'m<sup>−1</sup>',
 '115=m':'1<sup>15</sup> = m','2φ(12)':'2<sup>φ(12)</sup>',
 '21,22,23,24':'2¹, 2², 2³, 2⁴','24=16':'2⁴ = 16','36=729':'3⁶ = 729','36≡':'3⁶ ≡','76除':'7⁶ 除',
 'x2mod8':'x² mod 8','平方x2':'平方 x²','72mod8':'7² mod 8','132=169':'13² = 169','202mod77':'20² mod 77','x2≡':'x² ≡',
 '2^n−1':'2<sup>n</sup>−1','2n−1':'2<sup>n−1</sup>','2n2':'2<sup>n²</sup>','x2n':'x<sup>2ⁿ</sup>','2n':'2<sup>n</sup>',
 '{0,1}n':'{0,1}<sup>n</sup>','{0,1}3':'{0,1}³','1n':'1<sup>n</sup>',
 'n100':'n<sup>100</sup>','nk':'n<sup>k</sup>','nc':'n<sup>c</sup>','n2':'n²','2−n':'2<sup>−n</sup>',
 'g2':'g<sub>2</sub>','f2':'f<sub>2</sub>','fn':'f<sub>n</sub>','gn':'g<sub>n</sub>','hn':'h<sub>n</sub>',
 'qA':'q<sub>A</sub>','sA':'s<sub>A</sub>',
 'a11':'a₁₁','a12':'a₁₂','a13':'a₁₃','a21':'a₂₁','a22':'a₂₂','a23':'a₂₃','a31':'a₃₁','a32':'a₃₂','a33':'a₃₃',
 'r1':'r₁','r2':'r₂','rt':'r<sub>t</sub>','ri':'r<sub>i</sub>',
 'x1':'x₁','x2':'x₂','x3':'x₃','xn':'x<sub>n</sub>','xi':'x<sub>i</sub>',
 'y1':'y₁','y2':'y₂','y3':'y₃','yn':'y<sub>n</sub>','yi':'y<sub>i</sub>',
 '56mod23':'5⁶ mod 23','515mod23':'5¹⁵ mod 23','196mod23':'19⁶ mod 23','815mod23':'8¹⁵ mod 23',
 '5amod23':'5<sup>a</sup> mod 23','Bamodp':'B<sup>a</sup> mod p','Abmodp':'A<sup>b</sup> mod p',
 'Ba=':'B<sup>a</sup> =','Ab=':'A<sup>b</sup> =','(gb)a':'(g<sup>b</sup>)<sup>a</sup>','(ga)b':'(g<sup>a</sup>)<sup>b</sup>',
 'gab':'g<sup>ab</sup>','ga,gb':'g<sup>a</sup>, g<sup>b</sup>',
 'gx+r':'g<sup>x+r</sup>','gx':'g<sup>x</sup>','g0':'g⁰','5x':'5<sup>x</sup>',
 '52≡':'5² ≡','54≡':'5⁴ ≡','56≡':'5⁶ ≡',
 '𝔽p×':'𝔽<sub>p</sub><sup>×</sup>','𝔽p':'𝔽<sub>p</sub>',
 '193=6859':'19³ = 6859','y2=x3+2x+2':'y² = x³ + 2x + 2','y2=x3+ax+b':'y² = x³ + ax + b','y2=x3−x+1':'y² = x³ − x + 1',
 '12=1':'1² = 1','53+2×5':'5³ + 2×5','22余4':'2² 余4',
 'x3+ax+b−(sx+t)2=0':'x³ + ax + b − (sx+t)² = 0',
 'x2的系数':'x² 的系数','s2':'s²','3x2+a':'3x² + a','3x12+a':'3x₁² + a',
 '3×12−1':'3×1²−1','x3=12−1−1':'x₃ = 1²−1−1',
 '52+2':'5²+2','(2⋅1)−1':'(2⋅1)<sup>−1</sup>','132−5':'13²−5','32=9':'3² = 9','63+2×6':'6³+2×6',
 'dBG':'d<sub>B</sub>G','dBC1':'d<sub>B</sub>C₁','dB(rG)':'d<sub>B</sub>(rG)','dB':'d<sub>B</sub>','dA':'d<sub>A</sub>',
 'QB':'Q<sub>B</sub>','QA':'Q<sub>A</sub>','C1':'C₁','C2':'C₂','S′':'S′',
}
# Longer expressions take precedence so x² is not confused with coordinate x₂.
replacements = dict(sorted(replacements.items(),key=lambda item:-len(item[0])))
pattern = re.compile('|'.join(re.escape(k) for k in replacements))
def inline(s):
 preserved={}
 tokens=["SecP256r1MLKEM768", "SecP384r1MLKEM1024"]+re.findall(r'[A-Za-zÀ-ÿ]{4,}',s)
 math_tokens={'modp','modN','modq','Abmodp','Bamodp','cdmodN','dAQB','dAdB','dBQA','gxmodp','memodN','rdBG','rdmodN','semodN','ymodp'}
 for token in tokens:
  if token in math_tokens:continue
  key='〘'+str(len(preserved))+'〙'
  if token in s:preserved[key]=token;s=s.replace(token,key)
 s=e(s)
 s=pattern.sub(lambda match: replacements[match.group()],s)
 for key,value in preserved.items():s=s.replace(key,value)
 return re.sub(r'\[(\d+)\]',lambda match:f'<a class="cite" href="#ref-{match[1]}" aria-label="参考资料 {match[1]}">[{match[1]}]</a>',s)

CSS='''
:root{--ink:#193745;--muted:#546b78;--blue:#075f91;--line:#d5e1e8;--wash:#eef5f8}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:24px}body{margin:0;background:#f5f8fa;color:var(--ink);font:18px/1.95 system-ui,-apple-system,"PingFang SC",sans-serif}a{color:var(--blue);text-underline-offset:4px}a:hover{color:#04405e}.site-nav{max-width:1280px;margin:auto;padding:18px 32px;display:flex;justify-content:space-between;gap:16px;font-size:15px}.site-nav nav{display:flex;gap:18px;flex-wrap:wrap}.hero{background:#102f42;color:white;padding:64px max(24px,calc((100vw - 1160px)/2));border-bottom:8px solid #50c2bc}.eyebrow{font-size:14px;letter-spacing:.15em;color:#9be2dc}.hero h1{font-size:clamp(32px,5vw,54px);line-height:1.3;max-width:880px;letter-spacing:-.03em;margin:20px 0}.hero p{max-width:800px}.pills{display:flex;gap:12px;flex-wrap:wrap;font-size:14px}.pills span{border:1px solid #6e939f;border-radius:24px;padding:5px 16px}.hero a{color:#b1eee7}.layout{max-width:1280px;padding:32px;margin:auto;display:grid;grid-template-columns:245px minmax(0,1fr);gap:42px}.toc{position:sticky;top:20px;align-self:start;max-height:calc(100vh - 40px);overflow:auto;font-size:15px}.toc ol{padding-left:23px}.toc li{margin:10px 0}.toc a{text-decoration:none}.toc details>summary{font-weight:700}main{min-width:0}.chapter,.intro,.sources,.checks{background:white;border:1px solid var(--line);border-radius:18px;padding:36px;margin-bottom:28px}h2{font-size:28px;line-height:1.45;margin:0 0 24px;letter-spacing:-.02em}h3{font-size:21px;line-height:1.6;margin:38px 0 16px;border-left:4px solid #40aaa8;padding-left:14px}p{margin:20px 0;overflow-wrap:anywhere}sup,sub{font-size:.75em;line-height:0}.formula{overflow-x:auto;background:var(--wash);border-radius:10px;padding:20px;font:20px/2 Georgia,"Times New Roman",serif;white-space:normal}.formula br{line-height:2}pre{overflow:auto;background:#102f42;color:#dff4f5;padding:24px;border-radius:10px;font:15px/1.7 ui-monospace,monospace;tab-size:4}code{font-family:ui-monospace,monospace}.table-wrap{overflow:auto;margin:24px 0}table{border-collapse:collapse;min-width:540px;width:100%;font-size:16px}th{text-align:left;background:#e7f2f5;color:#193745}th,td{padding:12px 15px;border:1px solid var(--line);vertical-align:top}.cite{font-size:14px;margin-left:2px;text-decoration:none}.note{background:#eaf5f3;border-left:4px solid #30958b;padding:18px 22px;border-radius:0 10px 10px 0;font-size:16px}.note p{margin:8px 0}figure{margin:28px 0;background:#f1f7fa;border:1px solid #d1e1e9;border-radius:14px;padding:18px}figure{overflow:auto}figure svg{width:100%;min-width:600px;height:auto;display:block}figcaption{color:var(--muted);font-size:15px;margin-top:14px}svg text{font-family:system-ui,"PingFang SC",sans-serif;fill:#183748}svg .label{font-size:18px}svg .small{font-size:15px}.flow-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.flow-grid>div{background:#eaf4f8;border-radius:12px;padding:18px}.flow-grid h3{margin:0;padding:0;border:0}.flow-grid p{font-size:16px;margin:10px 0}.source-list{padding-left:30px}.source-list li{padding:18px 0;border-bottom:1px solid var(--line);font-size:16px}.source-list .actions{display:flex;gap:16px;flex-wrap:wrap;font-size:15px}.small{font-size:15px;color:var(--muted)}.question{border-top:1px solid var(--line);padding:20px 0}.question summary{cursor:pointer;color:var(--blue)}.question details{background:#eff6f8;border-radius:10px;padding:12px 18px}.question details p{font-size:16px}.toolbar{display:flex;gap:12px;flex-wrap:wrap}.button{display:inline-block;padding:8px 16px;border-radius:8px;background:#075f91;color:white;text-decoration:none}.button:hover{color:white;background:#064967}.back{font-size:14px;text-align:right}.search{font:inherit;font-size:16px;width:100%;padding:12px;border:1px solid #91a9b8;border-radius:8px}.hidden{display:none}footer{max-width:1000px;padding:20px 32px 50px;margin:auto;font-size:14px;color:var(--muted)}@media(max-width:900px){.layout{display:block;padding:20px}.toc{position:static;max-height:none;margin-bottom:22px;padding:18px;background:#fff;border:1px solid var(--line);border-radius:12px}.toc ol{columns:2}.chapter,.intro,.sources,.checks{padding:24px}.flow-grid{grid-template-columns:1fr}}@media(max-width:520px){body{font-size:17px}.hero{padding:36px 22px}.layout{padding:12px}.chapter,.intro,.sources,.checks{padding:20px 18px}.toc ol{columns:1}h2{font-size:25px}.site-nav{padding:14px 18px;flex-direction:column}figure{padding:8px}.formula{font-size:18px}}@media print{.toc,.site-nav,.toolbar,.back,.search{display:none}.hero{background:white;color:#193745;padding:24px}.layout{display:block;padding:0}.chapter{border:0;page-break-before:always}.question details{display:block}a{color:inherit}.pills{display:none}}
'''

def svg(body,height=350,label='原理图'):
 return f'<svg viewBox="0 0 760 {height}" role="img" aria-label="{e(label)}"><defs><marker id="arrow-{hashlib.md5(body.encode()).hexdigest()[:8]}" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8Z" fill="#168b91"/></marker></defs>{body}</svg>'

def sequence(title,left,right,events):
 body=f'<rect x="20" y="10" width="280" height="45" rx="12" fill="#cceae7"/><rect x="460" y="10" width="280" height="45" rx="12" fill="#d4e8f5"/><text x="160" y="40" text-anchor="middle" class="label">{e(left)}</text><text x="600" y="40" text-anchor="middle" class="label">{e(right)}</text>'
 height=95+len(events)*80
 body+=f'<path d="M160 60V{height-15} M600 60V{height-15}" stroke="#98afb8" stroke-width="2" stroke-dasharray="6 6"/>'
 for i,(direction,text) in enumerate(events):
  y=100+i*80
  if direction=='lr': path=f'M160 {y+14}H600';tri=f'M590 {y+7}L600 {y+14}L590 {y+21}'
  elif direction=='rl':path=f'M600 {y+14}H160';tri=f'M170 {y+7}L160 {y+14}L170 {y+21}'
  else:
   x=20 if direction=='left' else 440
   body+=f'<rect x="{x}" y="{y-28}" width="300" height="52" rx="8" fill="#fff" stroke="#adc5cf"/><text x="{x+150}" y="{y+5}" text-anchor="middle" class="label">{e(text)}</text>';continue
  body+=f'<path d="{path}" fill="none" stroke="#168b91" stroke-width="3"/><path d="{tri}" fill="none" stroke="#168b91" stroke-width="3"/><text x="380" y="{y}" text-anchor="middle" class="label">{e(text)}</text>'
 return '<figure>'+svg(body,height,title)+f'<figcaption>{e(title)}。实线箭头是网络上传输的公开值，方框是本地计算。图为本站重绘。</figcaption></figure>'
DIAGRAMS={
 'RSA教学加解密时序':sequence('RSA：公开加密能力，保留解密能力','爱丽丝 · 发送者','鲍伯 · 接收者',[('right','保密：p、q、d = 2753'),('rl','公开 N = 3233，e = 17'),('left','m = 65 → c = 2790'),('lr','只发送密文 2790'),('right','2790ᵈ mod 3233 = 65')]),
 'DH教学密钥交换时序':sequence('DH：没有发送共享值，双方仍算出同一个数','爱丽丝 · 秘密 a = 6','鲍伯 · 秘密 b = 15',[('lr','公开 A = 5⁶ mod 23 = 8'),('rl','公开 B = 5¹⁵ mod 23 = 19'),('left','19⁶ mod 23 = 2'),('right','8¹⁵ mod 23 = 2')]),
 '椭圆曲线ElGamal教学加解密时序':sequence('曲线点上的加密：加上共享点，再减掉它','爱丽丝 · 临时秘密 r = 2','鲍伯 · 私钥 dB = 3',[('rl','公开 QB = 3G'),('left','S = 2QB = 6G；M = 4G'),('lr','发送 C₁ = 2G，C₂ = 10G'),('right','S′ = 3C₁ = 6G'),('right','M = 10G − 6G = 4G')]),
 'ML-KEM密钥封装时序':sequence('ML-KEM：把共享秘密留在双方本地','爱丽丝 · 封装','鲍伯 · 解封装',[('right','生成公钥 ek 与私钥 dk'),('rl','公开封装公钥 ek'),('left','Encaps(ek) → (K, c)'),('lr','只发送封装密文 c'),('right','Decaps(dk, c) → K′ = K')]),
}
# Enumerate the actual finite-field points, without joining them into a real curve.
points=[(x,y) for x in range(17) for y in range(17) if (y*y-x*x*x-2*x-2)%17==0]
assert len(points)==18
body='<text x="380" y="30" text-anchor="middle" class="label">y² ≡ x³ + 2x + 2（mod 17）</text>'
for n in range(17):
 x=135+n*28;y=520-n*28
 body+=f'<path d="M{x} 72V520 M135 {y}H583" stroke="#d6e4eb"/><text x="{x}" y="546" text-anchor="middle" class="small">{n}</text><text x="116" y="{y+5}" text-anchor="end" class="small">{n}</text>'
marks={(5,1):'G',(6,3):'2G',(10,6):'3G',(16,13):'6G'}
for x,y in points:
 px=135+x*28;py=520-y*28
 body+=f'<circle cx="{px}" cy="{py}" r="7" fill="{"#047d94" if (x,y) in marks else "#8da9b7"}"/>'
 if (x,y) in marks:body+=f'<text x="{px+11}" y="{py-10}" class="label">{marks[x,y]}</text>'
body+='<text x="380" y="585" text-anchor="middle" class="label">18 个有限点 + 单位元 O = 19 个群元素</text>'
DIAGRAMS['模17椭圆曲线的有限点集']='<figure>'+svg(body,610,'有限域上的十八个离散点')+'<figcaption>本站按方程枚举绘制。点加使用代数规则，不能拿尺子连这些点来求和；O 不在坐标网格中。</figcaption></figure>'
# A self-contained real-curve diagram, independent from the mod-17 example.
import math
body=''
for row,(P,Q,R,S) in enumerate([((0,1),(1,1),(-1,1),(-1,-1)),((1,1),(1,1),(-1,-1),(-1,1))]):
 cy=180+row*350
 def xy(x,y):return 360+x*100,cy-y*64
 for sign in (-1,1):
  pts=[]
  for i in range(600):
   x=-1.324+i*.005;v=x*x*x-x+1
   if v>=0 and v<=7:pts.append(xy(x,sign*math.sqrt(v)))
  body+='<polyline points="'+' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)+'" stroke="#3385a1" stroke-width="3" fill="none"/>'
 body+=f'<path d="M140 {cy}H650 M360 {cy-170}V{cy+170}" stroke="#bacdd6"/>'
 a,b=xy(-1.6,1 if row==0 else -1.6),xy(1.7,1 if row==0 else 1.7)
 body+=f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" stroke="#d08a3d" stroke-width="2"/>'
 for name,pt in [('P',P),('Q',Q),('R',R),('P+Q' if row==0 else '2P',S)]:
  if name=='Q' and row==1:continue
  x,y=xy(*pt);body+=f'<circle cx="{x}" cy="{y}" r="6" fill="#075f91"/><text x="{x+10}" y="{y-12}" class="label">{name}={pt}</text>'
 x,y=xy(*R);x2,y2=xy(*S);body+=f'<path d="M{x} {y}L{x2} {y2}" stroke="#168b91" stroke-width="2" stroke-dasharray="5 5"/>'
 body+=f'<text x="30" y="{45+row*350}" class="label">{"弦线：先找 R，再反射" if row==0 else "切线：P 与 Q 重合，再反射"}</text>'
DIAGRAMS['椭圆曲线点加的弦线']='<figure>'+svg(body,710,'实数曲线上的弦线与切线点加规则')+'<figcaption>本站重绘实数曲线 y² = x³ − x + 1。虚线显示关于横轴反射；此图只帮助理解几何规则。</figcaption></figure>'
DIAGRAMS['OpenSSL 3.5公钥算法分类']='''<figure><div class="flow-grid"><div><h3>整数分解</h3><p>RSA<br>加密 / 签名</p></div><div><h3>离散对数</h3><p>有限域：DH、DSA<br>椭圆曲线：ECDH、ECDSA、EdDSA、SM2</p></div><div><h3>后量子机制</h3><p>模格：ML-KEM、ML-DSA<br>哈希：SLH-DSA</p></div></div><p class="note">组合成协议时再分工：身份认证 + 共享秘密建立 + 密钥派生 + 数据认证加密。X25519MLKEM768 把传统交换与后量子封装组合在一起。</p><figcaption>按原文重绘分类。列入图中表示技术类别，不代表部署建议。</figcaption></figure>'''

text=source.split('\n----')[0]
# Correct two contexts in which 2n means multiplication, not exponentiation.
text=text.replace('共2n−1个门','共 2×n−1 个门').replace('hn有2n个输入变量','hn有 2×n 个输入变量')
text=text.replace('0和2n−1的目标','0 和 2^n−1 的目标')
text=text.replace('s=\\begin{cases}\n(y_2-y_1)(x_2-x_1)^{-1},&P\\ne Q,\\\\\n(3x_1^2+a)(2y_1)^{-1},&P=Q.\n\\end{cases}', 's = (y₂−y₁)(x₂−x₁)⁻¹，P≠Q 且 x₁≠x₂；\ns = (3x₁²+a)(2y₁)⁻¹，P=Q 且 y₁≠0。\n\n')
text=text.replace('\\det\\begin{pmatrix}a&b\\\\c&d\\end{pmatrix}=ad-bc,\\qquad\n\\operatorname{perm}\\begin{pmatrix}a&b\\\\c&d\\end{pmatrix}=ad+bc.', 'det([[a,b],[c,d]]) = ad − bc；perm([[a,b],[c,d]]) = ad + bc。\n\n')
text=text.replace('x3=s2−x1−x2, y3\n=s(x1−x3)−y1.', 'x₃ = s² − x₁ − x₂，y₃ = s(x₁−x₃) − y₁。')
text=text.replace('\n椭圆曲线点加的弦线', '\n\n椭圆曲线点加的弦线')
text=text.replace('上图连接','第一幅图连接').replace('下图在P','第二幅图在P')
parts=re.split(r'\n(第[一二三四五六七八九十]+节：[^\n]+)\n',text)
chapters=list(zip(parts[1::2],parts[2::2]))
assert len(chapters)==10

# Paragraphs beginning with the same field labels in the supplied text are tables.
def record(block):
 lines=block.strip().splitlines()
 if len(lines)>1 and all('：' in line for line in lines):
  fields=[line.split('：',1) for line in lines]
  if all(len(k)<22 for k,v in fields):return fields
 return None

def render_body(content):
 blocks=re.split(r'\n\s*\n',content.strip());output=[];i=0
 while i<len(blocks):
  b=blocks[i].strip();i+=1
  if not b:continue
  # Diagram captions are separate from paragraphs in some portions of the paste.
  match=next((key for key in DIAGRAMS if b.startswith(key)),None)
  if match:
   output.append(DIAGRAMS[match])
   lines=b.splitlines()[1:]
   if lines:output.append('<p class="small">'+inline('\n'.join(lines))+'</p>')
   continue
  r=record(b)
  if r:
   rows=[r];keys=[k for k,v in r]
   while i<len(blocks):
    nxt=record(blocks[i])
    if nxt and [k for k,v in nxt]==keys:rows.append(nxt);i+=1
    else:break
   if len(rows)>1:
    output.append('<div class="table-wrap"><table><thead><tr>'+''.join('<th>'+inline(k)+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+inline(v)+'</td>' for k,v in row)+'</tr>' for row in rows)+'</tbody></table></div>');continue
  if b.startswith('p, q = 61'):
   lines=b.splitlines();end=next(j for j,l in enumerate(lines) if l.startswith('# 3233'))+1
   output.append('<pre><code>'+e('\n'.join(lines[:end]))+'</code></pre>')
   if end<len(lines):output.append('<p>'+inline('\n'.join(lines[end:]))+'</p>')
   continue
  if b.startswith('openssl '):
   lines=b.splitlines();j=0
   while j<len(lines) and (lines[j].startswith('openssl ') or lines[j].startswith('  -')):j+=1
   output.append('<pre><code>'+e('\n'.join(lines[:j]))+'</code></pre>')
   if j<len(lines):output.append('<p>'+inline('\n'.join(lines[j:]))+'</p>')
   continue
  if '\n' not in b and len(b)<65 and not re.search(r'[。；.]$',b) and '=' not in b and '≡' not in b:
   output.append('<h3>'+inline(b)+'</h3>');continue
  # Display mathematics in dedicated, scrollable blocks; prose stays as paragraphs.
  chinese=len(re.findall(r'[\u4e00-\u9fff]',b))
  if (len(b)<280 and chinese<14 and not b.endswith('：') and any(x in b for x in ['=','≡','⟹','∑'])):
   output.append('<div class="formula">'+inline(b).replace('\n','<br>')+'</div>')
  else:output.append('<p>'+inline(b).replace('\n','<br>')+'</p>')
 return '\n'.join(output)

intro='''<section class="intro" id="start"><p class="eyebrow" style="color:#075f91">先抓住三个问题</p><h2>公钥公开了，秘密为什么还在？</h2><div class="flow-grid"><div><h3>能算出，不等于能倒推</h3><p>61 × 53 = 3233 很容易。只给乘积，要找回两个因子，是另一项任务。</p></div><div><h3>双方多了一份秘密</h3><p>RSA 接收者用私钥直接还原；DH 双方用各自秘密算出相同共享值。</p></div><div><h3>换算法，也要看职责</h3><p>证明身份、建立秘密、保护正文，是三个不同的工作。</p></div></div><p>先会整数乘方、余数与简单代数，就可以从第一节的手算例子读起。第一次建议读第 1、4、5、6 节；第 2、3 节的复杂性理论和较长证明可以留到第二遍。</p><div class="note"><b>阅读说明</b><p>保留所提供材料的 10 节正文；修复粘贴中丢失的公式上下标，重绘原文提到的图。入门卡片和末尾自测由本站补充。小数字只用于理解原理，不能拿来保护实际通信。</p><p>原文的近期进展截至 2026-12-08；资料归档于 2026-12-12。研究声称、已验证定理和产品公告需要分别阅读。</p></div><div class="toolbar"><a class="button" href="#ch1">开始阅读</a><a class="button" href="#sources">查看本地资料</a><a class="button" href="rsa-to-ecc/bundle">下载完整离线包</a></div></section>'''
questions=[
 ('公开 RSA 公钥 (N,e) 后，是不是每个人都能解密？','不是。公钥支持加密运算；高效解密所需的秘密指数 d 没有公开。但这依赖合理参数和完整方案，不能只用“我不知道算法”作为安全理由。','若把 p、q 也公开，会发生什么？','可以求 φ(N)，再由 e 求出 d；私钥的秘密随之失去。'),
 ('2 模 12 没有乘法逆元，是因为还没试够多的数字吗？','不是。2 乘任何整数都为偶数，不可能与 1 模 12 同余；公因数不为 1 阻止逆元存在。','3 模 5 的逆元是什么？','2，因为 3×2=6≡1（mod 5）。逆元是另一种容易计算的运算，并非离散对数。'),
 ('DH 双方都算出 2，是否说明网络上曾经发送过 2？','不需要。教学例子只传 A=8、B=19。爱丽丝算 19⁶ mod 23，鲍伯算 8¹⁵ mod 23，结果相同。','若能算出相同值，是否就确认对方身份？','没有。还需要认证，否则中间人可以分别与双方交换密钥。'),
 ('G=(5,1)，所以椭圆曲线上的 2G=(10,2)，对吗？','不对。点加不是坐标逐项相加。在教学曲线上，按模逆元与点加公式计算，2G=(6,3)。','为什么不把模 17 的点连成一条光滑曲线？','坐标是有限域的剩余类，不是连续实数；实数图只能解释几何规则。'),
 ('一个答案可以快速核查，是否说明它一定难找？','不是。容易求解的问题也能快速核查，P 包含在 NP 中；NP 不等于“全部难题”。','枚举有一百万种可能，是否足以证明问题困难？','不足。还要排除更好的算法；普通整数开平方就是候选多却有快速算法的例子。'),
 ('网站证书使用 RSA，是否说明正文数据由 RSA 加密？','不能这样判断。证书签名、共享秘密建立和正文的对称认证加密承担不同任务。','改用 ML-KEM 后，证书是否自动变成后量子签名？','不会。ML-KEM 建立共享秘密，签名需要另行选择和部署。'),
 ('后量子密码是否要让双方买量子计算机？','不需要。“后量子”描述它要抵抗的攻击能力，标准算法可以运行在普通计算机上。','把 RSA 从 2048 位改成 4096 位，是否消除了 Shor 算法威胁？','没有。扩大传统参数不能改变该问题面对足够强量子计算机时的算法结构。'),
 ('算例能成功解密，是否就证明方案安全？','没有。正确性说明持有秘密的人能恢复消息；安全性还要分析攻击者能否恢复消息、伪造或利用实现漏洞。','裸 RSA 对同一消息总给同一密文，会泄漏什么？','攻击者可猜测消息并比较计算出的密文；完整加密方案需要合适的随机化编码等保护。')]
checks='<section id="self-check" class="checks"><h2>真的理解了吗？先解释，再核对</h2><p class="small">8 道自测由本站编写。先口头或在纸上说出理由，再展开答案；第二问换了条件，试试能否迁移。答案不上传，也不把“看懂解析”当成已经掌握。</p>'
for n,(q,a,q2,a2) in enumerate(questions,1):
 checks+=f'<div class="question"><h3>{n}. {e(q)}</h3><details><summary>核对理由与变式</summary><p>{e(a)}</p><p><b>再想一步：</b>{e(q2)}</p><details><summary>查看变式解释</summary><p>{e(a2)}</p></details></details></div>'
checks+='</section>'
ref_html='<section class="sources" id="sources"><h2>参考资料 · 本地书架</h2><p>67 条引用，去重后 58 份资料：16 份 PDF、42 份 HTML。57 份保留原始文件；NSA 页面保留正文快照，原页下载返回 403。重复引用指向同一份本地文件，并保留原有页码或章节定位。</p><p class="small">HTML 本地阅读版不加载原站脚本或外链图片；数学图片尽量保留原文替代文本。页面内未归档的进一步阅读链接仍指向来源网站。完整离线包包含文章、58 份引用资料、可用原始文件和归档清单。</p><label for="source-search">查找资料名称或编号</label><input class="search" type="search" id="source-search" placeholder="例如：RSA、NIST、椭圆曲线"><p id="source-count" class="small" aria-live="polite">67 条引用</p><ol class="source-list">'
for r in m['references']:
 a=assets[r['base_url']];n=r['number'];frag=('#'+r['fragment']) if r['fragment'] else '';local=f'rsa-to-ecc/sources/{n}'
 original=(f'<a href="{local}?download=1">下载原始 {a["kind"].upper()}</a>' if a['status']=='downloaded' else '<span>正文提取快照 · 非原始 HTML</span>')
 ref_html+=f'<li id="ref-{n}" value="{n}" data-source><b>{e(r["title"])}</b><div class="actions"><a href="{local}{e(frag)}">本地阅读 · {a["kind"].upper()}</a>{original}<a href="{e(r["url"])}" target="_blank" rel="noopener noreferrer">来源网站</a></div></li>'
ref_html+='</ol><p><a href="rsa-to-ecc/manifest">下载归档清单（含来源、日期与 SHA-256）</a></p></section>'
toc='<aside class="toc"><details open><summary>阅读目录</summary><ol><li><a href="#start">入门路线</a></li>'+''.join(f'<li><a href="#ch{n}">{e(title.split("：",1)[1])}</a></li>' for n,(title,_) in enumerate(chapters,1))+'<li><a href="#self-check">8 道理解自测</a></li><li><a href="#sources">67 条参考资料</a></li></ol></details></aside>'
body=intro
for n,(title,content) in enumerate(chapters,1):
 body+=f'<section class="chapter" id="ch{n}"><p class="eyebrow" style="color:#075f91">CHAPTER {n:02}</p><h2>{e(title)}</h2>'
 if n==8:body+='<div class="note"><b>归档补注 · 2026-12-12</b><p>Chrome 公告在 12 月 11 日补充说明：2027 年 3 月 15 日的调整针对链接至 Chrome Root Store 的公开受信任证书链；本地私有 PKI 不在这项阻止范围内。下文保留原材料截至 12 月 8 日的表述，可对照<a href="rsa-to-ecc/sources/52">本地公告 [52]</a>。</p></div>'
 body+=render_body(content)+'<p class="back"><a href="#top">回到顶部与目录</a></p></section>'
body+=checks+ref_html
script='''<script>const search=document.getElementById('source-search');search.addEventListener('input',()=>{let count=0;const term=search.value.trim().toLowerCase();document.querySelectorAll('[data-source]').forEach(item=>{const matches=(item.value+' '+item.textContent).toLowerCase().includes(term);item.hidden=!matches;if(matches)count++;});document.getElementById('source-count').textContent=count+' 条引用';});</script>'''
page='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>从 RSA 到椭圆曲线 · 读书</title><style>'+CSS+'</style></head><body id="top"><!-- site-navigation --><header class="hero"><div class="eyebrow">READING / CRYPTOGRAPHY</div><h1>从 RSA 到椭圆曲线<br>再到后量子加密</h1><p>公钥可以公开，秘密究竟藏在哪里？从能手算的余数出发，读懂密钥、计算困难与协议各自做的事。</p><div class="pills"><span>10 节完整正文</span><span>7 组原理图</span><span>8 道理解自测</span><span>58 份本地资料</span></div></header><div class="layout">'+toc+'<main>'+body+'</main></div><footer>根据用户提供材料整理 · 归档日期 2026-12-12 · 图解和自测为本站补充 · 引用文件著作权属于原作者。<br>单独 HTML 可离线阅读正文与图解；要离线打开引用，请下载完整离线包。</footer>'+script+'</body></html>'
(DOC/'rsa-to-ecc.html').write_text(page)
# Portable archive uses relative paths. No web service or JS dependencies required.
offline=page
for r in m['references']:
 a=assets[r['base_url']];local=f'rsa-to-ecc/sources/{r["number"]}';name=a.get('readable_filename',a['filename'])
 offline=offline.replace('href="'+local+'?download=1"','href="sources/'+a['filename']+'"')
 # Exact delimiter avoids replacing /1 inside /10.
 offline=offline.replace('href="'+local+'"','href="sources/'+name+'"').replace('href="'+local+'#','href="sources/'+name+'#')
offline=offline.replace('href="rsa-to-ecc/bundle"','href="#sources"').replace('下载完整离线包</a>','本包已包含全部资料</a>').replace('href="rsa-to-ecc/manifest"','href="manifest.json"')
with zipfile.ZipFile(ASSETS/'rsa-to-ecc-offline.zip','w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('rsa-to-ecc/index.html',offline)
 z.writestr('rsa-to-ecc/manifest.json',json.dumps(m,ensure_ascii=False,indent=2))
 z.writestr('rsa-to-ecc/README.txt','打开 index.html 即可离线阅读。sources 内含引用资料。外部“来源网站”和进一步阅读链接仍需联网。NSA 为正文提取快照，其余保留原始文件。\n')
 for a in m['assets']:
  for key in ('filename','readable_filename'):
   if a.get(key):z.write(ASSETS/a[key],'rsa-to-ecc/sources/'+a[key])
print('Built reader:',len(page.encode()),'bytes; chapters:',len(chapters),'points:',len(points))
