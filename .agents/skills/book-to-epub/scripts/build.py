"""Build an EPUB 3 (with an NCX for older readers) from finished blocks.
Usage: python3 -I build.py BOOK.jsonl META.json COVER.jpg|- OUT.epub   (- when there is no cover)

META.json maps field -> {"value", "source", optional "label"}. Every field needs a source.
Known: title, subtitle, author, language, publisher, series, series_index, description.
"imprint" is a list of such entries, printed on the copyright page in order as "label: value".
"plates" is a list of {"file", "alt", "source"} full-page pictures placed after the title page."""
import html, json, re, sys, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import load, plain

CSS = Path(__file__).resolve().parent.parent / 'assets' / 'book.css'
WORDS = {'pl': dict(contents='Spis treści', dedication='Dedykacja', cover='Okładka', title='Strona tytułowa', imprint='Strona redakcyjna', series='W serii', begin='Początek', notes='Przypisy'),
         'en': dict(contents='Contents', dedication='Dedication', cover='Cover', title='Title page', imprint='Copyright page', series='Series', begin='Start', notes='Notes')}
esc = lambda s: html.escape(str(s), quote=True)

class MetaError(ValueError): pass

def check_meta(meta):
    entries = [(k, v) for k, v in meta.items() if isinstance(v, dict)]
    entries += [(f'{k}[{i}]', v) for k in ('imprint', 'plates') for i, v in enumerate(meta.get(k, []))]
    bad = [k for k, v in entries if not v.get('source')]
    if bad: raise MetaError('no source given for: ' + ', '.join(bad))
    for k in ('title', 'language'):
        if k not in meta: raise MetaError(f'missing: {k}')

    if not re.fullmatch(r'[A-Za-z]{1,8}(?:-[A-Za-z0-9]{1,8})*', meta['language']['value']):
        raise MetaError('expected a language tag such as pl or en-GB')

def page(title, body, lang, cls='', kind=''):
    k = f' epub:type="{kind}"' if kind else ''; c = f' class="{cls}"' if cls else ''
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}">\n'
            f'<head><title>{esc(title)}</title><link rel="stylesheet" type="text/css" href="book.css"/></head>\n<body{c}{k}>\n{body}\n</body>\n</html>\n')

def chapters(blocks):
    """[(heading block or None, [blocks])] without junk and front matter."""
    out = []
    for b in blocks:
        if b.type in ('junk', 'front', 'dedication'): continue
        if b.type == 'chapter' or not out: out.append((b if b.type == 'chapter' else None, []))
        if b.type != 'chapter': out[-1][1].append(b)
    return out

def chapter_html(head, body, fname):
    refs = {i: n for n, i in enumerate(re.findall(r'\{\{note:(\w+)\}\}', ''.join(b.text for b in body)), 1)}
    link = lambda t: re.sub(r'\{\{note:(\w+)\}\}', lambda m: f'<a class="ref" epub:type="noteref" role="doc-noteref" id="r-{m[1]}" href="#n-{m[1]}">{refs[m[1]]}</a>', t)
    out = []
    if head:
        m = re.match(r'(\d+\.) ?(.+)', head.text)
        inner = f'<span class="num">{m[1]}</span> {m[2]}' if m else head.text
        out.append(f'<h1 id="{head.id}">{inner}</h1>')
    first = True
    for b in body:
        if b.type == 'note': continue
        if b.type == 'break': out.append(f'<p class="break" id="{b.id}">***</p>'); first = True; continue
        out.append(f'<p{" class=" + chr(34) + "first" + chr(34) if first else ""} id="{b.id}">{link(b.text)}</p>'); first = False
    notes = [b for b in body if b.type == 'note' and b.id in refs]
    if notes:
        out.append('<section class="notes" epub:type="footnotes" role="doc-endnotes">')
        for b in sorted(notes, key=lambda b: refs[b.id]):
            out.append(f'<aside epub:type="footnote" role="doc-footnote" id="n-{b.id}"><p><a href="#r-{b.id}">{refs[b.id]}.</a> <span id="{b.id}">{b.text}</span></p></aside>')
        out.append('</section>')
    return '\n'.join(out)

def build(blocks, meta, cover, out):
    check_meta(meta)
    from PIL import Image
    val = lambda k: meta[k]['value'] if k in meta else None
    lang = val('language'); W = WORDS.get(lang.split('-')[0].lower(), WORDS['en'])
    full = val('title') + (' ' + val('subtitle') if val('subtitle') else '')
    author = val('author') or ''
    uid = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, f"{author}/{full}"))
    files, spine, nav = {}, [], []
    def add(name, body, label=None, in_nav=True, **k):
        files[name] = page(label or full, body, lang, **k); spine.append(name)
        if label and in_nav: nav.append((name, label))
    images = {}
    if cover:
        images = {'images/cover' + Path(cover).suffix.lower().replace('.jpeg', '.jpg'): Path(cover)}
        with Image.open(cover) as im: size = im.size
        add('cover.xhtml', f'<div class="cover"><img src="{next(iter(images))}" alt="{esc(W["cover"])}: {esc(full)}" width="{size[0]}" height="{size[1]}"/></div>', W['cover'], cls='cover', kind='cover')
    tp = [f'<p class="title">{esc(val("title"))}</p>']
    if author: tp.insert(0, f'<p class="author">{esc(author)}</p>')
    if val('subtitle'): tp.append(f'<p class="subtitle">{esc(val("subtitle"))}</p>')
    if val('publisher'): tp.append(f'<p class="publisher">{esc(val("publisher"))}</p>')
    add('title.xhtml', '<section class="titlepage" epub:type="titlepage">' + '\n'.join(tp) + '</section>', W['title'])
    for n, pl in enumerate(meta.get('plates', []), 1):
        name = f'images/plate{n}{Path(pl["file"]).suffix.lower()}'; images[name] = Path(pl['file'])
        add(f'plate{n}.xhtml', f'<div class="plate"><img src="{name}" alt="{esc(pl["alt"])}"/></div>', cls='plate')
    front = [b for b in blocks if b.type == 'front']
    if front:
        add('series.xhtml', '<section class="series">' + '\n'.join(f'<p id="{b.id}">{b.text}</p>' for b in front) + '</section>', W['series'], in_nav=False)
    rows = [meta['isbn']] if 'isbn' in meta else []
    byline = esc(author) + '<br/>' if author else ''
    imprint = [f'<p>{byline}<i>{esc(full)}</i></p>']
    imprint += [f'<p>{esc(r["label"]) + ": " if r.get("label") else ""}{esc(r["value"])}</p>' for r in [*meta.get('imprint', []), *rows]]
    add('copyright.xhtml', '<section class="imprint" epub:type="copyright-page">' + '\n'.join(imprint) + '</section>', W['imprint'], in_nav=False)
    ded = [b for b in blocks if b.type == 'dedication']
    if ded: add('dedication.xhtml', '<section class="dedication" epub:type="dedication">' + '\n'.join(f'<p id="{b.id}">{b.text}</p>' for b in ded) + '</section>', W['dedication'], in_nav=False)
    spine.append('nav.xhtml')
    start = None
    for n, (h, body) in enumerate(chapters(blocks), 1):
        name = f'ch{n:02d}.xhtml'; label = plain(h.text) if h else full
        add(name, chapter_html(h, body, name), label, kind='bodymatter'); start = start or name
    toc = [x for x in nav if x[0].startswith('ch')]
    li = '\n'.join(f'<li><a href="{f}">{esc(t)}</a></li>' for f, t in toc)
    marks = ''.join(f'<li><a epub:type="{k}" href="{f}">{esc(t)}</a></li>' for k, f, t in ([('cover', 'cover.xhtml', W['cover'])] if cover else []) + [('toc', 'nav.xhtml', W['contents']), ('bodymatter', start, W['begin'])])
    files['nav.xhtml'] = page(W['contents'], f'<nav epub:type="toc" id="toc"><h1>{W["contents"]}</h1>\n<ol>\n{li}\n</ol></nav>\n<nav epub:type="landmarks" hidden="hidden"><ol>{marks}</ol></nav>', lang)
    points = '\n'.join(f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{esc(t)}</text></navLabel><content src="{f}"/></navPoint>' for i, (f, t) in enumerate(toc, 1))
    files['toc.ncx'] = (f'<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="{lang}"><head><meta name="dtb:uid" content="{uid}"/></head>'
                        f'<docTitle><text>{esc(full)}</text></docTitle><navMap>\n{points}\n</navMap></ncx>')
    mime = {'.jpg': 'image/jpeg', '.png': 'image/png', '.jpeg': 'image/jpeg'}
    md = [f'<dc:identifier id="uid">{uid}</dc:identifier>', f'<dc:title>{esc(full)}</dc:title>',
          f'<dc:language>{lang}</dc:language>', f'<meta property="dcterms:modified">{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}</meta>'] + (['<meta name="cover" content="cover-img"/>'] if cover else [])
    if author:
        parts = author.split()
        md.append(f'<dc:creator id="aut">{esc(author)}</dc:creator><meta refines="#aut" property="role" scheme="marc:relators">aut</meta><meta refines="#aut" property="file-as">{esc(parts[-1] + ", " + " ".join(parts[:-1]) if len(parts) > 1 else parts[0])}</meta>')
    if val('publisher'): md.append(f'<dc:publisher>{esc(val("publisher"))}</dc:publisher>')
    if val('description'): md.append(f'<dc:description>{esc(val("description"))}</dc:description>')
    if 'isbn' in meta: md.append(f'<dc:source>ISBN {esc(val("isbn"))}</dc:source>')
    if val('series'):
        md.append(f'<meta property="belongs-to-collection" id="ser">{esc(val("series"))}</meta><meta refines="#ser" property="collection-type">series</meta>')
        md.append(f'<meta name="calibre:series" content="{esc(val("series"))}"/>')
        if val('series_index'): md.append(f'<meta refines="#ser" property="group-position">{esc(val("series_index"))}</meta><meta name="calibre:series_index" content="{esc(val("series_index"))}"/>')
    man = [f'<item id="{f.replace(".", "-")}" href="{f}" media-type="application/xhtml+xml"{" properties=" + chr(34) + "nav" + chr(34) if f == "nav.xhtml" else ""}/>' for f in files if f.endswith('.xhtml')]
    man += ['<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>', '<item id="css" href="book.css" media-type="text/css"/>']
    for i, n in enumerate(images): man.append(f'<item id="{"cover-img" if cover and not i else "img%d" % i}" href="{n}" media-type="{mime[Path(n).suffix]}"{" properties=" + chr(34) + "cover-image" + chr(34) if cover and not i else ""}/>')
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="%s">\n<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n%s\n</metadata>\n<manifest>\n%s\n</manifest>\n<spine toc="ncx">\n%s\n</spine>\n</package>\n'
           % (lang, '\n'.join(md), '\n'.join(man), '\n'.join(f'<itemref idref="{f.replace(".", "-")}"/>' for f in spine)))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype', 'application/epub+zip', zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr('OEBPS/content.opf', opf); z.writestr('OEBPS/book.css', CSS.read_text(encoding='utf-8'))
        for n, t in files.items(): z.writestr('OEBPS/' + n, t)
        for n, p in images.items(): z.writestr('OEBPS/' + n, p.read_bytes(), zipfile.ZIP_STORED)

if __name__ == '__main__':
    build(load(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')), None if sys.argv[3] == '-' else sys.argv[3], sys.argv[4]); print(sys.argv[4])
