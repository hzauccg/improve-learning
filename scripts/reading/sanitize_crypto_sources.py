"""Build passive local HTML snapshots from archived originals (requires beautifulsoup4)."""
from pathlib import Path
from bs4 import BeautifulSoup
import hashlib,json,html,re
from urllib.parse import urljoin,urlsplit
root=Path(__file__).resolve().parents[2]; folder=root/'var/reading/rsa-to-ecc';mp=root/'docs/reading/rsa-to-ecc-sources.json';m=json.loads(mp.read_text())
allowed=set('article main section div span p h1 h2 h3 h4 h5 h6 a pre code kbd samp blockquote ul ol li dl dt dd strong em b i u s small sub sup table thead tbody tfoot tr th td caption br hr details summary figure figcaption math mrow mi mn mo msup msub msubsup mfrac msqrt mroot mtext mtable mtr mtd mover munder munderover semantics annotation'.split())
style='body{font:18px/1.8 system-ui,sans-serif;color:#142d3c;background:#f5f8fa;margin:0}main,header{max-width:960px;margin:auto;padding:28px}main{background:white;overflow-wrap:anywhere}header{font-size:15px}a{color:#075f93}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf3f6;padding:18px}table{display:block;overflow:auto;border-collapse:collapse}td,th{padding:8px;border:1px solid #cbd7df}img{max-width:100%}.math-image{font-family:serif;background:#edf3f6;padding:0 4px}h1{line-height:1.3}'
for a in m['assets']:
 if a.get('kind')!='html' or a['status'] not in ('downloaded','extracted'): continue
 soup=BeautifulSoup((folder/a['filename']).read_bytes(),'html.parser')
 title=soup.title.get_text(' ',strip=True) if soup.title else a['url']
 area=soup.select_one('article') or soup.select_one('main') or soup.body or soup
 area.attrs={}
 for tag in list(area.find_all(['script','style','noscript','iframe','object','embed','form','nav','footer','button','input','select','textarea','link','meta'])): tag.decompose()
 for tag in list(area.find_all('img')):
  # MathWorld uses alt text to preserve mathematical formula images offline.
  alt=tag.get('alt','').strip();replacement=soup.new_tag('span');replacement['class']='math-image';replacement.string=alt or '［原站图片未包含在正文快照中］';tag.replace_with(replacement)
 for tag in list(area.find_all(True)):
  if tag.name not in allowed: tag.unwrap();continue
  attrs={}
  if tag.get('id'): attrs['id']=str(tag['id'])
  if tag.name=='a':
   href=tag.get('href','');absolute=urljoin(a['final_url'] if a.get('final_url') else a['url'],href)
   if href.startswith('#'):attrs['href']=href
   elif urlsplit(absolute).scheme in ('http','https'):attrs['href']=absolute;attrs['rel']='noopener noreferrer'
   if tag.get('name'):attrs['id']=tag['name']
  for key in ('colspan','rowspan'):
   if tag.name in ('td','th') and str(tag.get(key,'')).isdigit():attrs[key]=tag[key]
  tag.attrs=attrs
 note=a.get('note','正文阅读快照；原站脚本、导航及外链图片不随此页加载。原始 HTML 另行保留。')
 document='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+html.escape(title)+'</title><style>'+style+'</style><header><b>本地资料 · 2026-12-12</b><p>'+html.escape(note)+'</p><a href="'+html.escape(a['url'],quote=True)+'">查看来源网站</a></header><main>'+str(area)+'</main></html>'
 name=a['asset_id']+'.readable.html';(folder/name).write_text(document);a['readable_filename']=name;a['readable_sha256']=hashlib.sha256(document.encode()).hexdigest()
mp.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
print('Archived',len(m['assets']),'documents; readable HTML',sum('readable_filename' in a for a in m['assets']))
