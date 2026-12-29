import json, unittest
import helpers
from blocks import Block
from edits import apply
from witness import compare, italics
from chunks import make_packets, collect

def B(*texts, type='para'): return [Block(f'b{i:05d}', type, t, 'x') for i, t in enumerate(texts, 1)]

class Witness(unittest.TestCase):
    ours = B('Ala ma czamego kota w domu na wsi.', 'Potem poszła spać do swojego pokoju.')
    wit = B('Ala ma czarnego kota w domu na wsi. Potem poszła spać do małego pokoju.')
    def test_differences_are_reported_not_edited(self):
        d = compare(self.ours, self.wit)
        self.assertEqual([(x.id, x.ours, x.theirs) for x in d], [('b00001', 'czamego', 'czarnego'), ('b00002', 'swojego', 'małego')])
    def test_italics_transfer_only_on_exact_match(self):
        w = B('Ala ma czarnego <i>kota w</i> domu na wsi. Potem poszła <i>spać do małego</i> pokoju.')
        # "kota" touches a differing word, so it is not trusted; "spać do małego" contains one
        self.assertEqual(italics(self.ours, w), [])
        w = B('Ala ma czarnego kota w <i>domu na</i> wsi. Potem poszła spać.')
        self.assertEqual(apply(self.ours, italics(self.ours, w))[0].text, 'Ala ma czamego kota w <i>domu na</i> wsi.')
    def test_italics_across_note_reference_and_existing_italics(self):
        o = B('To jest <i>raz</i> dwa{{note:b9}} trzy &amp; cztery pięć.'); w = B('To jest raz <i>dwa trzy</i> &amp; cztery pięć.')
        self.assertEqual(apply(o, italics(o, w))[0].text, 'To jest <i>raz</i> <i>dwa{{note:b9}} trzy</i> &amp; cztery pięć.')

class ItalicPunctuation(unittest.TestCase):
    def test_closing_punctuation_is_included(self):
        o = B('A <i>x</i> on: Co robię? Nic.'); w = B('A x on: <i>Co robię?</i> Nic.')
        self.assertEqual(apply(o, italics(o, w))[0].text, 'A <i>x</i> on: <i>Co robię?</i> Nic.')

class SpeechItalics(unittest.TestCase):
    ours = B('— <i>Cześć wam.</i> — Kamera obróciła się dookoła. — Pięknie mnie dziś traktujesz, doprawdy.', '— Idź do domu — powiedział tata. — Zaraz.')
    def test_whole_segment_follows_the_second_copy_despite_a_changed_word(self):
        from witness import speech_italics
        w = B('- <i>Cześć wam</i> - kamera obróciła się dookoła - <i>Pięknie mnie wczoraj traktujesz, doprawdy.</i>', '- Idź do domu - powiedział tata - Zaraz.')
        self.assertEqual([b.text for b in apply(self.ours, speech_italics(self.ours, w))],
            ['— <i>Cześć wam.</i> — Kamera obróciła się dookoła. — <i>Pięknie mnie dziś traktujesz, doprawdy.</i>', self.ours[1].text])
    def test_partly_italic_or_mostly_different_segment_is_left_alone(self):
        from witness import speech_italics
        w = B('- <i>Cześć wam</i> - kamera obróciła się dookoła - Pięknie <i>mnie</i> dziś traktujesz, doprawdy.', '- Idź do domu - powiedział tata - <i>Potem, za chwilę.</i>')
        self.assertEqual(speech_italics(self.ours, w), [])

class Breaks(unittest.TestCase):
    def test_lost_break_is_reported(self):
        from witness import lost_breaks
        A, C, D = 'Ala ma dużego kota w domu.', 'Potem wszyscy poszli spać do pokoju.', 'Rano znowu padał deszcz ze śniegiem.'
        o = B(A, 'i', C, D); w = B(A, '***', C, '***', D)
        self.assertEqual(lost_breaks(o, w), [('b00001', 'b00003', ['b00002']), ('b00003', 'b00004', [])])
        o[1] = Block('b00002', 'break', '* * *', 'x'); self.assertEqual(lost_breaks(o, w), [('b00003', 'b00004', [])])

class Boundaries(unittest.TestCase):
    def test_paragraph_breaks_that_differ(self):
        from witness import paragraph_hints
        o = B('Tata wstał od stołu i wyszedł.', 'Potem długo nie wracał do nas. Mama czekała przy oknie.')
        w = B('Tata wstał od stołu i wyszedł. Potem długo nie wracał do nas.', 'Mama czekała przy oknie.')
        h = paragraph_hints(o, w)
        self.assertEqual([(i, k) for i, k, _ in h], [('b00001', 'join'), ('b00002', 'split')]); self.assertTrue(h[1][2].startswith('Mama'))

class Packets(unittest.TestCase):
    def test_every_block_once_with_context(self):
        bs = B(*[f'słowo{i} dwa trzy cztery pięć' for i in range(50)]); bs[3] = Block('b00004', 'junk', '7', 'x')
        ps = make_packets(bs, [], words=60)
        ids = [l[1:7] for p in ps for l in p.splitlines() if l.startswith('[')]
        self.assertEqual(ids, [b.id for b in bs if b.type != 'junk']); self.assertGreater(len(ps), 3)
        self.assertIn('(context', ps[1])

class Collect(unittest.TestCase):
    def go(self, props, checks, bs):
        d = helpers.tmp()
        (d / 'p01.prop.jsonl').write_text('\n'.join(json.dumps(p) for p in props))
        (d / 'p01.check.jsonl').write_text('\n'.join(json.dumps(c) for c in checks))
        return collect(d, bs)
    def test_rules(self):
        bs = B('ala ma kota', 'jeden dwa trzy cztery pięć sześć', 'x y')
        E = lambda id, old, new: dict(op='replace', id=id, old=old, new=new, reason='r')
        props = [E('b00001', 'ala', 'Ala'), E('b00001', 'kota', 'psa'), E('b00002', 'dwa trzy cztery pięć', 'a b c d'),
                 E('b00003', 'zzz', 'q'), E('b00003', 'x', 'z')]
        ok = dict(verdict='accept', reason='')
        a, d = self.go(props, [dict(n=1, **ok), dict(n=2, verdict='reject', reason='nie'), dict(n=3, **ok), dict(n=4, **ok)], bs)
        self.assertEqual([(e.old, e.new) for e in a], [('ala', 'Ala')])
        self.assertEqual([x['why'].split(':')[0] for x in d], ['rejected', 'changes more than 3 words', 'does not apply', 'not checked'])
    def test_missing_check_file(self):
        d = helpers.tmp(); (d / 'p01.prop.jsonl').write_text(json.dumps(dict(op='replace', id='b00001', old='ala', new='Ala', reason='')))
        a, x = collect(d, B('ala')); self.assertEqual((a, len(x)), ([], 1))

if __name__ == '__main__': unittest.main()
