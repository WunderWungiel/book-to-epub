"""Decide how a source must be handled: text | ocr_text | scan.
Usage: python3 -I triage.py SOURCE..."""
import json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import plain
from extract import extract

def triage(path):
    pages = None
    if not str(path).lower().endswith('.epub'):
        info = subprocess.run(['pdfinfo', str(path)], capture_output=True, text=True, check=True).stdout
        pages = int(re.search(r'Pages:\s+(\d+)', info)[1])
    texts = [plain(b.text) for b in extract(path)]
    words = sum(len(t.split()) for t in texts)
    bad = sum(bool(re.fullmatch(r'\d{1,4}', t)) for t in texts)
    for t in texts:
        bad += len(re.findall(r'[^\W\d_]{2,}-[a-ząćęłńóśźż]{2,}\b', t)) + len(re.findall(r'[■•|~^\\¬¿\ufffd]|[a-ząćęłńóśźż][A-ZĄĆĘŁŃÓŚŹŻ]', t))
    rate = round(bad * 1000 / words, 2) if words else 0
    kind = 'scan' if pages and words / pages < 20 else 'ocr_text' if rate > 1 else 'text'
    return dict(file=str(path), kind=kind, pages=pages, words=words, suspicious_per_1000=rate)

if __name__ == '__main__':
    for p in sys.argv[1:]: print(json.dumps(triage(p), ensure_ascii=False))
