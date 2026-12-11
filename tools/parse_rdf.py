import tarfile, re, json, sys
out=[]
rx=lambda p,s: re.findall(p,s,re.S)
with tarfile.open(sys.argv[1],'r:bz2') as t:
    for m in t:
        if not m.name.endswith('.rdf'): continue
        s=t.extractfile(m).read().decode('utf-8','replace')
        mid=re.search(r'<pgterms:ebook rdf:about="ebooks/(\d+)"',s)
        if not mid: continue
        typ=re.search(r'<dcterms:type>.*?<rdf:value>([^<]+)</rdf:value>',s,re.S)
        title=re.search(r'<dcterms:title>(.*?)</dcterms:title>',s,re.S)
        dl=re.search(r'<pgterms:downloads[^>]*>(\d+)<',s)
        langs=rx(r'<dcterms:language>.*?<rdf:value[^>]*>([^<]+)</rdf:value>',s)
        authors=[]
        for a in rx(r'<dcterms:creator>(.*?)</dcterms:creator>',s):
            n=re.search(r'<pgterms:name>(.*?)</pgterms:name>',a,re.S)
            b=re.search(r'<pgterms:birthdate[^>]*>(-?\d+)<',a); d=re.search(r'<pgterms:deathdate[^>]*>(-?\d+)<',a)
            authors.append({'name':n.group(1) if n else '', 'birth':int(b.group(1)) if b else None,'death':int(d.group(1)) if d else None})
        roles=rx(r'<marcrel:(trl|edt|ill|aui|com)>(.*?)</marcrel:\1>',s)
        contrib=[]
        for r,a in roles:
            n=re.search(r'<pgterms:name>(.*?)</pgterms:name>',a,re.S); d=re.search(r'<pgterms:deathdate[^>]*>(-?\d+)<',a)
            contrib.append({'role':r,'name':n.group(1) if n else '','death':int(d.group(1)) if d else None})
        files=rx(r'<pgterms:file rdf:about="([^"]+)">',s)
        subj=rx(r'<dcterms:subject>.*?<rdf:value>([^<]+)</rdf:value>',s)
        shelves=rx(r'<pgterms:bookshelf>.*?<rdf:value>([^<]+)</rdf:value>',s)
        issued=re.search(r'<dcterms:issued[^>]*>([^<]+)<',s)
        rights=re.search(r'<dcterms:rights>(.*?)</dcterms:rights>',s,re.S)
        out.append({'id':int(mid.group(1)),'type':typ.group(1) if typ else '','title':title.group(1).strip() if title else '','downloads':int(dl.group(1)) if dl else 0,
          'langs':langs,'authors':authors,'contrib':contrib,'files':files,'subjects':subj,'shelves':shelves,'issued':issued.group(1) if issued else '','rights':rights.group(1).strip() if rights else ''})
json.dump(out,open(sys.argv[2],'w'))
print(len(out))
