"""Static OPDS 1.2 (Atom) catalog for the Lirecho Library.
usage: build_opds.py <books release tag> <covers release tag> [catalog base URL]"""
import json, os, html, datetime, sys, re
TAG, CTAG = sys.argv[1], sys.argv[2]
BASE = (sys.argv[3] if len(sys.argv) > 3 else 'https://doubleperspective.com/library/opds').rstrip('/')
REL = 'https://github.com/DoublePerspective/lirecho-library/releases/download'
OUT = 'out/opds'; PER = 50
NAMES = {'en':'English','fr':'Français','de':'Deutsch','es':'Español','it':'Italiano','pt':'Português','nl':'Nederlands',
         'pl':'Polski','ru':'Русский','ja':'日本語','zh':'中文','ko':'한국어','tr':'Türkçe','id':'Bahasa Indonesia','vi':'Tiếng Việt'}
NOW = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
NAV = 'application/atom+xml;profile=opds-catalog;kind=navigation'
ACQ = 'application/atom+xml;profile=opds-catalog;kind=acquisition'
e = lambda s: html.escape(s or '', quote=True)
def person(n):
    n = n.split('(')[0].strip().rstrip(',')
    if n.count(', ') == 1:
        last, first = n.split(', '); return f'{first} {last}'
    return n
def head(fid, title, kind, self_href):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" '
            'xmlns:dc="http://purl.org/dc/terms/" xmlns:opds="http://opds-spec.org/2010/catalog">\n'
            f'<id>{fid}</id><title>{e(title)}</title><updated>{NOW}</updated>'
            '<author><name>Lirecho Library</name><uri>https://doubleperspective.com</uri></author>\n'
            f'<link rel="self" href="{self_href}" type="{kind}"/><link rel="start" href="{BASE}/root.xml" type="{NAV}"/>\n')
def entry(b, m):
    pid = b['id']
    authors = ''.join(f'<author><name>{e(person(a["name"]))}</name></author>' for a in b['authors'])
    subj = [s for s in b['subjects'] if '--' not in s and not re.fullmatch(r'[A-Z]{1,3}', s)][:4]
    cats = ''.join(f'<category term="{e(s)}" label="{e(s)}"/>' for s in subj)
    cover = (f'<link rel="http://opds-spec.org/image" href="{REL}/{CTAG}/{pid}.jpg" type="image/jpeg"/>'
             f'<link rel="http://opds-spec.org/image/thumbnail" href="{REL}/{CTAG}/{pid}.jpg" type="image/jpeg"/>') if m.get('cover') else ''
    return (f'<entry><id>urn:lirecho:lib:{pid}</id><title>{e(b["title"])}</title>{authors}<updated>{NOW}</updated>'
            f'<dc:language>{b["lang"]}</dc:language>{cats}<summary>{e("; ".join(subj))}</summary>{cover}'
            f'<link rel="http://opds-spec.org/acquisition/open-access" href="{REL}/{TAG}/{pid}.epub" type="application/epub+zip" length="{m["bytes"]}"/></entry>\n')
def write_list(name, title, books, man):
    pages = [books[i:i + PER] for i in range(0, len(books), PER)]
    for i, pg in enumerate(pages):
        fn = f'{name}-{i + 1}.xml'
        s = head(f'urn:lirecho:lib:{name}:{i + 1}', title, ACQ, f'{BASE}/{fn}')
        if i + 1 < len(pages): s += f'<link rel="next" href="{BASE}/{name}-{i + 2}.xml" type="{ACQ}"/>\n'
        s += ''.join(entry(b, man[str(b['id'])]) for b in pg) + '</feed>\n'
        open(f'{OUT}/{fn}', 'w', encoding='utf-8').write(s)
    return f'{BASE}/{name}-1.xml'
os.makedirs(OUT, exist_ok=True)
man = {str(k): v for k, v in json.load(open('out/manifest.json')).items()}
books = [b for b in json.load(open('selection.json')) if 'held' not in man.get(str(b['id']), {'held': 1})]
navs = [('popular', 'Most popular', books)] + [(f'lang-{c}', n, [b for b in books if b['lang'] == c]) for c, n in NAMES.items()]
root = head('urn:lirecho:lib:root', 'Lirecho Library', NAV, f'{BASE}/root.xml')
for key, title, bl in navs:
    if not bl: continue
    href = write_list(key, title, bl, man)
    root += (f'<entry><id>urn:lirecho:lib:nav:{key}</id><title>{e(title)}</title><updated>{NOW}</updated>'
             f'<content type="text">{len(bl)} books</content><link rel="subsection" href="{href}" type="{ACQ}"/></entry>\n')
open(f'{OUT}/root.xml', 'w', encoding='utf-8').write(root + '</feed>\n')
print('catalog:', len(books), 'books,', len(os.listdir(OUT)), 'files')
