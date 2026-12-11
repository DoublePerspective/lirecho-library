"""Build the Lirecho Library: download each selected book from Project Gutenberg's own mirror
(2 s apart, as Gutenberg asks), remove every Gutenberg reference, check nothing else was cut,
then write the OPDS catalog. Output in out/."""
import io, json, os, sys, time, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from clean_epub import clean
from lxml import html as H
MIRROR='https://gutenberg.pglaf.org/cache/epub'
UA={'User-Agent':'LirechoLibraryBuilder/1.0 (doubleperspective.contact@gmail.com)'}
MAX_IMG=5_000_000; MAX_EXTRA_LOSS=6000
OUT='out'; os.makedirs(f'{OUT}/books',exist_ok=True); os.makedirs(f'{OUT}/covers',exist_ok=True)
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
    open(f'{OUT}/books/{pid}.epub','wb').write(out); rec['bytes']=len(out)
    cov=get(f'{MIRROR}/{pid}/pg{pid}.cover.medium.jpg'); time.sleep(2)
    if cov: open(f'{OUT}/covers/{pid}.jpg','wb').write(cov); rec['cover']=True
    manifest[pid]=rec; print(i,pid,'ok',rec['edition'],len(out),flush=True)
json.dump(manifest,open(f'{OUT}/manifest.json','w'),indent=1)
ok=[r for r in manifest.values() if 'held' not in r]; held=[r for r in manifest.values() if 'held' in r]
tot=sum(r['bytes'] for r in ok)+sum(os.path.getsize(f'{OUT}/covers/{f}') for f in os.listdir(f'{OUT}/covers'))
summary=f"## Lirecho Library build\n\n- Books published: {len(ok)} of {len(sel)}\n- Total size: {tot/1e6:.0f} MB\n- Held back: {len(held)}\n\n"+''.join(f"- {r['id']}: {r['held']}\n" for r in held)
print(summary)
if os.environ.get('GITHUB_STEP_SUMMARY'): open(os.environ['GITHUB_STEP_SUMMARY'],'a').write(summary)
