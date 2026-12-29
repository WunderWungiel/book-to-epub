import json, re, unittest, zipfile
import helpers
from blocks import Block
from edits import Edit, apply, save_edits
from build import build, MetaError
from verify import verify
from lxml import etree

SRC = [Block('b00001', 'para', '1. Poranek', 'x'), Block('b00002', 'para', 'Ala* ma <i>kota</i> &amp; psa &lt;3.', 'x'),
       Block('b00003', 'para', 'kot - zwierzę', 'x'), Block('b00004', 'para', '* * *', 'x'), Block('b00005', 'para', 'Dalej.', 'x'),
       Block('b00006', 'para', '7', 'x'), Block('b00007', 'para', 'Epilog', 'x'), Block('b00008', 'para', 'Koniec.', 'x')]
LEDGER = [Edit('set_type', 'b00001', 'para', 'chapter'), Edit('set_type', 'b00003', 'para', 'note'), Edit('link_note', 'b00002', '*', '{{note:b00003}}'),
          Edit('set_type', 'b00004', 'para', 'break'), Edit('set_type', 'b00006', 'para', 'junk'), Edit('set_type', 'b00007', 'para', 'chapter')]
META = {'title': {'value': 'A & B <x>', 'source': 'okładka'}, 'author': {'value': 'Jan "J" Kot', 'source': 'okładka'},
        'language': {'value': 'pl', 'source': 'tekst'}, 'isbn': {'value': '83-921466-2-X', 'label': 'ISBN (wydanie pierwsze)', 'source': 'http://x'}}

class T(unittest.TestCase):
    def test_invalid_language_cannot_break_xml(self):
        with self.assertRaises(MetaError):
            self.make({**META, 'language': {'value': 'pl & en', 'source': 'text'}})


    def setUp(self):
        from PIL import Image
        self.d = helpers.tmp(); self.cover = self.d / 'c.jpg'; Image.new('RGB', (600, 900), 'navy').save(self.cover)
        self.out = self.d / 'o.epub'; self.blocks = apply(SRC, LEDGER)
    def make(self, meta=META): build(self.blocks, meta, self.cover, self.out); return zipfile.ZipFile(self.out)

    def test_regional_polish(self):
        with self.make({**META, 'language': {'value': 'pl-PL', 'source': 'text'}}) as z:
            nav = z.read('OEBPS/nav.xhtml').decode()
            self.assertIn('Spis treści', nav)
            self.assertIn('xml:lang="pl-PL"', nav)

    def test_unlogged_chapter_text(self):
        bad = self.d / 'extra.epub'
        for extra in (b'<p><span>Extra</span></p>', b'<div>Extra</div>', b'Extra'):
            with self.make() as a, zipfile.ZipFile(bad, 'w') as b:
                for i in a.infolist():
                    data = a.read(i)
                    if i.filename == 'OEBPS/ch01.xhtml':
                        data = data.replace(b'</body>', extra + b'</body>')
                    b.writestr(i, data)
            self.assertTrue(verify(SRC, LEDGER, bad), extra)

    def test_contents(self):
        z = self.make(); names = z.namelist()
        self.assertEqual(names[0], 'mimetype'); self.assertEqual(z.getinfo('mimetype').compress_type, 0)
        for n in ('cover.xhtml', 'title.xhtml', 'copyright.xhtml', 'nav.xhtml', 'toc.ncx', 'ch01.xhtml', 'ch02.xhtml', 'images/cover.jpg'):
            self.assertIn('OEBPS/' + n, names)
        for n in names:
            if n.endswith(('.xhtml', '.opf', '.ncx', '.xml')): etree.fromstring(z.read(n))
        ch = z.read('OEBPS/ch01.xhtml').decode()
        self.assertIn('Poranek', ch); self.assertIn('<i>kota</i> &amp; psa &lt;3.', ch); self.assertIn('class="break"', ch)
        self.assertNotIn('>7<', ch); self.assertIn('xml:lang="pl"', ch)
        self.assertIn('A &amp; B &lt;x&gt;', z.read('OEBPS/title.xhtml').decode())
        self.assertIn('ISBN (wydanie pierwsze)', z.read('OEBPS/copyright.xhtml').decode())

    def test_note_links_work_both_ways(self):
        z = self.make(); ids, hrefs = set(), []
        for n in z.namelist():
            if n.endswith('.xhtml'):
                t = z.read(n).decode(); f = n.split('/')[-1]
                ids |= {f'{f}#{i}' for i in re.findall(r' id="([^"]+)"', t)}
                hrefs += [h if not h.startswith('#') else f + h for h in re.findall(r'href="([^"]*#[^"]+)"', t)]
        self.assertGreaterEqual(len(hrefs), 2)
        for h in hrefs: self.assertIn(h, ids)

    def test_no_cover_and_a_dedication(self):
        self.blocks = [Block('b00000', 'dedication', 'dla Jasia', 'x'), *self.blocks]; build(self.blocks, META, None, self.out)
        z = zipfile.ZipFile(self.out); n = z.namelist()
        self.assertNotIn('OEBPS/cover.xhtml', n); self.assertNotIn('cover', z.read('OEBPS/content.opf').decode() + z.read('OEBPS/nav.xhtml').decode())
        self.assertIn('dla Jasia', z.read('OEBPS/dedication.xhtml').decode())
        self.assertEqual(verify([Block('b00000', 'para', 'dla Jasia', 'x'), *SRC], [Edit('set_type', 'b00000', 'para', 'dedication'), *LEDGER], self.out), [])

    def test_unsourced_metadata_is_refused(self):
        with self.assertRaises(MetaError): self.make({**META, 'editor': {'value': 'Ktoś'}})

    def test_verify_notices_one_letter(self):
        self.make(); self.assertEqual(verify(SRC, LEDGER, self.out), [])
        bad = self.d / 'bad.epub'
        with zipfile.ZipFile(self.out) as a, zipfile.ZipFile(bad, 'w') as b:
            for i in a.infolist(): b.writestr(i, a.read(i).replace('Dalej.'.encode(), 'Dolej.'.encode()))
        r = verify(SRC, LEDGER, bad); self.assertEqual(len(r), 1); self.assertIn('b00005', r[0])

    def test_unlinked_note_is_reported(self):
        led = [e for e in LEDGER if e.op != 'link_note']; self.blocks = apply(SRC, led); self.make()
        self.assertTrue(any('b00003' in x for x in verify(SRC, led, self.out)))


    def test_unattributed_scan(self):
        meta = {k: META[k] for k in ('title', 'language')}
        build(self.blocks, meta, None, self.out)
        with zipfile.ZipFile(self.out) as book:
            self.assertNotIn(b'dc:creator', book.read('OEBPS/content.opf'))
            for page in ('title', 'copyright'):
                self.assertNotIn(b'None', book.read(f'OEBPS/{page}.xhtml'))

if __name__ == '__main__': unittest.main()
