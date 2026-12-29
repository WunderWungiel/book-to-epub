"""Turn an EPUB or a text-layer PDF into raw paragraph blocks.
Usage: python3 -I extract.py SOURCE OUT.jsonl"""
import html, posixpath, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lxml import etree
from lxml import html as LH
from blocks import Block, save

BLOCKISH = {'p', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'td', 'section',
            'article', 'ul', 'ol', 'table', 'tr', 'tbody', 'body', 'dd', 'dt', 'dl', 'pre', 'header', 'footer', 'aside'}

def tidy(t):
    t = t.replace('\u00ad', '').replace('\u200b', '')
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'<i>( ?)</i>', r'\1', t)
    t = re.sub(r'</i>( ?)<i>', r'\1', t)
    t = re.sub(r'<i> ', ' <i>', t); t = re.sub(r' </i>', '</i> ', t)
    return re.sub(r' {2,}', ' ', t).strip()

def _walk(el, out, italic=False):
    """Append text to out[-1]; start a new entry at every block boundary."""
    if not isinstance(el.tag, str): return
    tag = el.tag.split('}')[-1].lower()
    if tag in ('script', 'style', 'head', 'svg'): return
    block = tag in BLOCKISH
    if block: out.append('')
    if tag == 'hr': out += ['* * *', '']
    if tag == 'br': out[-1] += ' '
    it = italic or tag in ('i', 'em') or 'font-style:italic' in (el.get('style') or '').replace(' ', '')
    put = lambda s, i: (f'<i>{html.escape(s, quote=False)}</i>' if i and s.strip() else html.escape(s, quote=False)) if s else ''
    out[-1] += put(el.text, it)
    for c in el:
        _walk(c, out, it)
        out[-1] += put(c.tail, it)
    if block: out.append('')

def from_epub(path):
    with zipfile.ZipFile(path) as z:
        P = etree.XMLParser(resolve_entities=False, no_network=True)
        opf = etree.fromstring(z.read('META-INF/container.xml'), P).xpath('//*[local-name()="rootfile"]/@full-path')[0]
        o = etree.fromstring(z.read(opf), P)
        href = {i.get('id'): unquote(i.get('href')) for i in o.xpath('//*[local-name()="item"]')}
        for r in o.xpath('//*[local-name()="itemref"]/@idref'):
            name = posixpath.normpath(posixpath.join(posixpath.dirname(opf), href[r]))
            root = LH.document_fromstring(z.read(name), parser=LH.HTMLParser(encoding='utf-8', no_network=True))
            out = ['']
            _walk(root.find('body') if root.find('body') is not None else root, out)
            n = 0
            for t in map(tidy, out):
                if t:
                    n += 1; yield t, f'{posixpath.basename(name)}#{n}'

def pdf_lines(path):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['pdftohtml', '-xml', '-i', '-q', str(path), f'{d}/o'], check=True, stdout=subprocess.DEVNULL)
        root = etree.parse(f'{d}/o.xml', etree.XMLParser(recover=True, resolve_entities=False, no_network=True, huge_tree=True)).getroot()
    for page in root.iter('page'):
        rows = []
        for t in page.iter('text'):
            raw = ''.join(t.itertext())
            if not raw.strip(): continue
            out = ['']; _walk(t, out)
            top, left, w = (int(t.get(k)) for k in ('top', 'left', 'width'))
            bold = ''.join(''.join(b.itertext()) for b in t.iter('b')).strip() == raw.strip()
            if rows and abs(rows[-1]['top'] - top) <= 5 and left >= rows[-1]['left']:
                r = rows[-1]; gap = left - r['left'] - r['width']
                r['text'] += (' ' if gap > 2 else '') + ''.join(out); r['width'] = left + w - r['left']; r['bold'] &= bold
            else:
                rows.append(dict(text=''.join(out), left=left, width=w, bold=bold, top=top, page=int(page.get('number'))))
        yield from rows

def paragraphs_from_lines(lines):
    """A paragraph starts at an indent, a leading dash, or after a short line.
    Consecutive centred bold lines form one heading."""
    from collections import Counter
    lines = list(lines)
    if not lines: return []
    margin = Counter(l['left'] for l in lines).most_common(1)[0][0]
    right = Counter(l['left'] + l['width'] for l in lines).most_common(1)[0][0]
    out, prev = [], None
    for l in lines:
        centred = l['left'] > margin + 60
        if prev is None: new = True
        else:
            pc = prev['left'] > margin + 60
            if centred or pc: new = not (centred and pc and l['bold'] and prev['bold'])
            else:
                new = (l['text'][:1].isspace() or l['left'] > margin + 5 or l['bold'] != prev['bold']
                       or bool(re.match(r'\s*[-–—]\s', l['text']))
                       or prev['left'] + prev['width'] < right - (right - margin) * .15)
        if new: out.append([l['text'], f"p{l['page']}"])
        else: out[-1][0] += ' ' + l['text']
        prev = l
    return [(tidy(t), s) for t, s in out if tidy(t)]

def extract(path):
    pairs = from_epub(path) if str(path).lower().endswith('.epub') else paragraphs_from_lines(pdf_lines(path))
    return [Block(f'b{n:05d}', 'para', t, s) for n, (t, s) in enumerate(pairs, 1)]

if __name__ == '__main__':
    bs = extract(sys.argv[1]); save(sys.argv[2], bs); print(len(bs), 'blocks')
