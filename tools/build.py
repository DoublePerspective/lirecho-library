"""Build the Lirecho Library: download each selected book from Project Gutenberg's own mirror
(2 s apart, as Gutenberg asks), remove every Gutenberg reference, check nothing else was cut,
then write the OPDS catalog. Output in out/."""
import io, json, os, sys, time, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from clean_epub import clean
from covers import make_cover
import re, subprocess, tempfile, posixpath
from PIL import Image
MARK=re.compile(r'gutenb|guten\s*berg|pglaf', re.I)
def has_mark(img_bytes):
    try: im=Image.open(io.BytesIO(img_bytes)).convert('L')
    except Exception: return False
    f=min(3.0, 3600/max(im.width,im.height))  # small images are enlarged 3x for OCR; big ones capped at 3600 px
    if f!=1: im=im.resize((max(1,int(im.width*f)), max(1,int(im.height*f))))
    with tempfile.NamedTemporaryFile(suffix='.png') as t:
        im.save(t.name)
        try: txt=subprocess.run(['tesseract',t.name,'-','--psm','11'],capture_output=True,text=True,timeout=180).stdout
        except subprocess.TimeoutExpired: return True  # can't check it: treat as marked (cover replaced / book held)
    return bool(MARK.search(txt))
def person(n):
    n=n.split('(')[0].strip().rstrip(',')
    if n.count(', ')==1:
        last,first=n.split(', '); return f'{first} {last}'
    return n
def fix_epub_covers(epub, title, author):
    z=zipfile.ZipFile(io.BytesIO(epub)); names=z.namelist(); replaced=[]
    opf=next((n for n in names if n.endswith('.opf')),None); targets=set(); covers=set()
    if opf:
        o=z.read(opf).decode('utf-8','replace'); base=posixpath.dirname(opf)
        cid=re.search(r'<meta[^>]*name="cover"[^>]*content="([^"]+)"',o)
        for m in re.finditer(r'<item [^>]*>',o):
            it=m.group(0); href=re.search(r'href="([^"]+)"',it); iid=re.search(r'id="([^"]+)"',it)
            if not href: continue
            path=posixpath.normpath(posixpath.join(base,href.group(1)))
            if 'cover-image' in it or (cid and iid and iid.group(1)==cid.group(1)) or ('image/' in it and re.search(r'cover',href.group(1),re.I)):
                covers.add(path)
            elif 'image/' in it and re.search(r'title',href.group(1),re.I):
                targets.add(path)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as zo:
        for n in names:
            d=z.read(n)
            # every cover is replaced with a Lirecho cover (OCR can miss small source marks); title-page art only if marked
            if re.search(r'\.(jpe?g|png)$',n,re.I) and (n in covers or (n in targets and has_mark(d))):
                d=make_cover(title,author,'PNG' if n.lower().endswith('.png') else 'JPEG'); replaced.append(n)
            zo.writestr(zipfile.ZipInfo('mimetype') if n=='mimetype' else n, d, compress_type=zipfile.ZIP_STORED if n=='mimetype' else zipfile.ZIP_DEFLATED)
    return out.getvalue(), replaced
from lxml import html as H
MIRROR='https://gutenberg.pglaf.org/cache/epub'
UA={'User-Agent':'LirechoLibraryBuilder/1.0 (doubleperspective.contact@gmail.com)'}
MAX_IMG=5_000_000; MAX_EXTRA_LOSS=6000
OUT='out'
def req(u,method='GET'):
    for t in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA,method=method),timeout=180)
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(10*(t+1))
        except Exception: time.sleep(10*(t+1))
    return None
def get(u):
    r=req(u); return r.read() if r else None
def size(u):
    r=req(u,'HEAD'); return int(r.headers.get('Content-Length') or 0) if r else -1
def words(z):
    n=0
    for f in z.namelist():
        if f.endswith(('.xhtml','.html','.htm')) and 'toc' not in f:
            try: n+=len(H.fromstring(z.read(f)).text_content().split())
            except Exception: pass
    return n
def fetch():
    """Stage 1: download every selected book and cover from Gutenberg's mirror, one at a time, 2 s apart."""
    os.makedirs('raw',exist_ok=True); sel=json.load(open('selection.json')); info={}
    for i,b in enumerate(sel):
        pid=b['id']; rec={}
        img=f'{MIRROR}/{pid}/pg{pid}-images-3.epub'; n=size(img)
        raw=get(img) if 0<n<=MAX_IMG else None
        rec['edition']='illustrated' if raw else 'text'
        if raw is None: raw=get(f'{MIRROR}/{pid}/pg{pid}.epub')
        time.sleep(2)
        if raw is None: rec['held']='not found on mirror'; info[pid]=rec; print(i,pid,'missing',flush=True); continue
        open(f'raw/{pid}.epub','wb').write(raw)
        cov=get(f'{MIRROR}/{pid}/pg{pid}.cover.medium.jpg'); time.sleep(2)
        if cov: open(f'raw/{pid}.jpg','wb').write(cov)
        info[pid]=rec; print(i,pid,'fetched',rec['edition'],len(raw),flush=True)
    json.dump(info,open('raw/fetch.json','w'))
def process(shard, shards):
    """Stage 2: clean, check and cover-fix one share of the books."""
    os.makedirs(f'{OUT}/books',exist_ok=True); os.makedirs(f'{OUT}/covers',exist_ok=True)
    sel=json.load(open('selection.json'))[shard::shards]; fetched={int(k):v for k,v in json.load(open('raw/fetch.json')).items()}
    manifest={}
    for i,b in enumerate(sel):
        pid=b['id']; rec={'id':pid, **fetched.get(pid,{'held':'not fetched'})}
        if 'held' in rec or not os.path.exists(f'raw/{pid}.epub'): rec.setdefault('held','not fetched'); manifest[pid]=rec; continue
        raw=open(f'raw/{pid}.epub','rb').read()
        out,bad=clean(raw,pid)
        if out is None: rec['held']=f'source notice left in {bad}'; manifest[pid]=rec; print(i,pid,'held',bad,flush=True); continue
        lost=words(zipfile.ZipFile(io.BytesIO(raw)))-words(zipfile.ZipFile(io.BytesIO(out)))
        rec['removed_words']=lost
        if lost>MAX_EXTRA_LOSS: rec['held']=f'{lost} words removed (check by hand)'; manifest[pid]=rec; print(i,pid,'held loss',lost,flush=True); continue
        auth=', '.join(person(a['name']) for a in b['authors'][:2])
        out,rep=fix_epub_covers(out,b['title'],auth)
        if rep: rec['epub_cover_replaced']=rep
        zz=zipfile.ZipFile(io.BytesIO(out))
        pics=[x for x in zz.namelist() if re.search(r'\.(jpe?g|png|gif)$',x,re.I) and x not in rep and not re.search(r'cover',x,re.I)]
        marked=[x for x in pics[:8] if len(zz.read(x))>20000 and has_mark(zz.read(x))]
        if marked: rec['held']=f'outside mark in illustration {marked[0]}'; manifest[pid]=rec; print(i,pid,'held mark',flush=True); continue
        open(f'{OUT}/books/{pid}.epub','wb').write(out); rec['bytes']=len(out)
        cov=open(f'raw/{pid}.jpg','rb').read() if os.path.exists(f'raw/{pid}.jpg') else None
        cov=make_cover(b['title'],auth); rec['cover_replaced']=True  # always our own cover
        open(f'{OUT}/covers/{pid}.jpg','wb').write(cov); rec['cover']=True
        manifest[pid]=rec; print(i,pid,'ok',len(out),flush=True)
    json.dump(manifest,open(f'{OUT}/manifest-{shard}.json','w'))
def merge():
    """Stage 3: combine the shares and write the summary."""
    manifest={}
    for f in sorted(os.listdir(OUT)):
        if f.startswith('manifest-'): manifest.update(json.load(open(f'{OUT}/{f}')))
    json.dump(manifest,open(f'{OUT}/manifest.json','w'),indent=1)
    sel=json.load(open('selection.json'))
    ok=[r for r in manifest.values() if 'held' not in r]; held=[r for r in manifest.values() if 'held' in r]
    tot=sum(r['bytes'] for r in ok)+sum(os.path.getsize(f'{OUT}/covers/{f}') for f in os.listdir(f'{OUT}/covers'))
    summary=(f"## Lirecho Library build\n\n- Books published: {len(ok)} of {len(sel)}\n"
             f"- Covers replaced (outside marks or none): {sum(1 for r in ok if r.get('cover_replaced'))}\n"
             f"- Covers replaced inside EPUBs: {sum(1 for r in ok if r.get('epub_cover_replaced'))}\n"
             f"- Total size: {tot/1e6:.0f} MB\n- Held back: {len(held)}\n\n"+''.join(f"- {r['id']}: {r['held']}\n" for r in held))
    print(summary); open(f'{OUT}/summary.md','w').write(summary)
    if os.environ.get('GITHUB_STEP_SUMMARY'): open(os.environ['GITHUB_STEP_SUMMARY'],'a').write(summary)
if __name__=='__main__':
    cmd=sys.argv[1] if len(sys.argv)>1 else ''
    if cmd=='fetch': fetch()
    elif cmd=='process': process(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd=='merge': merge()
    else: sys.exit('usage: build.py fetch | process <shard> <shards> | merge')
