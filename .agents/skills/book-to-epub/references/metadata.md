# Book details and cover

`meta.json` maps a field to `{"value", "source", "label"?}`. Fields: `title subtitle author language publisher
series series_index description isbn`; lists `imprint` (lines of the copyright page, with `label`) and `plates`
(full-page pictures: `file alt source`). `title` and `language` are required. Omit an unconfirmed author.
For an unidentified excerpt, use the PDF title or filename stem as a working title and disclose that choice.

**First find out which edition the text is.** Page numbers, the printed contents, the list of earlier volumes and
the adverts at the back narrow it down. An ISBN or an editor's name belongs to one edition: never take it from
another. If only a later edition names its editor, leave the name out or label it with that edition.

**Where to look:** the copyright page in the file itself; the national library's catalogue; the publisher;
library catalogues; antiquarian listings, which often give edition, year and page count; review sites. Two
independent sources are best for the ISBN. Check its check digit. Search with the title only, nothing about the user.

**Translator, illustrator, editor** go in `imprint`. Give them when a source names them for this edition.

**Cover:** the real cover of this edition, at least 1,000 pixels high. Look in the PDFs first (`pdfimages -list`).
Work on a copy when you remove a scanner's mark. Never remove an artist's signature, a publisher's logo or a
copyright notice. If there is only a small picture, use it and say so; do not draw a replacement unasked. With no cover at all,
build with `-` and tell the user, who may have one.

**Extra pages in a scan** may be the scanning person's own (typed character sheets, group logos). Leave them out.
