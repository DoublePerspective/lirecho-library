"""Remove every Project Gutenberg reference from a Gutenberg EPUB. Returns cleaned bytes, or None if any
reference survives (such a book is left out rather than published)."""
import io, re, zipfile, posixpath
from lxml import etree
RX=re.compile(r'gutenberg|pglaf', re.I)
XHTML_NS='http://www.w3.org/1999/xhtml'
def _local(t): return t.split('}')[-1] if isinstance(t,str) else ''
LIC_START=re.compile(r'<(?:div|p|section|pre)[^>]*>\s*Updated editions will replace the previous one|<(?:div|p)[^>]*id="project-gutenberg-license"|<(?:p|div|pre)[^>]*>\s*\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG', re.I)
def _balanced_end(s, start, tag):
    depth=0; i=start
    rx=re.compile(r'<(/?)%s\b[^>]*?(/?)>'%tag, re.I)
    for m in rx.finditer(s, start):
        if m.group(2): continue
        depth+= -1 if m.group(1) else 1
        if depth==0: return m.end()
    return len(s)
def clean_doc(data):
    s=data.decode('utf-8','replace')
    t=re.search(r'<title>(.*?)</title>',s,re.S)
    if t and RX.search(t.group(1)): s=s.replace(t.group(0),'<title></title>')
    s=re.sub(r'<header[^>]*id="pg-header"[^>]*>.*?</header>','',s,flags=re.S)
    s=re.sub(r'<section[^>]*id="pg-header"[^>]*>.*?</section>','',s,flags=re.S)
    for pid_ in ('pg-header','pg-footer','pg-machine-header','pg-start-separator','pg-end-separator'):
        m=re.search(r'<div[^>]*id="%s"[^>]*>'%pid_,s)
        if m: s=s[:m.start()]+s[_balanced_end(s,m.start(),'div'):]
    s=re.sub(r'<footer[^>]*id="pg-footer"[^>]*>.*?(?:</footer>|(?=</body>))','',s,flags=re.S)
    s=re.sub(r'<section[^>]*id="pg-footer"[^>]*>.*?(?:</section>|(?=</body>))','',s,flags=re.S)
    m=LIC_START.search(s)
    if m:
        e=s.find('</body>',m.start())
        if e>0: s=s[:m.start()]+s[e:]
    s=re.sub(r'<p[^>]*>\s*\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG.*?</p>','',s,flags=re.S|re.I)
    s=re.sub(r'<meta [^>]*(?:gutenberg|pglaf)[^>]*/?>','',s,flags=re.I)
    s=re.sub(r'<link [^>]*href="[^"]*gutenberg[^"]*"[^>]*/?>','',s,flags=re.I)
    s=re.sub(r'<a [^>]*href="[^"]*(?:gutenberg|pglaf)[^"]*"[^>]*>(.*?)</a>',r'\1',s,flags=re.I|re.S)
    # a mention inside ordinary prose (editors' notes): remove just that sentence
    for _ in range(20):
        m=RX.search(s)
        if not m: break
        a=m.start()
        lt=s.rfind('<',0,a); gt=s.rfind('>',0,a)
        if lt>gt: break   # inside a tag: leave to the block rule below
        st=max(s.rfind('. ',0,a)+2 if s.rfind('. ',0,a)>gt else gt+1, s.rfind('? ',0,a)+2 if s.rfind('? ',0,a)>gt else gt+1, s.rfind('! ',0,a)+2 if s.rfind('! ',0,a)>gt else gt+1)
        nxt=s.find('<',m.end()); nxt=len(s) if nxt<0 else nxt
        ends=[x for x in (s.find('. ',m.end()),s.find('.<',m.end()),s.find('? ',m.end()),s.find('! ',m.end())) if 0<=x<nxt]
        en=(min(ends)+1) if ends else nxt
        s=s[:st]+s[en:].lstrip(' ') if ends else s[:st]+s[en:]
    # any stray mention left: remove just the paragraph-level block around it (regex on the smallest p/div)
    for _ in range(3):
        m=RX.search(s)
        if not m: break
        st=max(s.rfind('<p',0,m.start()),s.rfind('<div',0,m.start()),s.rfind('<span',0,m.start()),s.rfind('<a ',0,m.start()))
        if st<0: break
        tag=re.match(r'<(\w+)',s[st:]).group(1)
        en=s.find('</%s>'%tag,m.end())
        if en<0 or en-st>4000: break
        s=s[:st]+s[en+len(tag)+3:]
    body=re.search(r'<body[^>]*>(.*)</body>',s,re.S)
    empty=bool(body) and not re.sub(r'<[^>]+>|\s|&nbsp;','',body.group(1)) and '<img' not in body.group(1)
    return s.encode('utf-8'), empty
def clean(raw, pid):
    zin=zipfile.ZipFile(io.BytesIO(raw)); names=zin.namelist()
    out={}; dropped=set()
    for n in names:
        d=zin.read(n)
        if n.lower().endswith(('.xhtml','.html','.htm')) and not n.endswith('toc.xhtml'):
            d,empty=clean_doc(d)
            if empty: dropped.add(posixpath.basename(n)); continue
        out[n]=d
    for n,d in list(out.items()):
        if n.endswith('.css'):
            s=d.decode('utf-8','replace')
            s=re.sub(r'/\*.*?\*/','',s,flags=re.S)
            s=re.sub(r'[^{}]*(?:gutenberg|pglaf)[^{}]*\{[^}]*\}','',s,flags=re.I)
            out[n]=s.encode('utf-8')
        elif n.endswith('.opf'):
            s=d.decode('utf-8','replace')
            for f in dropped:
                m=re.search(r'<item [^>]*href="[^"]*%s"[^>]*id="([^"]+)"[^>]*/>|<item [^>]*id="([^"]+)"[^>]*href="[^"]*%s"[^>]*/>'%(re.escape(f),re.escape(f)),s)
                if m:
                    iid=m.group(1) or m.group(2); s=s.replace(m.group(0),'')
                    s=re.sub(r'<itemref [^>]*idref="%s"[^>]*/>'%re.escape(iid),'',s)
                s=re.sub(r'<reference [^>]*href="[^"]*%s[^"]*"[^>]*/>'%re.escape(f),'',s)
            s=re.sub(r'<dc:identifier([^>]*)>[^<]*gutenberg[^<]*</dc:identifier>',r'<dc:identifier\1>urn:lirecho:lib:%d</dc:identifier>'%pid,s,flags=re.I)
            s=re.sub(r'<dc:publisher>.*?</dc:publisher>','<dc:publisher>Lirecho Library</dc:publisher>',s,flags=re.S)
            s=re.sub(r'<dc:rights>.*?</dc:rights>','<dc:rights>Public domain</dc:rights>',s,flags=re.S)
            s=re.sub(r'<dc:source[^>]*>.*?</dc:source>','',s,flags=re.S)
            s=re.sub(r'<dc:contributor[^>]*>[^<]*(?:gutenberg|ebookmaker)[^<]*</dc:contributor>','',s,flags=re.I)
            s=re.sub(r'<meta [^>]*(?:gutenberg|pglaf)[^>]*/>','',s,flags=re.I)
            s=re.sub(r'<meta [^>]*>[^<]*(?:gutenberg|pglaf)[^<]*</meta>','',s,flags=re.I)
            out[n]=s.encode('utf-8')
        elif n.endswith('.ncx') or n.endswith('toc.xhtml'):
            s=d.decode('utf-8','replace')
            s=re.sub(r'(<meta name="dtb:uid" content=")[^"]*(")',r'\g<1>urn:lirecho:lib:%d\2'%pid,s)
            s=re.sub(r'<meta [^>]*(?:gutenberg|pglaf)[^>]*/>','',s,flags=re.I)
            for f in dropped:
                s=re.sub(r'<navPoint[^>]*>(?:(?!</?navPoint).)*?%s.*?</navPoint>'%re.escape(f),'',s,flags=re.S)
                s=re.sub(r'<li[^>]*>\s*<a [^>]*href="%s[^"]*"[^>]*>.*?</a>\s*</li>'%re.escape(f),'',s,flags=re.S)
            s=re.sub(r'<navPoint[^>]*>(?:(?!</?navPoint).)*?(?:GUTENBERG|Gutenberg).*?</navPoint>','',s,flags=re.S)
            s=re.sub(r'<li[^>]*>\s*<a [^>]*>[^<]*(?:GUTENBERG|Gutenberg)[^<]*</a>\s*</li>','',s,flags=re.S)
            out[n]=s.encode('utf-8')
    # final check
    for n,d in out.items():
        if n.endswith(('.xhtml','.html','.htm','.opf','.ncx','.css')) and RX.search(d.decode('utf-8','replace')):
            return None, n
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        if 'mimetype' in out: z.writestr(zipfile.ZipInfo('mimetype'),out.pop('mimetype'),compress_type=zipfile.ZIP_STORED)
        for n,d in out.items(): z.writestr(n,d,compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue(), None
