"""Prove that the EPUB holds exactly the source text plus the logged edits.
Usage: python3 -I verify.py SOURCE.jsonl BOOK.epub LEDGER.jsonl... [--epubcheck 'java -jar epubcheck.jar']"""
import re, shlex, subprocess, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lxml import etree
from blocks import load
from edits import apply, load_edits

X = '{http://www.w3.org/1999/xhtml}'

def _inner(el):
    """Text of an element back in block notation."""
    import html
    out = html.escape(el.text or '', quote=False)
    for c in el:
        tag = c.tag.replace(X, '')
        if tag == 'i': out += f'<i>{_inner(c)}</i>'
        elif tag == 'a' and c.get('class') == 'ref': out += '{{note:%s}}' % c.get('href')[3:]
        else: out += _inner(c)
        out += html.escape(c.tail or '', quote=False)
    return out

def verify(source, ledger, epub):
    want = [b for b in apply(source, ledger) if b.type != 'junk']; got, order, problems = {}, [], []
    known = {b.id for b in want}
    body = [b.id for b in want if b.type in ('chapter', 'para', 'break')]
    body_ids = set(body)
    notes = {b.id for b in want if b.type == 'note'}
    chapter_ids = body_ids | notes
    with zipfile.ZipFile(epub) as z:
        opf = etree.fromstring(z.read('OEBPS/content.opf')); ns = {'o': 'http://www.idpf.org/2007/opf'}
        href = {i.get('id'): i.get('href') for i in opf.iterfind('.//o:item', ns)}
        for r in opf.iterfind('.//o:itemref', ns):
            f = href[r.get('idref')]; root = etree.fromstring(z.read('OEBPS/' + f)); ids = {e.get('id') for e in root.iter() if e.get('id')}
            for a in root.iter(X + 'a'):
                h = a.get('href')
                if h.startswith('#') and h[1:] not in ids: problems.append(f'{f}: broken link {h}')
            if re.fullmatch(r'ch[0-9]+[.]xhtml', f):
                # Account for every visible text node outside a logged block.
                for text in root.find(X + 'body').xpath('.//text()[normalize-space()]'):
                    el = text.getparent()
                    if text.is_tail: el = el.getparent()
                    if any(a.get('id') in chapter_ids for a in [el, *el.iterancestors()]): continue
                    if (el.tag == X + 'a' and (el.get('href') or '').startswith('#r-')
                            and el.get('href')[3:] in notes and re.fullmatch(r'[0-9]+[.]', text)): continue
                    problems.append(f'{f}: unlogged chapter text: {text[:80]}')
            for p in root.iter(X + 'p', X + 'h1', X + 'span'):
                if re.fullmatch(r'b\d+[sx]*', p.get('id') or ''):
                    if p.get('id') in got: problems.append(f'{f}: duplicate block {p.get("id")}')
                    got[p.get('id')] = _inner(p); order.append(p.get('id'))
    refs = {i for b in want for i in re.findall(r'\{\{note:(\w+)\}\}', b.text)}
    norm = lambda s: re.sub(r'\s+', '', s)
    for b in want:
        if b.type == 'note' and b.id not in refs: problems.append(f'{b.id}: note that nothing refers to, so it is not in the book: {b.text[:60]}'); continue
        if b.id not in got: problems.append(f'{b.id}: missing from the EPUB: {b.text[:80]}'); continue
        same = got[b.id] == '***' if b.type == 'break' else (norm(got[b.id]) == norm(b.text) if b.type == 'chapter' else got[b.id] == b.text)
        if not same: problems.append(f'{b.id}: differs: {b.text[:80]!r} / {got[b.id][:80]!r}')
    problems += [f'{i}: in the EPUB but not in the source' for i in got if i not in known]
    seen = [i for i in order if i in body_ids]
    if seen != body and not problems: problems.append('paragraphs are out of order')
    return problems

if __name__ == '__main__':
    a = sys.argv[1:]; check = None
    if '--epubcheck' in a: i = a.index('--epubcheck'); check = a[i + 1]; a = a[:i] + a[i + 2:]
    p = verify(load(a[0]), load_edits(*a[2:]), a[1])
    print('\n'.join(p) or 'text: identical to source + logged edits'); code = bool(p)
    if check: code |= bool(subprocess.run([*shlex.split(check), a[1]]).returncode)
    sys.exit(code)
