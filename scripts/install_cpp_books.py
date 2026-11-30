"""Install user-supplied CCF PDFs outside Git, with catalog hash verification."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--source',type=Path,default=Path.home()/'Downloads/CCF')
parser.add_argument('--destination',type=Path,default=ROOT/'var/books/cpp')
args=parser.parse_args()
books=json.loads((ROOT/'mathsite/data/cpp-books.json').read_text())
args.destination.mkdir(parents=True,exist_ok=True)
for book in books:
    candidates=[args.source/book['file'],*args.source.glob('*'+book['name']+'篇*.pdf')]
    source=next((p for p in candidates if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==book['sha256']),None)
    if source is None:raise SystemExit('Missing or mismatched '+book['name']+' textbook')
    target=args.destination/book['file']
    if source.resolve()!=target.resolve():shutil.copyfile(source,target)
    target.chmod(0o600)
    print('Verified and installed:',book['file'])
