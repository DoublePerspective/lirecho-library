"""Download selected Gutenberg EPUBs from Gutenberg's own mirror (2 s apart), then strip every
Project Gutenberg reference, header and licence, leaving the public-domain text."""
import json, os, re, sys, time, zipfile, io, urllib.request
BASE='https://gutenberg.pglaf.org/cache/epub'
UA={'User-Agent':'LirechoLibraryBuilder/1.0 (doubleperspective.contact@gmail.com)'}
OUT='/home/claude/library/books'
def get(u):
    for t in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=180).read()
        except Exception as e:
            if '404' in str(e): return None
            time.sleep(10)
    return None
PG_RX=re.compile(r'project\s+gutenberg|gutenberg\.org|gutenberg\s+literary|pglaf', re.I)
def clean_xhtml(s):
    s=re.sub(r'<section[^>]*id="pg-(?:header|footer)"[^>]*>.*?</section>','',s,flags=re.S|re.I)
    s=re.sub(r'<div[^>]*id="pg-(?:header|footer)"[^>]*>.*?</div>\s*(?=<(?:/body|section|div|h|p))','',s,flags=re.S|re.I)
    s=re.sub(r'<(p|div|span|pre)[^>]*>(?:(?!</\1>).)*?(?:\*\*\*\s*(?:START|END) OF (?:THE|THIS) PROJECT GUTENBERG).*?</\1>','',s,flags=re.S|re.I)
    return s
def clean_opf(s):
    s=re.sub(r'<dc:publisher>.*?</dc:publisher>','<dc:publisher>Lirecho Library</dc:publisher>',s,flags=re.S)
    s=re.sub(r'<dc:rights>.*?</dc:rights>','<dc:rights>Public domain</dc:rights>',s,flags=re.S)
    s=re.sub(r'<dc:source>.*?</dc:source>','',s,flags=re.S)
    s=re.sub(r'(<dc:identifier[^>]*>)\s*https?://www\.gutenberg\.org/ebooks/(\d+)\s*(</dc:identifier>)',r'\1urn:lirecho:lib:\2\3',s)
    s=re.sub(r'<meta[^>]*(?:gutenberg|pglaf)[^>]*/>','',s,flags=re.I)
    return s
def size(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA,method='HEAD'),timeout=60)
        return int(r.headers.get('Content-Length') or 0)
    except Exception: return -1
MAX_IMG=5_000_000
def process(pid):
    dst=f'{OUT}/{pid}.epub'
    if os.path.exists(dst): return 'have'
    img=f'{BASE}/{pid}/pg{pid}-images-3.epub'
    n=size(img)
    raw=get(img) if 0<n<=MAX_IMG else None
    if raw is None: raw=get(f'{BASE}/{pid}/pg{pid}-3.epub') if size(f'{BASE}/{pid}/pg{pid}-3.epub')>0 else get(f'{BASE}/{pid}/pg{pid}.epub')
    if not raw: return 'missing'
    zin=zipfile.ZipFile(io.BytesIO(raw)); buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as zout:
        names=zin.namelist()
        if 'mimetype' in names: zout.writestr(zipfile.ZipInfo('mimetype'),zin.read('mimetype'),compress_type=zipfile.ZIP_STORED)
        for n in names:
            if n=='mimetype': continue
            d=zin.read(n)
            if n.endswith(('.xhtml','.html','.htm')):
                d=clean_xhtml(d.decode('utf-8','replace')).encode('utf-8')
            elif n.endswith('.opf'):
                d=clean_opf(d.decode('utf-8','replace')).encode('utf-8')
            elif n.endswith(('.ncx','nav.xhtml')):
                d=re.sub(r'<navPoint[^>]*>\s*<navLabel>\s*<text>[^<]*(?:Gutenberg|LICENSE|License)[^<]*</text>.*?</navPoint>','',d.decode('utf-8','replace'),flags=re.S).encode('utf-8')
            zout.writestr(n,d,compress_type=zipfile.ZIP_DEFLATED)
    open(dst,'wb').write(buf.getvalue())
    cov=get(f'{BASE}/{pid}/pg{pid}.cover.medium.jpg')
    if cov: open(f'{OUT}/{pid}.jpg','wb').write(cov)
    return 'ok'
if __name__=='__main__':
    sel=json.load(open('/home/claude/library/selection.json'))
    ids=[s['id'] for s in sel][int(sys.argv[1]) if len(sys.argv)>1 else 0:][:int(sys.argv[2]) if len(sys.argv)>2 else None]
    for i,pid in enumerate(ids):
        r=process(pid); print(i,pid,r,flush=True)
        if r!='have': time.sleep(2)
