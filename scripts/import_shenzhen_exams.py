"""Rebuild the reviewed Shenzhen grade 8 supplement from public paper pages.

Run with conda run -n alpha1 python scripts/import_shenzhen_exams.py.
Only --fetch accesses the network; normal builds use the archived sources.
"""
import argparse
import copy
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from bs4 import BeautifulSoup, NavigableString
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / 'docs/初中数学/exams'
MANIFEST = ROOT / 'data/shenzhen-sources.json'
REVIEW = ROOT / 'data/shenzhen-review.tsv'
MATH_TAGS = set('math mrow mi mn mo mfrac msup msub msubsup msqrt mroot mtable mtr mtd mfenced mover munder munderover menclose mspace mpadded mstyle mtext semantics annotation'.split())
HTML_TAGS = set('div p span br strong b i em u sub sup table tbody thead tr th td ol ul li img'.split())


def fetch(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        subprocess.run(['curl', '-fLsS', '--retry', '2', '--max-time', '45', url, '-o', str(path)], check=True)
    return path.read_bytes()


def math_text(node):
    if isinstance(node, NavigableString):
        return str(node)
    parts = [math_text(c) for c in node.children]
    if node.name == 'mfrac': return '(' + parts[0] + ')/(' + parts[1] + ')'
    if node.name == 'msqrt': return '√(' + ''.join(parts) + ')'
    if node.name == 'mroot': return 'root(' + ','.join(parts) + ')'
    if node.name == 'msup': return '(' + parts[0] + ')^(' + parts[1] + ')'
    if node.name == 'msub': return parts[0] + '_(' + parts[1] + ')'
    if node.name == 'msubsup': return parts[0] + ('_('+parts[1]+')' if parts[1] else '') + ('^('+parts[2]+')' if parts[2] else '')
    if node.name == 'sup': return '^(' + ''.join(parts) + ')'
    if node.name == 'sub': return '_(' + ''.join(parts) + ')'
    if node.name in ('mtr', 'mtd'): return ' ' + ''.join(parts) + ' '
    if node.name == 'mfenced': return node.get('open', '(') + ','.join(parts) + node.get('close', ')')
    return ''.join(parts)


def plain(fragment):
    result = copy.copy(fragment)
    for node in result.select('math'):
        node.replace_with(math_text(node))
    for node in result.select('sup,sub'):
        node.replace_with(math_text(node))
    for node in result.select('img'):
        node.replace_with('[配图 ' + node.get('src', '') + ']')
    return re.sub(r'\s+', ' ', result.get_text(' ', strip=True)).strip()


def clean(fragment, paper_id, media, allow_fetch):
    fragment = copy.copy(fragment)
    fragment.attrs = {'class':'q-mc'}
    for node in fragment.select('a.ques-origin,script,style,iframe,object,embed,annotation-xml'):
        node.decompose()
    for node in fragment.select('input'):
        node.replace_with('________')
    for node in fragment.select('img'):
        url = node.get('src', '')
        if url.startswith('//'): url = 'https:' + url
        mml = parse_qs(urlparse(url).query).get('mml')
        if mml:
            math = BeautifulSoup(mml[0], 'html.parser').find('math')
            if math is None: raise ValueError('Malformed MathML')
            # mfenced is absent from MathML Core (Chromium); expand explicitly.
            for fence in list(math.select('mfenced')):
                maker=BeautifulSoup('', 'html.parser')
                opening=fence.get('open','('); closing=fence.get('close',')')
                left=maker.new_tag('mo'); left.string=opening
                right=maker.new_tag('mo'); right.string=closing
                fence.name='mrow'; fence.attrs={}
                if opening: fence.insert(0,left)
                if closing: fence.append(right)
            node.replace_with(math)
        else:
            if urlparse(url).hostname not in ('tikupic.21cnjy.com', 'tiku.21cnjy.com'):
                raise ValueError('Unexpected image host: ' + url)
            if url not in media:
                name = f'media/{paper_id}/image{len(media)+1}.jpeg'
                dest = ROOT / name
                if not dest.exists():
                    if not allow_fetch: raise ValueError('Missing image: ' + name)
                    cached = ROOT / 'originals/shenzhen/media' / (hashlib.sha256(url.encode()).hexdigest() + '.bin')
                    im = Image.open(io.BytesIO(fetch(url, cached))).convert('RGBA')
                    bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.getchannel('A'))
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    bg.save(dest, 'JPEG', quality=95)
                media[url] = name
            node['src'] = media[url]
            node['class'] = 'exam-image'
            node['alt'] = '原试题配图'
    for node in list(fragment.find_all(True)):
        if node.name not in MATH_TAGS | HTML_TAGS:
            node.unwrap(); continue
        attrs = {'xmlns', 'display', 'mathvariant', 'stretchy', 'fence', 'separator', 'open', 'close', 'separators', 'columnalign', 'rowalign', 'columnspacing', 'rowspacing', 'linethickness', 'notation', 'accent', 'accentunder', 'width', 'height', 'depth', 'lspace', 'voffset'} if node.name in MATH_TAGS else {'colspan','rowspan'}
        if node.name == 'img': attrs |= {'src','alt','width','height','class'}
        if node.name in ('div','span','ol','ul','li'): attrs |= {'class'}
        node.attrs = {k:v for k,v in node.attrs.items() if k in attrs}
    return fragment


def build(allow_fetch=False):
    manifest = json.loads(MANIFEST.read_text())
    reviews = {}
    if REVIEW.exists():
        for line in REVIEW.read_text().splitlines():
            if not line or line.startswith('#'): continue
            qid, ids, basis = line.split('|',2)
            assert qid not in reviews, qid
            reviews[qid] = dict(ids=ids.split(','),basis=basis,missing='暂停练习' in basis,
                                contentNote=basis if '暂停练习' in basis else '')
    for n, score in enumerate([8,8,8,8,8,11,10],14):
        if f'p36-q{n}' in reviews: reviews[f'p36-q{n}']['score']=score
    for n, score in enumerate([8,8,7,10,8,8,12],14):
        if f'p34-q{n}' in reviews: reviews[f'p34-q{n}']['score']=score
    base = json.loads((ROOT / 'data/exams.json').read_text())
    items = {i['id']:i for i in base['items']}
    papers = []; report = []; unfinished = []; seen = {}
    for spec in manifest['papers']:
        source = ROOT / spec['sourceFile']
        raw = fetch(spec['sourceUrl'], source) if allow_fetch else source.read_bytes()
        soup = BeautifulSoup(raw, 'html.parser')
        title = soup.title.get_text().removesuffix('-在线组卷')
        assert all(s in title for s in ('深圳','八年级','数学')), title
        paper = dict(spec, collection='shenzhen-grade8-2024-2026', title=title, sha256=hashlib.sha256(raw).hexdigest(), questions=[], totalScore=spec.get('totalScore',0),
                     totalScoreStatus='source' if spec.get('totalScore') else 'unknown', sourceKind='public-web-transcription',
                     provenanceNote='第三方公开转录；未取得学校盖章或扫描原卷，年份依试卷标题与学期推定。')
        media = {}; report.append('\n## ' + spec['id'] + ' ' + title)
        print(spec['id'],title,flush=True)
        for index, li in enumerate(soup.select('li.QuestionView'),1):
            number = index
            content = li.select_one('.question-block > .q-mc')
            original_number=re.match(r'\s*(\d+)\.',content.get_text(' ',strip=True))
            assert original_number and int(original_number[1])==number,(spec['id'],number)
            section = li.find_previous('strong', class_='do-q-tit').get_text(' ',strip=True).replace('&nbsp;',' ')
            kind = '选择题' if '选择题' in section else '填空题' if '填空题' in section else '解答题'
            detail = li.select_one('a[href*="/question/detail-"]')
            cleaned = clean(content, spec['id'], media, allow_fetch)
            qid = f'{spec["id"]}-q{number}'
            text = plain(cleaned)
            record = reviews.get(qid)
            score_match = re.search('每小题(\\d+)分', section)
            score = int(score_match[1]) if score_match else None
            if record and 'score' in record: score = record['score']
            q = dict(id=qid,paperId=spec['id'],number=number,type=kind,section=section,
                stemHtml=str(cleaned),stemText=text,answerHtml='<p>公开来源未提供完整答案，待补充核验；本题暂不自动判分。</p>',
                answerText='',answerStatus='unavailable',sourceTags='',tagPresent=False,missing=False,score=score,
                scoreStatus='source' if score is not None else 'unknown',
                sourceUrl=spec['sourceUrl'],sourceQuestionUrl='https://www.chujuan.cn'+detail['href'] if detail else spec['sourceUrl'],
                sourceOriginTags=[a.get_text(strip=True) for a in content.select('a.ques-origin')],
                knowledgeIds=[],topicIds=[],mapping=[],mappingStatus='pending')
            if record:
                ids = record['ids']
                assert ids and len(ids)==len(set(ids)),qid
                for target in ids: assert target in items,(qid,target)
                q.update(knowledgeIds=[k for k in ids if items[k]['scope']=='knowledge'],topicIds=[k for k in ids if items[k]['scope']=='topic'],
                    primaryId=ids[0],chapterId='c:'+str(items[ids[0]]['chapter']),mappingStatus='reviewed',
                    mapping=[dict(target=k,evidence=record['basis'],basis='逐题阅读题干、公式与配图后标注',note='主考点在前；综合题列相关考点') for k in ids],
                    reviewNote=record['basis'],sourceTags='；'.join(items[k]['title'] for k in ids),
                    missing=bool(record.get('missing')),contentNote=record.get('contentNote',''))
            else: unfinished.append(qid)
            canonical=re.sub(r'^\d+\s*[.．、]\s*','',text)
            for image_path in re.findall(r'\[配图 ([^\]]+)\]',canonical):
                canonical=canonical.replace(image_path,hashlib.sha256((ROOT/image_path).read_bytes()).hexdigest())
            fingerprint=hashlib.sha256(re.sub(r'\s+','',canonical).encode()).hexdigest()
            q['contentHash']=fingerprint
            if fingerprint in seen: q['duplicateOf']=seen[fingerprint]
            else: seen[fingerprint]=qid
            paper['questions'].append(q)
            report.append(f'\n{qid} [{kind}] {text}\n')
        assert len(paper['questions'])==spec['questionCount'],(spec['id'],len(paper['questions']))
        paper['mediaSources'] = media
        papers.append(paper)
    (ROOT / 'data/shenzhen-extraction-review.txt').write_text('\n'.join(report))
    if unfinished:
        print('Extracted; awaiting review:',len(unfinished)); return
    data = dict(version=1,collection='shenzhen-grade8-2024-2026',asOf='2026-12-01',papers=papers,items=[],chapters=[],
                summary=dict(paperCount=len(papers),questionCount=sum(len(p['questions']) for p in papers)))
    (ROOT / 'data/exams-shenzhen-grade8.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(data['summary'])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--fetch',action='store_true')
    build(parser.parse_args().fetch)
