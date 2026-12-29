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
    def test_out_of_sequence_story_number(self):
        out, _ = run('36', '37', 'Wynik to:', '36', '38', '39')
        self.assertEqual(live(out), [('para', 'Wynik to:'), ('para', '36')])

    def test_three_pages_separated_by_prose(self):
        out, _ = run('A.', '36', 'B.', '37', 'C.', '38')
        self.assertEqual([b.text for b in out if b.type == 'junk'], ['36', '37', '38'])

    def test_compound_across_block_boundary(self):
        out, _ = run('Wysłał SMS-', 'a do mamy.')
        self.assertEqual(live(out), [('para', 'Wysłał SMS-a do mamy.')])

    def test_note_in_opening_sentence(self):
        out, _ = run('Miał auto*', '* auto - samochód', 'na podwórku.', 'słowo ' * 14)
        self.assertEqual(out[0].text, 'Miał auto{{note:b00002}} na podwórku.')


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

    def test_preserve_dialogue_style(self):
        out, _ = run('– Chodź – powiedział.', '- Tak - odparł.')
        self.assertEqual([b.text for b in out], ['– Chodź – powiedział.', '– Tak – odparł.'])

    def test_uncertain_dialogue_is_flagged(self):
        out, flags = run('- Tak - odparł.')
        self.assertEqual(out[0].text, '- Tak - odparł.')
        self.assertTrue(any('dash' in f for f in flags))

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

class SecondBatch(unittest.TestCase):
    def go(self, *texts):
        b = [Block(f'b{i:05d}', 'para', t, 'x') for i, t in enumerate(texts, 1)]; e, r = clean(b); return apply(b, e), r
    def test_numbered_notes_at_the_chapter_end_are_linked(self):
        b, r = self.go('Golem był androidem1 skonstruowanym przez Felixa.', '— Odezwał się Angus2.', '1.', 'Android – maszyna. [wróć]', '2. Angus i William – Szkot i Anglik. [wróć]')
        self.assertEqual([x.type for x in b], ['para', 'para', 'junk', 'note', 'note'])
        self.assertEqual([x.text for x in b if x.type != 'junk'], ['Golem był androidem{{note:b00004}} skonstruowanym przez Felixa.', '— Odezwał się Angus{{note:b00005}}.', 'Android – maszyna.', 'Angus i William – Szkot i Anglik.'])
        self.assertFalse([x for x in r if 'marker' in x])
    def test_short_word_or_quote_before_a_known_note_number(self):
        b, r = self.go('— Tak, sir1 — odparł.', 'Napis „Way out”2 migał.', '1. Sir – tytuł. [wróć]', '2. Way out – wyjście. [wróć]')
        self.assertEqual([x.text for x in b][:2], ['— Tak, sir{{note:b00003}} — odparł.', 'Napis „Way out”{{note:b00004}} migał.'])
    def test_marker_without_a_note_is_reported(self):
        b, r = self.go('Golem był androidem1 i miał pliki mp3.'); self.assertEqual(b[0].text, 'Golem był androidem1 i miał pliki mp3.')
        self.assertEqual([x for x in r if 'androidem1' in x], ['b00001: digit stuck to a word, perhaps a footnote marker: androidem1'])
    def test_epilog_in_the_printed_contents_is_not_a_chapter(self):
        b, r = self.go('Spis treści', '1. Raz', '2. Dwa', 'Epilog', '1. Raz', 'Tu zaczyna się pierwszy rozdział tej książki.', '2. Dwa', 'Tu zaczyna się drugi rozdział tej książki.', 'Epilog', 'Koniec.')
        self.assertEqual([x.id for x in b if x.type == 'chapter'], ['b00005', 'b00007', 'b00009'])
    def test_dedication_is_not_joined_to_the_title(self):
        b, r = self.go('Felix i Gang Niewidzialnych Ludzi', 'dla Jasia', 'Przez szklane drzwi banku wyszedł ostatni klient, a znudzony strażnik zamknął drzwi na klucz i ziewnął.')
        self.assertEqual(len(b), 3)

if __name__ == '__main__': unittest.main()
