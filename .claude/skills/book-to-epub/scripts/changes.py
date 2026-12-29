"""Write every logged change as a list a person can read.
Usage: python3 -I changes.py SOURCE.jsonl OUT.md LEDGER.jsonl..."""
import re, sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import load, plain
from edits import State, load_edits

MANY = 40  # a reason used more often than this is counted, not listed line by line
LETTERS = lambda s: re.sub(r'(?<=\w)-(?=\w)|[\W_]+', lambda m: '-' if m[0] == '-' and m.end() < len(m.string) and m.start() and m.string[m.start() - 1].isalnum() and m.string[m.end()].isalnum() else '', plain(re.sub(r'\{\{note:\w+\}\}', '', s)))

def snippets(old, new, pad=3):
    """Only the words that differ, with a few words around them."""
    a, b = plain(old).split(), plain(new).split(); out = []
    for t, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if t != 'equal': out.append((' '.join(a[max(0, i1 - pad):i1]), ' '.join(a[i1:i2]), ' '.join(b[j1:j2]), ' '.join(a[i2:i2 + pad])))
    return out

def report(source, edits):
    """(changes to letters or digits, dropped blocks, counts of everything else)."""
    s = State(source); words, dropped, other = [], [], Counter()
    for e in edits:
        text = s.blocks[s.at[e.id]].text if e.id in s.at else ''
        if e.op == 'set_type' and e.new == 'junk': dropped.append((e.id, text, e.reason))
        elif e.op == 'replace' and LETTERS(e.old) != LETTERS(e.new):
            k = text.find(e.old); full = text[max(0, k - 40):k] + e.old + text[k + len(e.old):k + len(e.old) + 40]
            words += [(e.id, *x, e.reason) for x in snippets(full, full.replace(e.old, e.new, 1)) if LETTERS(x[1]) != LETTERS(x[2])]
        else: other[f'{e.op}: {e.reason}'] += 1
        s.apply(e)
    return words, dropped, other

if __name__ == '__main__':
    w, d, o = report(load(sys.argv[1]), load_edits(*sys.argv[3:]))
    L = ['# Changes to the text', '', f'## Letters, digits and hyphens inside words changed ({len(w)})', '']
    pair = Counter(x[-1] for x in w); often = {k for k, n in pair.items() if n > MANY}
    for k in sorted(often):
        L += [f'- {pair[k]} × {k}: ' + '; '.join(f'{x} → {y}' + (f' ({n})' if n > 1 else '') for (x, y), n in Counter((x[2].strip('.,:;!?…”„—– '), x[3].strip('.,:;!?…”„—– ')) for x in w if x[-1] == k).items())]
    L += [f'- `{i}` …{a} **{x or "∅"}** → **{y or "∅"}** {z}…  ({r})' for i, a, x, y, z, r in w if r not in often]
    kind = lambda r: re.sub(r'\s*\(?b\d+\S*', '', r); why = Counter(kind(r) for *_, r in d)
    L += ['', f'## Paragraphs left out ({len(d)})', ''] + [f'- {n} × {k}' for k, n in why.items() if n > MANY]
    L += [f'- `{i}` {t[:200]}  ({r})' for i, t, r in d if why[kind(r)] <= MANY]
    L += ['', '## Punctuation, italics and paragraph breaks (no letter changed)', ''] + [f'- {n} × {k}' for k, n in o.most_common()]
    Path(sys.argv[2]).write_text('\n'.join(L) + '\n', encoding='utf-8'); print(len(w), 'letter changes,', len(d), 'left out,', sum(o.values()), 'others')
