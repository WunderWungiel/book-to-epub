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

    def test_ragged_right_uses_the_first_word_that_would_have_fitted(self):
        L = lambda t, w, top: dict(text=t, left=34, width=w, bold=False, page=1, top=top)
        got = paragraphs_from_lines([L('Sala odpowiedziała cichym pomrukiem rozbawienia, przygarbił się', 600, 100), L('jeszcze niewiarygodnie', 220, 128),
            L('bardziej do przodu, a potem długo siedział bez ruchu wpatrzony w okno.', 520, 156), L('Kilka minut później wręczono ostatnie świadectwo i Net ożywił', 610, 184), L('się ponownie.', 120, 212)])
        self.assertEqual([t[:12] for t, _ in got], ['Sala odpowie', 'bardziej do ', 'Kilka minut '])

    def test_one_letter_words_stay_with_the_next_word_and_extra_space_decides(self):
        L = lambda t, w, top: dict(text=t, left=34, width=w, bold=False, page=1, top=top)
        long = [L('x' * 60 + ' koniec wiersza', 640, 0)]
        got = paragraphs_from_lines(long + [L('sprawdzić działanie nowych gadżetów', 560, 28), L('w niewiarygodnych okolicznościach.', 330, 56)])
        self.assertEqual(len(got), 1)
        spaced = long + [L('krótki wiersz', 130, 28), L('ale ciąg dalszy tego samego akapitu.', 340, 56), L('Nowy akapit.', 120, 96), L('Kolejny.', 80, 136), L('Jeszcze jeden.', 120, 176)]
        self.assertEqual([t[:7] for t, _ in paragraphs_from_lines(spaced)], ['xxxxxxx', 'Nowy ak', 'Kolejny', 'Jeszcze'])

    def test_text_file_one_paragraph_per_line(self):
        p = tmp() / 't.txt'; p.write_text('Ala & <i>Net</i> 1 < 2.\n\nDrugi.\n', encoding='utf-8')
        self.assertEqual([b.text for b in extract(p)], ['Ala &amp; <i>Net</i> 1 &lt; 2.', 'Drugi.'])

    def test_scan_is_recognised(self):
        from PIL import Image
        p = tmp() / 's.pdf'; Image.new('RGB', (600, 800), 'white').save(p, save_all=True, append_images=[Image.new('RGB', (600, 800))])
        r = triage(p); self.assertEqual((r['kind'], r['pages']), ('scan', 2))

    def test_ocr_damage_recognised(self):
        bad = epub({'a.htm': ''.join(f'<p>Dał Feli-xowi książkę i poszedł do domu.</p><p>{n}</p>' for n in range(1, 30))}, ['a.htm'])
        good = epub({'a.htm': '<p>Dał Felixowi książkę i poszedł do domu.</p>' * 30}, ['a.htm'])
        self.assertEqual(triage(bad)['kind'], 'ocr_text'); self.assertEqual(triage(good)['kind'], 'text')

if __name__ == '__main__': unittest.main()
