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
NOTE_REACH = 40 # a note belongs to a marker at most this many blocks back

def page_numbers(blocks):
    """The longest chain of lone numbers rising in small steps = the printed page numbers."""
    c = [(b.id, int(b.text)) for b in blocks if re.fullmatch(r'\d{1,4}', b.text)]
    best = []   # (chain length, previous index)
    for i, (_, n) in enumerate(c):
        best.append(max(((best[j][0] + 1, j) for j in range(i) if 0 < n - c[j][1] <= MAX_STEP), default=(1, None)))
    if not best or max(x[0] for x in best) < MIN_PAGES: return set()
    i = max(range(len(best)), key=lambda k: best[k][0]); chain = set()
    while i is not None: chain.add(i); i = best[i][1]
    # a page number misread or printed twice sits right beside its neighbours
    near = {i for i in range(len(c)) if i not in chain
            and any(j in chain and abs(c[j][1] - c[i][1]) <= 1 for j in (i - 1, i + 1))}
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

    # chapters: numbered headings that are not neighbours in a list
    vis = [b for b in s.result() if b.type != 'junk']; last = 0
    num = lambda k: int(m[1]) if 0 <= k < len(vis) and (m := CHAPTER.match(vis[k].text)) and len(vis[k].text) < 70 else None
    contents = next((b.id for b in vis if re.fullmatch(r'spis treści|contents|table of contents', b.text.lower())), None)
    for k, b in enumerate(vis):
        if b.id == contents and last: break
        n = num(k)
        if n and n == last + 1 and num(k + 1) != n + 1 and num(k - 1) != n - 1 or re.fullmatch(r'(?i)epilog|prolog', b.text):
            do('set_type', b.id, 'para', 'chapter', 'chapter heading'); last = n or last
    if contents: report.append(f'{contents}: printed "{cur(contents).text}" starts here; decide whether it and what follows is junk')

    # footnote markers -> notes
    open_, lost = [], []
    for b in s.result():
        if b.type == 'note':
            while open_ and ids.index(b.id) - ids.index(open_[0]) > NOTE_REACH: lost.append(open_.pop(0))
            if open_: m = open_.pop(); do('link_note', m, '*', '{{note:%s}}' % b.id, 'footnote link')
            else: report.append(f'{b.id}: note without a marker: {b.text[:60]}')
        elif b.type == 'para' and re.search(r'\S\*|\*$', b.text) and len(b.text) > 3:
            if b.text.count('*') == 1: open_.append(b.id)
            else: report.append(f'{b.id}: several markers: {b.text[:80]}')
    report += [f'{i}: marker without a note: …{cur(i).text[max(0, cur(i).text.find("*") - 40):][:60]}' for i in lost + open_]

    # sentences broken by a page end, a note or a stray paragraph break
    for id in ids:
        while id in s.at and cur(id).type in ('para', 'note'):
            i = s.at[id]; b = s.blocks[i]; j = s.next_text(i)
            if b.type == 'note' or j is None or len(b.text) < 4: break
            nxt = s.blocks[j].text; gap = any(x and x.type in ('junk', 'note') for x in s.blocks[i + 1:j])
            key = ' '.join(re.findall(r'\w+', plain(b.text).lower())[-3:] + re.findall(r'\w+', plain(nxt).lower())[:3])
            if re.search(r'[^\W\d_]-$', b.text) and nxt[:1].islower(): do('merge_next', id, '-', '', 'word split across a break')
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
        n = re.sub(r'^[-–] ?(?=[^\W\d_]|[„(.])', '— ', n); n = re.sub(r'(?<=\S) - ', ' — ' if re.match('[-–]', t) else ' – ', n)  # "—" is speech, "–" is narration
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
