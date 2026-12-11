"""Clean replacement covers for the Lirecho Library: title and author only, no outside marks."""
import io, hashlib, os, textwrap
from PIL import Image, ImageDraw, ImageFont
W, H = 600, 900
PALETTE = ['#2F4A3F', '#5E2A2A', '#24344D', '#4A3550', '#3A4148', '#5A4632', '#2E4B52']
CREAM, BRASS = '#EFE7D6', '#C9A066'
FONT_DIRS = ['/usr/share/fonts/truetype/noto', '/usr/share/fonts/opentype/noto']
def _font(names, size):
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()
def _is_cjk(s): return any('぀' <= ch <= '鿿' or '가' <= ch <= '힯' for ch in s)
def _fonts(text, size, italic=False):
    if _is_cjk(text): return _font(['NotoSerifCJK-Regular.ttc'], size)
    return _font(['NotoSerif-Italic.ttf'] if italic else ['NotoSerif-Regular.ttf'], size)
def _wrap(draw, text, font, maxw):
    if _is_cjk(text):
        lines, cur = [], ''
        for ch in text:
            if draw.textlength(cur + ch, font=font) > maxw: lines.append(cur); cur = ch
            else: cur += ch
        return lines + ([cur] if cur else [])
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=font) > maxw and cur: lines.append(cur); cur = w
        else: cur = t
    return lines + ([cur] if cur else [])
def make_cover(title, author, fmt='JPEG'):
    title = title.split(':')[0].split(';')[0].strip() or title
    bg = PALETTE[int(hashlib.md5(title.encode()).hexdigest(), 16) % len(PALETTE)]
    im = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(im)
    d.rectangle([30, 30, W - 31, H - 31], outline=BRASS, width=2)
    d.rectangle([40, 40, W - 41, H - 41], outline=BRASS, width=1)
    maxw = W - 140
    for size in (64, 56, 50, 44, 38, 34, 30):
        f = _fonts(title, size); lines = _wrap(d, title, f, maxw)
        if len(lines) <= 5: break
    lh = int(size * 1.25)
    fa = _fonts(author or 'a', 30, italic=True); alines = _wrap(d, author, fa, maxw)[:2] if author else []
    total = lh * len(lines) + 56 + 40 * len(alines)
    y = 420 - total // 2
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=CREAM, anchor='ma'); y += lh
    y += 26
    d.line([(W / 2 - 50, y), (W / 2 - 8, y)], fill=BRASS, width=2); d.line([(W / 2 + 8, y), (W / 2 + 50, y)], fill=BRASS, width=2)
    d.ellipse([W / 2 - 4, y - 4, W / 2 + 4, y + 4], fill=BRASS)
    y += 30
    for ln in alines:
        d.text((W / 2, y), ln, font=fa, fill=CREAM, anchor='ma'); y += 40
    fl = _font(['NotoSerif-Regular.ttf'], 17)
    label = 'L I R E C H O   L I B R A R Y'
    d.text((W / 2, H - 88), label, font=fl, fill=BRASS, anchor='ma')
    out = io.BytesIO(); im.save(out, fmt, quality=88) if fmt == 'JPEG' else im.save(out, fmt); return out.getvalue()
if __name__ == '__main__':
    samples = [("The problem of Cell 13", "Jacques Futrelle"), ("Frankenstein; or, The modern Prometheus", "Mary Wollstonecraft Shelley"),
               ("Romeo and Juliet", "William Shakespeare"), ("The Expedition of Humphry Clinker", "T. Smollett"),
               ("Война и мир", "Лев Толстой"), ("紅樓夢", "曹雪芹")]
    tiles = [Image.open(io.BytesIO(make_cover(t, a))).resize((300, 450)) for t, a in samples]
    sheet = Image.new('RGB', (300 * 6, 450), 'white')
    for i, t in enumerate(tiles): sheet.paste(t, (i * 300, 0))
    sheet.save('/tmp/cover_samples.png'); print('ok')
