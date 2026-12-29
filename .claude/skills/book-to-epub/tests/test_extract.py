import unittest
from helpers import epub, tmp
from blocks import Block, load, save
from extract import extract, paragraphs_from_lines
from triage import triage

class T(unittest.TestCase):
    def test_round_trip(self):
        bs = [Block('b00001', 'para', 'Zażółć <i>gęślą</i> &amp; „jaźń”', 'a#1'), Block('b00002', 'break', '* * *', 'a#2')]
        p = tmp() / 'b.jsonl'; save(p, bs); self.assertEqual(load(p), bs)

    def test_spine_order_whitespace_and_markup(self):
        e = epub({'a 1.htm': '<p>drugi</p>', 'b.htm': '<p>pierwszy\n  <b>ważny</b> <em>raz</em> A &amp; B</p><p>\u00a0</p>'}, ['b.htm', 'a 1.htm'])
        bs = extract(e)
        self.assertEqual([b.text for b in bs], ['pierwszy ważny <i>raz</i> A &amp; B', 'drugi'])
        self.assertEqual([b.id for b in bs], ['b00001', 'b00002'])
        self.assertEqual({b.type for b in bs}, {'para'})

    def test_div_with_inner_paragraph_not_duplicated(self):
        self.assertEqual([b.text for b in extract(epub({'a.htm': '<div>luz<p>x</p></div>'}, ['a.htm']))], ['luz', 'x'])

    def test_pdf_lines_to_paragraphs(self):
        L = lambda t, left=34, width=488, bold=False, page=1: dict(text=t, left=left, width=width, bold=bold, page=page)
        got = paragraphs_from_lines([
            L('1.', 270, 13, True), L('Poranek', 211, 132, True),
            L('- Muszę lecieć'), L('blond.', width=100), L(' Była połowa'), L('kwietnia', page=2), L('- Tak', width=50), L('***', 260, 20)])
        self.assertEqual([t for t, _ in got], ['1. Poranek', '- Muszę lecieć blond.', 'Była połowa kwietnia', '- Tak', '***'])

    def test_scan_is_recognised(self):
        from PIL import Image
        p = tmp() / 's.pdf'; Image.new('RGB', (600, 800), 'white').save(p, save_all=True, append_images=[Image.new('RGB', (600, 800))])
        r = triage(p); self.assertEqual((r['kind'], r['pages']), ('scan', 2))

    def test_ocr_damage_recognised(self):
        bad = epub({'a.htm': ''.join(f'<p>Dał Feli-xowi książkę i poszedł do domu.</p><p>{n}</p>' for n in range(1, 30))}, ['a.htm'])
        good = epub({'a.htm': '<p>Dał Felixowi książkę i poszedł do domu.</p>' * 30}, ['a.htm'])
        self.assertEqual(triage(bad)['kind'], 'ocr_text'); self.assertEqual(triage(good)['kind'], 'text')

if __name__ == '__main__': unittest.main()
