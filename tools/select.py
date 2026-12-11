import json, re, collections
M=json.load(open('raw/pg_meta.json'))
LANGS=['en','fr','de','es','it','pt','nl','pl','ru','ja','zh','ko','tr','id','vi']
def ok(b):
    if b['type']!='Text' or 'Public domain in the USA' not in b['rights']: return False
    if not b['authors']: return False
    people=b['authors']+b['contrib']
    for p in people:
        if p.get('death') is None or p['death']>1930: return False
    if not any(f.endswith('.epub3.images') or f.endswith('.epub.images') or 'epub' in f for f in b['files']): return False
    t=b['title'].lower()
    if any(k in t for k in ['index of the project gutenberg','widger','complete project gutenberg','the project gutenberg']): return False
    return True
cand=[b for b in M if ok(b) and b['langs'] and b['langs'][0] in LANGS]
# dedupe by normalized title + first author
def key(b): return (re.sub(r'[^a-z0-9]','',b['title'].lower().split('\n')[0])[:60], b['authors'][0]['name'])
best={}
for b in cand:
    k=key(b)
    if k not in best or b['downloads']>best[k]['downloads']: best[k]=b
cand=sorted(best.values(),key=lambda b:-b['downloads'])
by=collections.defaultdict(list)
for b in cand: by[b['langs'][0]].append(b)
print({l:len(by[l]) for l in LANGS})
quota={'en':650}
rest=[l for l in LANGS if l!='en']
for l in rest: quota[l]=30
pick=[]
for l in LANGS: pick+=by[l][:quota[l]]
print('picked',len(pick), collections.Counter(b['langs'][0] for b in pick))
print('en downloads range',by['en'][0]['downloads'],by['en'][649]['downloads'])
for b in pick[:25]: print(b['id'],b['downloads'],b['title'].split('\n')[0][:60],'|',b['authors'][0]['name'],b['authors'][0]['death'])
json.dump(pick,open('selection.json','w'))
