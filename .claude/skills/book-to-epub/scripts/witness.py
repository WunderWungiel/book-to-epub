"""Compare a book with a second copy of it. The second copy points at suspicious
places; it never supplies wording by itself, because it may be another edition.
Usage: python3 -I witness.py italics BOOK.jsonl WITNESS.jsonl LEDGER_OUT.jsonl
       python3 -I witness.py paragraphs BOOK.jsonl WITNESS.jsonl   (prints lines for the packet report)
       python3 -I witness.py breaks BOOK.jsonl WITNESS.jsonl"""
import re, sys
from bisect import bisect_left
from collections import Counter, namedtuple
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import load
from edits import Edit, save_edits

Diff = namedtuple('Diff', 'id ours theirs')
Tok = namedtuple('Tok', 'word block start end italic')

def tokens(blocks):
    out = []
    for n, b in enumerate(blocks):
        if b.type in ('junk', 'break'): continue
        spans = [m.span() for m in re.finditer(r'<i>.*?</i>', b.text)]
        masked = re.sub(r'</?i>|\{\{note:\w+\}\}|&\w+;', lambda m: ' ' * len(m[0]), b.text)
        out += [Tok(m[0].lower(), n, *m.span(), any(s <= m.start() < e for s, e in spans)) for m in re.finditer(r'[^\W_]+', masked)]
    return out

def align(a, b, n=4):
    """Opcodes between word lists, anchored on n-word phrases unique in both."""
    def uniq(x):
        g = [tuple(x[i:i + n]) for i in range(len(x) - n + 1)]; c = Counter(g)
        return {p: i for i, p in enumerate(g) if c[p] == 1}
    ub = uniq(b); pairs = [(i, ub[p]) for p, i in uniq(a).items() if p in ub]
    tails, idx, prev = [], [], []
    for k, (_, j) in enumerate(pairs):
        q = bisect_left(tails, j); prev.append(idx[q - 1] if q else None)
        if q == len(tails): tails.append(j); idx.append(k)
        else: tails[q] = j; idx[q] = k
    chain, k = [], idx[-1] if idx else None
    while k is not None: chain.append(pairs[k]); k = prev[k]
    ops, i, j = [], 0, 0
    for x, y in chain[::-1] + [(len(a), len(b))]:
        if x < i or y < j: continue
        for t, i1, i2, j1, j2 in SequenceMatcher(None, a[i:x], b[j:y], autojunk=False).get_opcodes():
            ops.append((t, i + i1, i + i2, j + j1, j + j2))
        if x < len(a): ops.append(('equal', x, x + 1, y, y + 1)); i, j = x + 1, y + 1
    return ops

def _ops(blocks, wit):
    A, B = tokens(blocks), tokens(wit)
    return A, B, align([t.word for t in A], [t.word for t in B])

def compare(blocks, wit):
    A, B, ops = _ops(blocks, wit); out = []
    text = lambda T, bl, i, j: ' '.join(bl[t.block].text[t.start:t.end] for t in T[i:j])
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal' or not A: continue
        at = A[min(i1, len(A) - 1)].block
        out.append(Diff(blocks[at].id, text(A, blocks, i1, i2), text(B, wit, j1, j2)))
    return out

def italics(blocks, wit):
    A, B, ops = _ops(blocks, wit); same = {}
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal': same.update(zip(range(j1, j2), range(i1, i2)))
    found, j = {}, 0
    while j < len(B):
        if not B[j].italic: j += 1; continue
        k = j
        while k < len(B) and B[k].italic and B[k].block == B[j].block: k += 1
        idx = [same.get(q) for q in range(j, k)]
        edge = all(q < 0 or q >= len(B) or B[q].block != B[j].block or q in same for q in (j - 1, k))
        if edge and None not in idx and idx[-1] - idx[0] == k - j - 1 and A[idx[0]].block == A[idx[-1]].block and not any(A[q].italic for q in idx):
            found.setdefault(A[idx[0]].block, []).append((A[idx[0]].start, A[idx[-1]].end))
        j = k
    out = []
    for n, spans in sorted(found.items()):
        t = blocks[n].text
        for s, e in sorted(spans, reverse=True):
            if '<' in t[s:e]: continue
            e += len(re.match(r'[?!.…)]*', t[e:])[0])
            t = t[:s] + '<i>' + t[s:e] + '</i>' + t[e:]
        if t != blocks[n].text: out.append(Edit('replace', blocks[n].id, blocks[n].text, t, 'italics from the second copy', 'witness'))
    return out

def lost_breaks(blocks, wit):
    """Scene breaks the second copy has and ours lacks: (block before, block after, blocks between)."""
    A, B, ops = _ops(blocks, wit); same, out = {}, []
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal': same.update(zip(range(j1, j2), range(i1, i2)))
    first, last = {}, {}
    for j, t in enumerate(B): first.setdefault(t.block, j); last[t.block] = j
    for n, b in enumerate(wit):
        if not re.fullmatch(r'[*\s]{3,}', b.text) or n - 1 not in last or n + 1 not in first: continue
        before = next((same[j] for j in range(last[n - 1], first[n - 1] - 1, -1) if j in same), None)
        after = next((same[j] for j in range(first[n + 1], last[n + 1] + 1) if j in same), None)
        if before is None or after is None: continue
        x, y = A[before].block, A[after].block
        if x < y and not any(q.type in ('break', 'chapter') for q in blocks[x:y + 1]):
            out.append((blocks[x].id, blocks[y].id, [q.id for q in blocks[x + 1:y] if q.type != 'junk']))
    return out

def paragraph_hints(blocks, wit):
    """Where the copies disagree about paragraph breaks: (id, 'join'|'split', where)."""
    A, B, ops = _ops(blocks, wit); same, out = {}, []
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal': same.update(zip(range(i1, i2), range(j1, j2)))
    for i in range(len(A) - 1):
        p, q = same.get(i), same.get(i + 1); x, y = blocks[A[i].block], blocks[A[i + 1].block]
        if p is None or q != p + 1 or x.type != 'para' or y.type != 'para': continue
        theirs = B[p].block == B[q].block
        if x is not y and theirs and not any(b.type in ('break', 'chapter') for b in blocks[A[i].block:A[i + 1].block]):
            out.append((x.id, 'join', '…' + x.text[-40:] + ' ¶ ' + y.text[:40]))
        elif x is y and not theirs:
            out.append((x.id, 'split', x.text[A[i + 1].start:A[i + 1].start + 40]))
    return out

if __name__ == '__main__':
    if sys.argv[1] == 'paragraphs':
        for i, k, t in paragraph_hints(load(sys.argv[2]), load(sys.argv[3])):
            print(f'{i}: the other copy ' + ('has no paragraph break here: ' if k == 'join' else 'starts a new paragraph at: ') + t)
        sys.exit()
    if sys.argv[1] == 'breaks':
        bs = load(sys.argv[2]); at = {b.id: b.text for b in bs}
        for x, y, mid in lost_breaks(bs, load(sys.argv[3])): print(x, '…' + at[x][-60:], '||', [(m, at[m][:40]) for m in mid], '||', y, at[y][:60])
        sys.exit()
    e = italics(load(sys.argv[2]), load(sys.argv[3])); save_edits(sys.argv[4], e); print(len(e), 'blocks with recovered italics')
