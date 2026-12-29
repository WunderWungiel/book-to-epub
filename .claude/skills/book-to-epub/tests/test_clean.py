import unittest
import helpers
from blocks import Block
from edits import apply
from clean import clean

def B(*texts): return [Block(f'b{i:05d}', 'para', t, 'x') for i, t in enumerate(texts, 1)]
def run(*texts, witness=()):
    bs = B(*texts); e, r = clean(bs, B(*witness)); return apply(bs, e), r
def live(bs): return [(b.type, b.text) for b in bs if b.type != 'junk']

class T(unittest.TestCase):
    def test_page_numbers(self):
        out, _ = run('Tekst jeden.', '36', 'Wynik to:', '7', 'Tekst dwa.', '37', 'Tekst trzy.', '38', 'Tekst cztery.', '39', 'Koniec.')
        self.assertEqual([b.text for b in out if b.type == 'junk'], ['36', '37', '38', '39'])
        self.assertIn(('para', '7'), live(out))

    def test_few_numbers_are_not_page_numbers(self):
        out, _ = run('Odliczał:', '1', '2', '3', 'Start!')
        self.assertEqual(len(live(out)), 5)

    def test_duplicate_page_number(self):
        out, _ = run('A.', '10', 'B.', '11', 'C.', '12', 'D.', '12', 'E.', '13', 'F.')
        self.assertEqual(len(live(out)), 6)

    def test_garbage_is_not_a_note_and_far_marker_not_linked(self):
        out, r = run('Marker* tu.', '* łM ¿Ś', *['Akapit.'] * 60, '* tip - inaczej napiwek')
        self.assertEqual(out[1].type, 'para'); self.assertIn('Marker*', out[0].text)
        self.assertTrue(any('note without' in x for x in r))

    def test_page_scanned_twice(self):
        page = [f'Zdanie numer {w} opowiada o czymś zupełnie innym niż poprzednie.' for w in 'jeden dwa trzy cztery pięć sześć siedem'.split()]
        again = [page[0].replace('Zdanie', 'Zdame'), *page[1:]]
        tail = 'Potem chłopcy poszli do domu na obiad i już nic się nie działo, bo zapadł wieczór i wszyscy poszli spać, a rano zaczęło się od nowa.'
        out, r = run('Aaa.', '9', 'Bbb.', '10', *page, '11', 'łM ¿Ś', *again, '11', *page, '* łM', *page, tail, '13', 'Ccc.', '14')
        self.assertEqual([t for _, t in live(out)], ['Aaa.', 'Bbb.', *page, tail, 'Ccc.'])
        self.assertTrue(any('Zdanie → Zdame' in x for x in r))

    def test_similar_pages_are_kept(self):
        a = [f'Drzwi numer {n} były zamknięte.' for n in range(20)]; b = [f'Okno pokoju {n} ktoś otworzył szeroko.' for n in range(20)]
        out, _ = run('A.', '1', *a, '2', *b, '3', 'C.', '4', 'D.', '5')
        self.assertEqual(len(live(out)), 43)

    def test_split_words(self):
        out, r = run('Dał Felixo-wi SMS-a i Half-Life z 198-46a oraz Jelcz-Berliet, nąj-chudszych. Miał szaro-granatową i szarą granatową.',
                     'Felixowi SMSa szarogranatową szaro granatową szaro granatową')
        t = out[0].text
        self.assertIn('Felixowi SMS-a i Half-Life z 198-46a oraz Jelcz-Berliet, nąj-chudszych', t)
        self.assertIn('szaro-granatową', t); self.assertTrue(any('nąj-chudszych' in x for x in r))

    def test_joined_form_from_witness(self):
        out, _ = run('Ro-siczka spała.', witness=['Rosiczka spała.'])
        self.assertEqual(out[0].text, 'Rosiczka spała.')

    def test_sentence_across_page_number(self):
        pages = ['Aaa.', '54', 'Bbb.', '55']
        out, _ = run(*pages, 'Musimy użyć go znów', '56', 'jutro rano.', '57', 'Ccc.', '58')
        self.assertIn(('para', 'Musimy użyć go znów jutro rano.'), live(out))

    def test_hyphen_at_page_end_and_note_between(self):
        out, _ = run('Aaa.', '1', 'Bbb.', '2', 'Ccc.', '3', 'Ddd.', '4', 'Kolor ecru* i pod-', '* ecru - odcień beżu', '5', 'łoga.')
        self.assertEqual(live(out)[-2:], [('para', 'Kolor ecru{{note:b00010}} i podłoga.'), ('note', 'ecru – odcień beżu')])

    def test_list_lines_are_not_merged(self):
        out, _ = run('szampon z płatkami,', 'kulki do kąpieli,', 'odżywka.')
        self.assertEqual(len(live(out)), 3)

    def test_breaks_notes_and_orphans(self):
        out, r = run('Bez napiwku* nic.', '* tip - inaczej napiwek', '* * *', 'Obraz Picasso* wisi.')
        self.assertEqual([b.type for b in out], ['para', 'note', 'break', 'para'])
        self.assertTrue(any('b00004' in x and 'marker' in x for x in r)); self.assertIn('Picasso*', out[3].text)

    def test_typography(self):
        out, _ = run('- Czytał „Timesa" - powiedział.', '— Dobrze.')
        self.assertEqual(out[0].text, '— Czytał „Timesa” — powiedział.')

    def test_short_dash_in_narration_is_kept_apart_from_dialogue_dash(self):
        out, _ = run('Stała tam postać - dziewczyna.', '— Tak — odparł. - Nie wiem.', '— Bałtyk - morze - jest zimny — dodał.')
        self.assertEqual([b.text for b in out], ['Stała tam postać – dziewczyna.', '— Tak — odparł. – Nie wiem.', '— Bałtyk – morze – jest zimny — dodał.'])

    def test_chapters_not_contents_or_series_list(self):
        out, r = run('1. Tom pierwszy', '2. Tom drugi', '1. Poranek', 'Był ranek.', '2. Noc', 'Była noc.', 'Epilog', 'Koniec.',
                     'Spis treści', '1. Poranek ..... 7', '2. Noc .... 37', 'Reklama')
        self.assertEqual([b.text for b in out if b.type == 'chapter'], ['1. Poranek', '2. Noc', 'Epilog'])
        self.assertTrue(any('Spis treści' in x for x in r)); self.assertEqual(out[-1].type, 'para')

if __name__ == '__main__': unittest.main()
