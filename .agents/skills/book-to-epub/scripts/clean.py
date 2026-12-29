"""Repair mechanical damage that needs no judgement; report everything else.
Usage: python3 -I clean.py SOURCE.jsonl LEDGER_OUT.jsonl REPORT_OUT.txt [WITNESS.jsonl]"""
import re, sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import load, plain
from edits import Edit, State, save_edits

LOW = 'a-ząćęłńóśźż'
HYPH = re.compile(r'\b[^\W_]+(?:-[^\W_]+)+\b')
CHAPTER = re.compile(r'(\d{1,2})\. ?\S')
MIN_PAGES = 4   # fewer numbers in a row than this may be a countdown in the story
MAX_STEP = 10   # OCR drops some page numbers
BACK = re.compile(r'\s*\[(?:wróć|powrót|back)\]$|\s*↩\ufe0e?$')   # link text left over from an e-book's notes
GLUED = re.compile(r'\b[^\W\d_]{4,}(\d{1,2})\b')
NOTE_REACH = 40 # a note belongs to a marker at most this many blocks back

def page_numbers(blocks):
    """The longest chain of lone numbers rising in small steps = the printed page numbers."""
    c = [(b.id, int(b.text)) for b in blocks if re.fullmatch(r'\d{1,4}', b.text)]
    best = []   # (chain length, previous index)
    for i, (_, n) in enumerate(c):
        best.append(max(((best[j][0] + 1, j) for j in range(i) if 0 < n - c[j][1] <= MAX_STEP), default=(1, None)))
    if not best: return set()
    i = max(range(len(best)), key=lambda k: best[k][0]); chain = set()
    while i is not None: chain.add(i); i = best[i][1]
    if len(chain) < MIN_PAGES:
        # Three consecutive pages need intervening prose to rule out a countdown.
        if len(chain) != 3: return set()
        positions = {b.id: i for i, b in enumerate(blocks)}
        first, middle, last = sorted(chain)
        for left, right in ((first, middle), (middle, last)):
            if c[right][1] != c[left][1] + 1: return set()
            between = blocks[positions[c[left][0]] + 1:positions[c[right][0]]]
            if not any(re.search(r'[^\W\d_]', b.text) for b in between): return set()
    # Only an exact adjacent duplicate can extend the chain.
    near = {i for i in range(len(c)) if i not in chain
            and any(j in chain and c[j][1] == c[i][1] for j in (i - 1, i + 1))}
    return {c[i][0] for i in chain | near}

def repeated_pages(blocks, pages):
    """Find pages that were scanned twice. Yields (kept ids, dropped ids, word differences)."""
    words = lambda bs: [w for b in bs for w in re.findall(r'\w+', plain(b.text))]
    noise = lambda b: not re.search(r'[^\W\d_]{3}', b.text)
    page, i = [], 0
    while i < len(blocks):
        if blocks[i].id not in pages: page.append(blocks[i]); i += 1; continue
        P = words(page); i += 1
        while len(P) >= 40:     # shorter pages are too easily alike
            start = i
            while start < len(blocks) and start < i + 3 and noise(blocks[start]) and blocks[start].id not in pages: start += 1
            best, S, k = (0, None), [], start
            while k < len(blocks) and blocks[k].id not in pages and len(S) < 1.25 * len(P):
                S += words([blocks[k]]); k += 1
                if len(S) > .8 * len(P):
                    m = SequenceMatcher(None, P, S, autojunk=False); best = max(best, (m.ratio(), k), key=lambda x: x[0])
            if best[0] < .8: break
            S = words(blocks[start:best[1]])
            diff = [f"{' '.join(P[a:b])} → {' '.join(S[c:d])}" for t, a, b, c, d in SequenceMatcher(None, P, S, autojunk=False).get_opcodes() if t != 'equal']
            yield page, blocks[i:best[1]], diff
            i = best[1]
            if i < len(blocks) and blocks[i].id in pages: i += 1
        page = []

def joinable(word, V):
    """True when the hyphen is a leftover line break; None when unsure."""
    parts = word.split('-')
    if re.search(r'\d', word) or any(len(p) > 1 and p.isupper() for p in parts) or any(p[:1].isupper() for p in parts[1:]): return False
    if len(parts[0]) == 1: return False
    joined = V[''.join(parts).lower()]; n = [V[p.lower()] for p in parts]
    if joined and min(n) <= 2:
        compound = len(parts[0]) >= 5 and parts[0][-1] == 'o' and n[1] >= 3
        return joined >= 5 if compound else True
    return False if min(n) >= 2 else None

def clean(blocks, witness=()):
    s, edits, report = State(blocks), [], []
    V = Counter(w for b in [*blocks, *witness] for w in re.findall(r'[^\W_]+', plain(b.text).lower()))
    wit = ' '.join(' '.join(re.findall(r'\w+', plain(b.text).lower())) + ' ¶' for b in witness)
    def do(op, id, old, new, why):
        e = Edit(op, id, old, new, why, 'clean'); s.apply(e); edits.append(e)
    def cur(id): return s.blocks[s.at[id]]
    ids = [b.id for b in blocks]

    styles = {b.text[0] for b in blocks if re.match(r'^[–—]\s', b.text)}
    dialogue = next(iter(styles)) if len(styles) == 1 else None
    pages = page_numbers(blocks)
    for id in sorted(pages): do('set_type', id, 'para', 'junk', 'page number')
    for kept, dropped, diff in repeated_pages(blocks, pages):
        for b in dropped: do('set_type', b.id, 'para', 'junk', 'page scanned twice')
        report.append(f'{kept[0].id}: this page was scanned twice (copy {dropped[0].id}-{dropped[-1].id} dropped); the copy differs: ' + (' | '.join(diff) or 'nowhere'))
    for id in ids:
        t = cur(id).text
        if cur(id).type != 'para': continue
        if re.fullmatch(r'[*\s]+', t) and t.count('*') >= 2: do('set_type', id, 'para', 'break', 'scene break')
        elif m := re.match(r'[*•■♦] ?(?=\w|„|\()', t):
            if len(t.split()) >= 3 and re.search(r'[^\W\d_]{3}', t):
                do('set_type', id, 'para', 'note', 'footnote'); do('replace', id, t, t[m.end():], 'footnote marker')

    # numbered notes at the end of a chapter ("1. Text [back]"), marked by a digit stuck to a word
    seen, numbered = 0, set()
    for k, id in enumerate(ids):
        b = cur(id)
        if b.type != 'para' or not BACK.search(b.text): continue
        m = re.match(r'(\d{1,3})\. ?', b.text); above = cur(ids[k - 1]) if k else None
        if m: n = m[1]; keep = b.text[m.end():]
        elif above and (h := re.fullmatch(r'(\d{1,3})\.', above.text)): n = h[1]; keep = b.text; do('set_type', above.id, 'para', 'junk', 'footnote number')
        else: report.append(f'{id}: note without a number: {b.text[:60]}'); continue
        numbered.add(id); do('set_type', id, 'para', 'note', 'footnote'); do('replace', id, b.text, BACK.sub('', keep), 'number and link text of the footnote')
        hit = [(i, x[0]) for i in ids[seen:k] if cur(i).type == 'para' for x in re.finditer(rf'(?:\b[^\W\d_]{{2,}}[”?!…]?|[^\W\d_][”?!…]+(?:</i>)?){n}\b', cur(i).text)]
        if len(hit) == 1 and cur(hit[0][0]).text.count(hit[0][1]) == 1: do('link_note', hit[0][0], hit[0][1], hit[0][1][:-len(n)] + '{{note:%s}}' % id, 'footnote link')
        else: report.append(f'{id}: note {n} has {len(hit)} possible markers: {keep[:60]}')
        if k + 2 < len(ids) and not any(BACK.search(cur(i).text) for i in ids[k + 1:k + 3]): seen = k
    for id in ids:
        if cur(id).type == 'para':
            for x in GLUED.finditer(cur(id).text): report.append(f'{id}: digit stuck to a word, perhaps a footnote marker: {x[0]}')

    # chapters: numbered headings that are not neighbours in a list
    vis = [b for b in s.result() if b.type != 'junk']; last = 0
    num = lambda k: int(m[1]) if 0 <= k < len(vis) and (m := CHAPTER.match(vis[k].text)) and len(vis[k].text) < 70 else None
    contents = next((b.id for b in vis if re.fullmatch(r'spis treści|contents|table of contents', b.text.lower())), None)
    for k, b in enumerate(vis):
        if b.id == contents and last: break
        n = num(k)
        if n and n == last + 1 and num(k + 1) != n + 1 and num(k - 1) != n - 1 or re.fullmatch(r'(?i)epilog|prolog', b.text) and not num(k - 1):
            do('set_type', b.id, 'para', 'chapter', 'chapter heading'); last = n or last
    if contents: report.append(f'{contents}: printed "{cur(contents).text}" starts here; decide whether it and what follows is junk')

    # footnote markers -> notes
    open_, lost = [], []; linked = {i for e in edits if e.op == 'link_note' for i in re.findall(r'note:(\w+)', e.new)} | numbered
    for b in s.result():
        if b.type == 'note' and b.id in linked: continue
        if b.type == 'note':
            while open_ and ids.index(b.id) - ids.index(open_[0]) > NOTE_REACH: lost.append(open_.pop(0))
            if open_: m = open_.pop(); do('link_note', m, '*', '{{note:%s}}' % b.id, 'footnote link')
            else: report.append(f'{b.id}: note without a marker: {b.text[:60]}')
        elif b.type == 'para' and re.search(r'\S\*|\*$', b.text) and len(b.text) > 3:
            if b.text.count('*') == 1: open_.append(b.id)
            else: report.append(f'{b.id}: several markers: {b.text[:80]}')
    report += [f'{i}: marker without a note: …{cur(i).text[max(0, cur(i).text.find("*") - 40):][:60]}' for i in lost + open_]

    # sentences broken by a page end, a note or a stray paragraph break
    story = next((k for k, b in enumerate(blocks) if len(b.text.split()) > 12), 0)   # titles and dedications come before it
    for pos, id in enumerate(ids):
        while id in s.at and cur(id).type in ('para', 'note'):
            i = s.at[id]; b = s.blocks[i]; j = s.next_text(i)
            if b.type == 'note' or j is None or len(b.text) < 4: break
            nxt = s.blocks[j].text; gap = any(x and x.type in ('junk', 'note') for x in s.blocks[i + 1:j])
            if pos < story and not gap: break
            key = ' '.join(re.findall(r'\w+', plain(b.text).lower())[-3:] + re.findall(r'\w+', plain(nxt).lower())[:3])
            left = re.search(r'(\w+)-$', b.text)
            right = re.match(r'\w+', nxt)
            if left and right and nxt[:1].islower():
                word = left[1] + '-' + right[0]
                keep = joinable(word, V) is False
                do('merge_next', id, '' if keep else '-', '', 'hyphenated compound' if keep else 'word split across a break')
            elif nxt[:1].islower() and (re.search(r'[^\W\d_]$', b.text) or re.search(r'[,;—*}]$', b.text) and (gap or key in wit)):
                do('merge_next', id, '', ' ', 'sentence split across a break')
            else: break

    for id in ids:
        if id not in s.at or cur(id).type in ('junk', 'break'): continue
        t = cur(id).text
        def fix(m):
            r = joinable(m[0], V)
            if r is None: report.append(f'{id}: hyphen? {m[0]}')
            return m[0].replace('-', '') if r else m[0]
        n = HYPH.sub(fix, t)
        if re.match(r'^- ?(?=[^\W\d_]|[„(.])', n):
            if dialogue:
                n = dialogue + ' ' + n[1:].lstrip().replace(' - ', f' {dialogue} ')
            else:
                report.append(f'{id}: check dialogue dash: {n[:90]}')
        else:
            n = re.sub(r'(?<=\S) - ', ' – ', n)
        n = re.sub(r'„([^„”"]*)"', r'„\1”', n)
        if n != t: do('replace', id, t, n, 'split words, dashes, quotation marks')
        if '"' in n or n.count('„') != n.count('”'): report.append(f'{id}: unpaired quotation mark: {n[:90]}')
        if len(n) < 5 or re.search(r'[■•♦|¬¿\ufffd]|\b_|_\b', n): report.append(f'{id}: odd text: {n[:80]}')
        if re.search(r'[^\W\d_,]$', n) and cur(id).type == 'para': report.append(f'{id}: no final punctuation: …{n[-50:]}')
    return edits, report

if __name__ == '__main__':
    e, r = clean(load(sys.argv[1]), load(sys.argv[4]) if len(sys.argv) > 4 else ())
    save_edits(sys.argv[2], e); Path(sys.argv[3]).write_text('\n'.join(r) + '\n', encoding='utf-8')
    print(len(e), 'edits,', len(r), 'reports;', dict(Counter(x.reason for x in e)))
