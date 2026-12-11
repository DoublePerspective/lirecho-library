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
    im=im.resize((im.width*3, im.height*3))
    with tempfile.NamedTemporaryFile(suffix='.png') as t:
        im.save(t.name)
        txt=subprocess.run(['tesseract',t.name,'-','--psm','11'],capture_output=True,text=True).stdout
    return bool(MARK.search(txt))
def person(n):
    n=n.split('(')[0].strip().rstrip(',')
    if n.count(', ')==1:
        last,first=n.split(', '); return f'{first} {last}'
    return n
def fix_epub_covers(epub, title, author):
    z=zipfile.ZipFile(io.BytesIO(epub)); names=z.namelist(); replaced=[]
    opf=next((n for n in names if n.endswith('.opf')),None); targets=set()
    if opf:
        o=z.read(opf).decode('utf-8','replace'); base=posixpath.dirname(opf)
        cid=re.search(r'<meta[^>]*name="cover"[^>]*content="([^"]+)"',o)
        for m in re.finditer(r'<item [^>]*>',o):
            it=m.group(0); href=re.search(r'href="([^"]+)"',it); iid=re.search(r'id="([^"]+)"',it)
            if not href: continue
            if 'cover-image' in it or (cid and iid and iid.group(1)==cid.group(1)) or ('image/' in it and re.search(r'cover|title',href.group(1),re.I)):
                targets.add(posixpath.normpath(posixpath.join(base,href.group(1))))
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as zo:
        for n in names:
            d=z.read(n)
            if n in targets and re.search(r'\.(jpe?g|png)$',n,re.I) and has_mark(d):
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
def main():
    os.makedirs(f'{OUT}/books',exist_ok=True); os.makedirs(f'{OUT}/covers',exist_ok=True)
    sel=json.load(open('selection.json')); manifest={}
    for i,b in enumerate(sel):
        pid=b['id']; rec={'id':pid}
        img=f'{MIRROR}/{pid}/pg{pid}-images-3.epub'; n=size(img)
        raw=get(img) if 0<n<=MAX_IMG else None
        rec['edition']='illustrated' if raw else 'text'
        if raw is None: raw=get(f'{MIRROR}/{pid}/pg{pid}.epub')
        time.sleep(2)
        if raw is None: rec['held']='not found on mirror'; manifest[pid]=rec; print(i,pid,'missing',flush=True); continue
        out,bad=clean(raw,pid)
        if out is None: rec['held']=f'Gutenberg reference left in {bad}'; manifest[pid]=rec; print(i,pid,'held',bad,flush=True); continue
        lost=words(zipfile.ZipFile(io.BytesIO(raw)))-words(zipfile.ZipFile(io.BytesIO(out)))
        rec['removed_words']=lost
        if lost>MAX_EXTRA_LOSS: rec['held']=f'{lost} words removed (check by hand)'; manifest[pid]=rec; print(i,pid,'held loss',lost,flush=True); continue
        auth=', '.join(person(a['name']) for a in b['authors'][:2])
        out,rep=fix_epub_covers(out,b['title'],auth)
        if rep: rec['epub_cover_replaced']=rep
        zz=zipfile.ZipFile(io.BytesIO(out))
        pics=[x for x in zz.namelist() if re.search(r'\.(jpe?g|png|gif)$',x,re.I) and x not in rep and not re.search(r'cover',x,re.I)]
        marked=[x for x in pics[:10] if len(zz.read(x))>3000 and has_mark(zz.read(x))]
        if marked: rec['held']=f'outside mark in illustration {marked[0]}'; manifest[pid]=rec; print(i,pid,'held mark',flush=True); continue
        open(f'{OUT}/books/{pid}.epub','wb').write(out); rec['bytes']=len(out)
        cov=get(f'{MIRROR}/{pid}/pg{pid}.cover.medium.jpg'); time.sleep(2)
        if not cov or has_mark(cov): cov=make_cover(b['title'],auth); rec['cover_replaced']=True
        open(f'{OUT}/covers/{pid}.jpg','wb').write(cov); rec['cover']=True
        manifest[pid]=rec; print(i,pid,'ok',rec['edition'],len(out),flush=True)
    json.dump(manifest,open(f'{OUT}/manifest.json','w'),indent=1)
    ok=[r for r in manifest.values() if 'held' not in r]; held=[r for r in manifest.values() if 'held' in r]
    tot=sum(r['bytes'] for r in ok)+sum(os.path.getsize(f'{OUT}/covers/{f}') for f in os.listdir(f'{OUT}/covers'))
    summary=f"## Lirecho Library build\n\n- Books published: {len(ok)} of {len(sel)}\n- Covers replaced (had outside marks or none): {sum(1 for r in ok if r.get('cover_replaced'))}\n- Covers replaced inside EPUBs: {sum(1 for r in ok if r.get('epub_cover_replaced'))}\n- Total size: {tot/1e6:.0f} MB\n- Held back: {len(held)}\n\n"+''.join(f"- {r['id']}: {r['held']}\n" for r in held)
    print(summary)
    if os.environ.get('GITHUB_STEP_SUMMARY'): open(os.environ['GITHUB_STEP_SUMMARY'],'a').write(summary)

if __name__=='__main__':
    main()
