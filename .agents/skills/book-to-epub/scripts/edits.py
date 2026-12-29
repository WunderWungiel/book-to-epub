"""The change ledger. Every change to a book is one Edit; replaying them on the
extracted source must reproduce the finished text exactly.

  replace     old must occur exactly once in the block; becomes new
  merge_next  drop trailing `old`, append `new` as the joiner, then the next running-text block
  set_type    old type -> new type
  break_after put a scene break after this block; its id is this id + "x"
  split_before start a new paragraph at `old`; its id is this id + "s"
  link_note   like replace: old is the marker, new is {{note:ID}}

Usage: python3 -I edits.py apply SOURCE.jsonl OUT.jsonl LEDGER.jsonl...
       python3 -I edits.py subst BOOK.jsonl LEDGER_OUT.jsonl WRONG=RIGHT..."""
import json, re, sys
from dataclasses import dataclass, asdict, replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import TYPES, Block, load, save

class EditError(ValueError): pass

@dataclass(frozen=True)
class Edit:
    op: str
    id: str
    old: str
    new: str
    reason: str = ''
    by: str = ''

def well_formed(t):
    bare = re.sub(r'<i>(?:(?!</?i>).)*</i>', lambda m: m[0][3:-4], t)
    return not re.search(r'[<>]|&(?!(amp|lt|gt);)', bare)

def unique_index(text, edit):
    start = text.find(edit.old)
    if not edit.old or start < 0:
        raise EditError(f'old text missing: {edit}')
    if text.find(edit.old, start + 1) >= 0:
        raise EditError(f'old text occurs more than once: {edit}')
    return start

class State:
    def __init__(self, blocks):
        self.blocks = list(blocks)
        self._reindex()
    def _reindex(self): self.at = {b.id: i for i, b in enumerate(self.blocks) if b}
    def next_text(self, i):
        for j in range(i + 1, len(self.blocks)):
            b = self.blocks[j]
            if b is None or b.type in ('junk', 'note'): continue
            return j if b.type == 'para' else None
        return None
    def apply(self, e):
        if e.id not in self.at: raise EditError(f'no such block: {e}')
        i = self.at[e.id]; b = self.blocks[i]
        if e.op in ('replace', 'link_note'):
            unique_index(b.text, e)
            t = b.text.replace(e.old, e.new)
        elif e.op == 'merge_next':
            j = self.next_text(i)
            if j is None or not b.text.endswith(e.old): raise EditError(f'cannot merge: {e}')
            t = b.text[:len(b.text) - len(e.old)] + e.new + self.blocks[j].text
        elif e.op == 'set_type':
            if b.type != e.old or e.new not in TYPES: raise EditError(f'block is {b.type}: {e}')
            self.blocks[i] = replace(b, type=e.new); return
        elif e.op == 'break_after':
            if b.id + 'x' in self.at: raise EditError(f'there is already a break: {e}')
            self.blocks.insert(i + 1, Block(b.id + 'x', 'break', '* * *', b.src)); self._reindex(); return
        elif e.op == 'split_before':
            k = unique_index(b.text, e)
            a, z = b.text[:k].rstrip(), b.text[k:]
            if not a or b.id + 's' in self.at or not (well_formed(a) and well_formed(z)): raise EditError(f'cannot split: {e}')
            self.blocks[i:i + 1] = [replace(b, text=a), Block(b.id + 's', b.type, z, b.src)]; self._reindex(); return
        else: raise EditError(f'unknown op: {e}')
        if not well_formed(t): raise EditError(f'broken markup: {e}')
        self.blocks[i] = replace(b, text=t)
        if e.op == 'merge_next':
            del self.at[self.blocks[j].id]; self.blocks[j] = None
    def result(self): return [b for b in self.blocks if b]

def apply(blocks, edits):
    s = State(blocks)
    for e in edits: s.apply(e)
    return s.result()

def substitute(blocks, words):
    """The same misreading everywhere: whole-word replacement, one edit per block."""
    rx = re.compile(r'\b(' + '|'.join(map(re.escape, words)) + r')\b'); out = []
    for b in blocks:
        t = rx.sub(lambda m: words[m[0]], b.text)
        if b.type != 'junk' and t != b.text:
            out.append(Edit('replace', b.id, b.text, t, 'repeated misreading: ' + ', '.join(sorted(set(rx.findall(b.text)))), 'lead'))
    return out

def load_edits(*paths):
    out = []
    for p in paths:
        with open(p, encoding='utf-8') as f: out += [Edit(**json.loads(l)) for l in f if l.strip()]
    return out

def save_edits(path, edits):
    with open(path, 'w', encoding='utf-8') as f:
        for e in edits: f.write(json.dumps(asdict(e), ensure_ascii=False) + '\n')

if __name__ == '__main__':
    if sys.argv[1] == 'subst':
        e = substitute(load(sys.argv[2]), dict(a.split('=', 1) for a in sys.argv[4:]))
        save_edits(sys.argv[3], e); print(len(e), 'blocks changed'); sys.exit()
    out = apply(load(sys.argv[2]), load_edits(*sys.argv[4:])); save(sys.argv[3], out); print(len(out), 'blocks')
