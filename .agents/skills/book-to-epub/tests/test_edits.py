import unittest
import helpers
from blocks import Block
from edits import Edit, EditError, apply, load_edits, save_edits

B = [Block('b1', 'para', 'ala ma kota i kota', 'x'), Block('b2', 'junk', '7', 'x'), Block('b3', 'para', 'oraz psa', 'x')]
class T(unittest.TestCase):
    def test_overlapping_matches_are_ambiguous(self):
        for op in ('replace', 'split_before', 'link_note'):
            with self.subTest(op=op), self.assertRaises(EditError):
                apply([Block('b1', 'para', 'xaaa', 'x')], [Edit(op, 'b1', 'aa', 'X')])


    def test_missing_duplicate_and_unknown_are_rejected(self):
        for e in [Edit('replace', 'b1', 'psa', 'x'), Edit('replace', 'b1', 'kota', 'x'), Edit('replace', 'b9', 'a', 'x'),
                  Edit('replace', 'b1', '', 'x'), Edit('zmyślone', 'b1', '', ''), Edit('merge_next', 'b3', '', ' '), Edit('set_type', 'b1', 'note', 'junk')]:
            with self.assertRaises(EditError): apply(B, [e])
    def test_merge_skips_junk_and_input_is_unchanged(self):
        out = apply(B, [Edit('merge_next', 'b1', '', ' ')])
        self.assertEqual([b.text for b in out], ['ala ma kota i kota oraz psa', '7'])
        self.assertEqual(len(B), 3); self.assertEqual(out, apply(B, [Edit('merge_next', 'b1', '', ' ')]))
    def test_broken_markup_is_rejected(self):
        for new in ['<b>x</b>', '<i>x', 'a & b', '</i>x<i>']:
            with self.assertRaises(EditError): apply(B, [Edit('replace', 'b1', 'ala', new)])
    def test_break_after(self):
        out = apply(B, [Edit('break_after', 'b1', '', '')])
        self.assertEqual([(b.id, b.type) for b in out[:2]], [('b1', 'para'), ('b1x', 'break')])
        with self.assertRaises(EditError): apply(B, [Edit('break_after', 'b1', '', '')] * 2)
    def test_split_before(self):
        out = apply(B, [Edit('split_before', 'b1', 'i kota', '')])
        self.assertEqual([(b.id, b.type, b.text) for b in out[:2]], [('b1', 'para', 'ala ma kota'), ('b1s', 'para', 'i kota')])
        out = apply(out, [Edit('split_before', 'b1s', 'kota', '')]); self.assertEqual(out[2].id, 'b1ss')
        for old in ('kota', 'ala', 'zzz'):
            with self.assertRaises(EditError): apply(B, [Edit('split_before', 'b1', old, '')])
    def test_substitute_whole_words_only(self):
        from edits import substitute
        bs = [Block('b1', 'para', 'Felbc i Felbca, Felbc. Felbcowy', 'x'), Block('b2', 'junk', 'Felbc', 'x'), Block('b3', 'para', 'nic', 'x')]
        e = substitute(bs, {'Felbc': 'Felix'})
        self.assertEqual(len(e), 1); self.assertEqual(apply(bs, e)[0].text, 'Felix i Felbca, Felix. Felbcowy')
    def test_save_load(self):
        p = helpers.tmp() / 'e.jsonl'; e = [Edit('replace', 'b1', 'ala', 'Ala', 'literówka', 'ja')]
        save_edits(p, e); self.assertEqual(load_edits(p), e)
if __name__ == '__main__': unittest.main()
