"""Acquire the tested edition, preserving bytes and using HTTPS verification."""
from urllib.request import urlopen
from hybrid_retrieval import URL, ROOT
import re
import hashlib
MIRROR='https://raw.githubusercontent.com/GITenberg/The-Merchant-of-Venice_1515/master/1515.txt'

def valid(data):
    text=data.decode('utf-8-sig')
    return 'MERCHANT OF VENICE' in text.upper() and bool(re.search(r'^\s*ACT\s+(?:I|1)\.?\s*$',text,re.M|re.I)) and bool(re.search(r'^\s*ACT\s+(?:V|5)\.?\s*$',text,re.M|re.I))

def main():
    path=ROOT/'data'/'merchant_of_venice.txt'
    if path.exists() and valid(path.read_bytes()):
        print('Using local source:',path); return
    for url in (MIRROR,URL):
        try:
            with urlopen(url,timeout=60) as response: data=response.read(5_000_001)
            if len(data)>5_000_000 or not valid(data): raise ValueError('Unexpected source content')
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data); print(path,hashlib.sha256(data).hexdigest()); return
        except Exception as exc: print(f'{url}: {exc}')
    raise RuntimeError('Source unavailable; install the original text manually.')
if __name__=='__main__': main()
