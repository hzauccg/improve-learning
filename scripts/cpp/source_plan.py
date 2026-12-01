"""Local-only preview of proposed source material; never makes network requests."""
import hashlib,json,sys,os,subprocess,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mathsite.cpp_content import BOOKS
from page_map import printed_page
from textbook_source import intro_sources, basic_sources

def sources():
    for book in BOOKS:
        cache=ROOT/'var/cpp-course/source-text';cache.mkdir(parents=True,exist_ok=True)
        text_path=cache/(book['id']+'.txt')
        if not text_path.exists():
            folder=Path(os.environ.get('CPP_SOURCE_DIR',str(Path.home()/'Downloads/CCF')))
            source=next(folder.glob('*'+book['name']+'篇*.pdf'),None)
            if source is None:source=ROOT/'var/books/cpp'/book['file']
            if hashlib.sha256(source.read_bytes()).hexdigest()!=book['sha256']:raise ValueError('Textbook checksum mismatch')
            subprocess.run(['pdftotext','-layout',str(source),str(text_path)],check=True)
        pages=text_path.read_text().split('\f')
        complete_intro={s['id']:s for s in (intro_sources(book,pages) if book['id']=='intro' else basic_sources(book,pages) if book['id']=='basic' else [])}
        for ch in book['chapters']:
            for i,s in enumerate(ch['sections']):
                section_id=ch['id']+'-s'+str(i+1).zfill(2)
                if section_id in complete_intro:
                    yield complete_intro[section_id]
                    continue
                end=max(s['page']+1,ch['sections'][i+1]['page'] if i+1<len(ch['sections']) else ch['end_page']+1)
                selected=[(p,t) for p,t in enumerate(pages,1) if printed_page(book['id'],p) is not None and s['page']<=printed_page(book['id'],p)<end]
                text='\n'.join(t for _,t in selected)[:28000]
                if ch['id']=='intro-01':
                    # This chapter's section boundaries share pages with the next
                    # section. Include the complete preceding exercise block.
                    full='\n'.join(pages[8:23])
                    starts=[re.search(pattern,full).start() for pattern in (r'\n\s*1\s*\.\s*2\s+整数算术运算',r'\n\s*1\s*\.\s*3\s+实数算术运算',r'\n附录 A')]
                    if i==0:text=full[:starts[0]]+'\n'+full[starts[2]:]
                    elif i==1:text=full[starts[0]:starts[1]]
                    else:text=full[starts[1]:starts[2]]
                    selected=[(p,pages[p-1]) for p in ([9,10,11,12,19,20,21,22,23] if i==0 else list(range(12,17)) if i==1 else list(range(16,20)))]
                yield dict(id=ch['id']+'-s'+str(i+1).zfill(2),chapter=ch['id'],book=book['id'],number=s['id'],title=s['title'],page=s['page'],source_sha256=book['sha256'],excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),pdf_pages=[p for p,_ in selected],text=text)
if __name__=='__main__':
    rows=list(sources());out=ROOT/'var/cpp-course/source-transfer-preview.json'
    out.write_text(json.dumps(dict(destination='https://api.openai.com/v1/responses',model='gpt-5.4-mini',store=False,scope='Only supplied CCF textbook excerpts; no student data, accounts, database, or credentials in prompts',sections=[{k:v for k,v in r.items() if k!='text'}|{'characters':len(r['text'])} for r in rows],first_request_material=rows[0]),ensure_ascii=False,indent=2))
    print('Local preview:',out);print('Sections:',len(rows),'Total characters:',sum(len(r['text']) for r in rows))
