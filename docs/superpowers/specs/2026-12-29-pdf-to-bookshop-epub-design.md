# Messy PDFs to bookshop-quality EPUBs: design

Status: approved in conversation, 2026-12-29.

## Intent
Turn messy PDFs/EPUBs in a personal library into EPUBs that look like genuine shop-bought
books, repeatably. First book: *Felix, Net i Nika oraz Teoretycznie Możliwa Katastrofa*.

## Goals
- A comprehensive reusable skill, written with skill-creator, proven on the first book.
- Real cover, title page, copyright page, clickable contents, chapters, scene breaks,
  working footnotes, Polish dialogue dashes and quotation marks.
- ISBN, editor, illustrator, publisher etc. where a reliable source can be found.
- Correct text, with every wording change logged and everything else provably unchanged.

## Non-goals and anti-goals
- No invented metadata: unsourced fields are omitted and reported.
- No rewriting, modernising or "improving" the author's prose.
- Originals are never modified. New files go in a separate folder.

## Approaches considered
1. pdf-craft for everything: OCR-based; the PDFs here already contain text, so it would add errors.
2. Own skill only: suits text-layer PDFs, but does not cover pure scans.
3. **Picked:** own skill, with pdf-craft as an optional route for image-only scans.

## First book: sources
- Wording: existing EPUB `002` (apparently OCR of the printed edition).
- Second witness, cover, character page: the PDF (apparently an unedited draft).
- Where the two agree, text is trusted; differences are what gets reviewed.
  The draft's wording never replaces the edition's merely because it differs.

## Pipeline
1. Triage: good text / bad OCR / pure scan; look for better copies of the same book.
2. Extract to one structured intermediate text; identify chapters, notes, breaks, junk.
3. Scripts repair mechanical damage (page numbers, split words, broken paragraphs).
4. A proofreader proposes fixes by chunk, as discrete edits, never as rewritten text.
5. A separate checker independently checks each edit; disputes get a final check;
   what is still unclear goes to the user.
6. Build the EPUB, validate it, render pages and look at them.
7. Verify: source text + logged changes == EPUB text, exactly.

## Builder's calls
Script layout, chunk size, intermediate format, styling, choice of validator.
