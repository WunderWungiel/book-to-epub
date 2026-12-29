import unittest
from helpers import *
from blocks import Block
from edits import Edit
from changes import report

class Changes(unittest.TestCase):
    def test_polish_report(self):
        import subprocess, sys
        from blocks import save
        from edits import save_edits
        d = tmp()
        save(d/'src', [Block('b00001', 'para', '17', 'x')])
        save_edits(d/'log', [Edit('set_type', 'b00001', 'para', 'junk', 'page number')])
        subprocess.run([sys.executable, '-I', Path(__file__).resolve().parents[1]/'scripts/changes.py',
                        d/'src', d/'out', d/'log', '--lang', 'pl'], check=True, capture_output=True)
        text = (d/'out').read_text(encoding='utf-8')
        self.assertIn('Zmiany w tekście', text)
        self.assertIn('numer strony', text)

    def test_letters_punctuation_and_dropped_text_are_told_apart(self):
        b = [Block('b00001', 'para', 'Ala ma czamego kota', 'x'), Block('b00002', 'para', '17', 'x')]
        w, d, o = report(b, [Edit('replace', 'b00001', 'czamego', 'czarnego', 'OCR'), Edit('replace', 'b00001', 'kota', 'kota.', 'stop'), Edit('set_type', 'b00002', 'para', 'junk', 'page number')])
        self.assertEqual(w, [('b00001', 'Ala ma', 'czamego', 'czarnego', 'kota', 'OCR')])
        self.assertEqual(report(b[:1], [Edit('replace', 'b00001', 'Ala', 'biało-czarna', 'x'), Edit('replace', 'b00001', 'biało-czarna', 'białoczarna', 'hyphen')])[0][1][2:4], ('biało-czarna', 'białoczarna'))
        self.assertEqual(d, [('b00002', '17', 'page number')]); self.assertEqual(dict(o), {'replace: stop': 1})

if __name__ == '__main__': unittest.main()
