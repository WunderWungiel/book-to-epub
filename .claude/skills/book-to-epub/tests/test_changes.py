import unittest
from helpers import *
from blocks import Block
from edits import Edit
from changes import report

class Changes(unittest.TestCase):
    def test_letters_punctuation_and_dropped_text_are_told_apart(self):
        b = [Block('b00001', 'para', 'Ala ma czamego kota', 'x'), Block('b00002', 'para', '17', 'x')]
        w, d, o = report(b, [Edit('replace', 'b00001', 'czamego', 'czarnego', 'OCR'), Edit('replace', 'b00001', 'kota', 'kota.', 'stop'), Edit('set_type', 'b00002', 'para', 'junk', 'page number')])
        self.assertEqual(w, [('b00001', 'Ala ma', 'czamego', 'czarnego', 'kota', 'OCR')])
        self.assertEqual(d, [('b00002', '17', 'page number')]); self.assertEqual(dict(o), {'replace: stop': 1})

if __name__ == '__main__': unittest.main()
