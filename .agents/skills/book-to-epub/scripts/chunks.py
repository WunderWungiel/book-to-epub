"""Hand a book to proofreading agents and gather their answers.
  chunks.py make BOOK.jsonl DIR [--witness W.jsonl] [--report R.txt] [--words N]
  chunks.py check BOOK.jsonl DIR/pNN.prop.jsonl     (agents run this on their own file)
  chunks.py list DIR/pNN.prop.jsonl                 (numbered proposals, for the checker)
  chunks.py collect BOOK.jsonl DIR ACCEPTED_OUT.jsonl DISPUTED_OUT.jsonl"""
import argparse, json, re, sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import load, plain
from edits import Edit, EditError, State, save_edits
from witness import compare

def make_packets(blocks, diffs, words=6000, notes=None):
    notes = notes or {}; by = defaultdict(list)
    for d in diffs: by[d.id].append(d)
    vis = [b for b in blocks if b.type != 'junk']; groups, n = [[]], 0
    for b in vis:
        w = len(b.text.split())
        if groups[-1] and n + w > words: groups.append([]); n = 0
        groups[-1].append(b); n += w
    flat, out, pos = vis, [], 0
    clip = lambda s: s if len(s.split()) <= 14 else ' '.join(s.split()[:14]) + ' …'
    for g in groups:
        lines = []
        if pos: lines.append(f'(context, do not edit) {flat[pos - 1].text}')
        for b in g:
            lines.append(f'[{b.id}] {"" if b.type == "para" else "<" + b.type.upper() + "> "}{b.text}')
            if by[b.id]: lines.append('    other copy: ' + ' | '.join(f'{clip(d.ours) or "∅"} → {clip(d.theirs) or "∅"}' for d in by[b.id]))
            lines += [f'    flagged: {x}' for x in notes.get(b.id, [])]
        pos += len(g)
        if pos < len(flat): lines.append(f'(context, do not edit) {flat[pos].text}')
        out.append('\n'.join(lines) + '\n')
    return out

def read_props(p):
    out = []
    for l in Path(p).read_text(encoding='utf-8').splitlines():
        if not l.strip(): continue
        d = json.loads(l); out.append(Edit(d.get('op', 'replace'), d['id'], d.get('old', ''), d.get('new', ''), d.get('reason', ''), Path(p).name.split('.')[0]))
    return out

def changed_words(e, blocks_at=None):
    if e.op != 'replace': return 0
    a, b = plain(e.old).split(), plain(e.new).split()
    return sum(max(i2 - i1, j2 - j1) for t, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if t != 'equal')

def collect(d, blocks):
    s, accepted, disputed = State(blocks), [], []
    for p in sorted(Path(d).glob('p*.prop.jsonl')):
        c = Path(str(p).replace('.prop.', '.check.')); verdict = {}
        if c.exists():
            for l in c.read_text(encoding='utf-8').splitlines():
                if l.strip(): v = json.loads(l); verdict[int(v['n'])] = v
        for n, e in enumerate(read_props(p), 1):
            v = verdict.get(n); why = None
            if not v: why = 'not checked'
            elif v['verdict'] != 'accept': why = f"rejected: {v.get('reason', '')}"
            elif changed_words(e) > 3: why = 'changes more than 3 words'
            elif e.op == 'set_type' and e.new == 'junk' and e.id in s.at and len(s.blocks[s.at[e.id]].text.split()) > 3: why = 'deletes more than 3 words'
            else:
                try: s.apply(e)
                except EditError as x: why = f'does not apply: {x}'
            if why:
                b = s.blocks[s.at[e.id]] if e.id in s.at else None
                disputed.append(dict(op=e.op, id=e.id, old=e.old, new=e.new, reason=e.reason, by=e.by, why=why, text=b.text if b else ''))
            else: accepted.append(e)
    return accepted, disputed

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make'); m.add_argument('book'); m.add_argument('dir', type=Path); m.add_argument('--witness'); m.add_argument('--report'); m.add_argument('--words', type=int, default=6000)
    c = sub.add_parser('check'); c.add_argument('book'); c.add_argument('props')
    l = sub.add_parser('list'); l.add_argument('props')
    g = sub.add_parser('collect'); g.add_argument('book'); g.add_argument('dir'); g.add_argument('accepted'); g.add_argument('disputed')
    a = ap.parse_args()
    if a.cmd == 'make':
        bs = load(a.book); notes = defaultdict(list)
        if a.report:
            for line in Path(a.report).read_text(encoding='utf-8').splitlines():
                if x := re.match(r'(b\d+[sx]*): (.*)', line): notes[x[1]].append(x[2])
        a.dir.mkdir(parents=True, exist_ok=True)
        ps = make_packets(bs, compare(bs, load(a.witness)) if a.witness else [], a.words, notes)
        for n, t in enumerate(ps, 1): (a.dir / f'p{n:02d}.txt').write_text(t, encoding='utf-8')
        print(len(ps), 'packets')
    elif a.cmd == 'check':
        s, bad = State(load(a.book)), 0
        for n, e in enumerate(read_props(a.props), 1):
            try: s.apply(e)
            except EditError as x: bad += 1; print(f'{n}: {x}')
        print('all proposals apply' if not bad else f'{bad} proposals do not apply')
    elif a.cmd == 'list':
        for n, e in enumerate(read_props(a.props), 1): print(json.dumps(dict(n=n, op=e.op, id=e.id, old=e.old, new=e.new), ensure_ascii=False))
    else:
        ok, bad = collect(a.dir, load(a.book)); save_edits(a.accepted, ok)
        Path(a.disputed).write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in bad), encoding='utf-8')
        print(len(ok), 'accepted,', len(bad), 'disputed')

if __name__ == '__main__': main()
