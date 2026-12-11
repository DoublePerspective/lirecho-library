"""Build a static OPDS 1.2 (Atom) catalog for the Lirecho Library. Base URL is the public address of /library/."""
import json, os, html, datetime, sys
BASE=sys.argv[1].rstrip('/') if len(sys.argv)>1 else 'https://doubleperspective.com/library'
SRC='/home/claude/library'; OUT=f'{SRC}/site/library'; PER=50
NAMES={'en':'English','fr':'Français','de':'Deutsch','es':'Español','it':'Italiano','pt':'Português','nl':'Nederlands','pl':'Polski','ru':'Русский','ja':'日本語','zh':'中文','ko':'한국어','tr':'Türkçe','id':'Bahasa Indonesia','vi':'Tiếng Việt'}
NOW=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
NAV='application/atom+xml;profile=opds-catalog;kind=navigation'; ACQ='application/atom+xml;profile=opds-catalog;kind=acquisition'
e=lambda s: html.escape(s or '',quote=True)
def author_name(n):  # "Austen, Jane" -> "Jane Austen"
    n=n.split('(')[0].strip()
    if ', ' in n and n.count(',')==1: last,first=n.split(', '); return f'{first} {last}'
    return n
def head(fid,title,kind,selfurl,up=True):
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/terms/" xmlns:opds="http://opds-spec.org/2010/catalog">\n'
      f'<id>{fid}</id><title>{e(title)}</title><updated>{NOW}</updated><author><name>Lirecho Library</name><uri>https://doubleperspective.com</uri></author>\n'
      f'<link rel="self" href="{selfurl}" type="{kind}"/><link rel="start" href="{BASE}/opds/root.xml" type="{NAV}"/>\n')
def entry(b):
    pid=b['id']; t=b['title'].split('\n')[0].split('\r')[0].replace('&#13;','').strip()
    authors=''.join(f'<author><name>{e(author_name(a["name"]))}</name></author>' for a in b['authors'])
    subj=[s for s in b['subjects'] if '--' not in s][:4]
    cats=''.join(f'<category term="{e(s)}" label="{e(s)}"/>' for s in subj)
    cover=f'<link rel="http://opds-spec.org/image" href="{BASE}/books/{pid}.jpg" type="image/jpeg"/><link rel="http://opds-spec.org/image/thumbnail" href="{BASE}/books/{pid}.jpg" type="image/jpeg"/>' if os.path.exists(f'{SRC}/books/{pid}.jpg') else ''
    summ=e('; '.join(subj))
    return (f'<entry><id>urn:lirecho:lib:{pid}</id><title>{e(t)}</title>{authors}<updated>{NOW}</updated><dc:language>{b["langs"][0]}</dc:language>{cats}'
            f'<summary>{summ}</summary>{cover}<link rel="http://opds-spec.org/acquisition/open-access" href="{BASE}/books/{pid}.epub" type="application/epub+zip"/></entry>\n')
def write_list(name,title,books):
    pages=[books[i:i+PER] for i in range(0,len(books),PER)] or [[]]
    for i,pg in enumerate(pages):
        fn=f'{name}-{i+1}.xml'; s=head(f'urn:lirecho:lib:{name}:{i+1}',title,ACQ,f'{BASE}/opds/{fn}')
        if i+1<len(pages): s+=f'<link rel="next" href="{BASE}/opds/{name}-{i+2}.xml" type="{ACQ}"/>\n'
        s+=''.join(entry(b) for b in pg)+'</feed>\n'
        open(f'{OUT}/opds/{fn}','w').write(s)
    return f'{BASE}/opds/{name}-1.xml'
os.makedirs(f'{OUT}/opds',exist_ok=True)
sel=[b for b in json.load(open(f'{SRC}/selection.json')) if os.path.exists(f'{SRC}/books/{b["id"]}.epub')]
navs=[('popular','Most popular',sel)]
for code,name in NAMES.items():
    bl=[b for b in sel if b['langs'][0]==code]
    if bl: navs.append((f'lang-{code}',name,bl))
root=head('urn:lirecho:lib:root','Lirecho Library',NAV,f'{BASE}/opds/root.xml')
for key,title,bl in navs:
    href=write_list(key,title,bl)
    root+=f'<entry><id>urn:lirecho:lib:nav:{key}</id><title>{e(title)}</title><updated>{NOW}</updated><content type="text">{len(bl)} books</content><link rel="subsection" href="{href}" type="{ACQ}"/></entry>\n'
open(f'{OUT}/opds/root.xml','w').write(root+'</feed>\n')
print('books in catalog',len(sel),'feeds',len(os.listdir(f'{OUT}/opds')))
