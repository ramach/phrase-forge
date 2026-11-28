"""Explicit one-time download of the public-domain Gutenberg edition."""
from urllib.request import urlopen
from pathlib import Path
from hybrid_retrieval import URL, ROOT
if __name__=='__main__':
    with urlopen(URL,timeout=60) as response:
        data=response.read(5_000_000)
    text=data.decode('utf-8-sig')
    if 'MERCHANT OF VENICE' not in text.upper() or 'PROJECT GUTENBERG' not in text.upper():
        raise ValueError('Unexpected source content')
    path=ROOT/'data'/'merchant_of_venice.txt'; path.write_text(text,encoding='utf-8'); print(path)
