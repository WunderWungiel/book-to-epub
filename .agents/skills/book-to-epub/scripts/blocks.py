"""The intermediate format: one JSON object per line, one block per paragraph.

`text` is escaped XHTML whose only markup is <i>...</i> and {{note:ID}}.
IDs are assigned once and never renumbered, so logged edits stay valid.
"""
import json, re, html
from dataclasses import dataclass, asdict, replace

TYPES = ('front', 'dedication', 'chapter', 'para', 'break', 'note', 'junk')

@dataclass(frozen=True)
class Block:
    id: str
    type: str
    text: str
    src: str

def load(path):
    with open(path, encoding='utf-8') as f:
        return [Block(**json.loads(l)) for l in f if l.strip()]

def save(path, blocks):
    with open(path, 'w', encoding='utf-8') as f:
        for b in blocks:
            f.write(json.dumps(asdict(b), ensure_ascii=False) + '\n')

def plain(text):
    """Readable text: markup and note references removed, entities decoded."""
    return html.unescape(re.sub(r'</?i>|\{\{note:\w+\}\}', '', text))
