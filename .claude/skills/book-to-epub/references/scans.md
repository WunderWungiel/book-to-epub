# Scans: pages that are only pictures

Render the pages: `pdftoppm -r 200 -gray -png BOOK.pdf pages/p` (about 1,600 to 2,000 pixels high is enough).

## Route A: agents read the pages
Works with no installation and copes well with Polish, italics and footnotes. It costs agent runs, so give
the user an estimate first (about 10 pages for each run, and two runs for each page).
1. One agent transcribes pages N to M into plain text, exactly as printed. One paragraph per line and an
   empty line between paragraphs; keep `<i>…</i>`, line-end hyphens joined, page numbers left out, `* * *`
   for a scene break, `[?]` for anything unreadable. If a paragraph runs over the page edge, join it.
2. A second agent transcribes the same pages without seeing the first result.
3. Save each as a `.txt` file and run `extract.py` on both: one is the source, the other the witness. This
   prints every place where they differ:
   `python3 -I -c "import sys; sys.path.insert(0, sys.argv[1]); from blocks import load; from witness import compare; [print(*d, sep=' | ') for d in compare(load(sys.argv[2]), load(sys.argv[3]))]" $S src.jsonl wit.jsonl` Look at those places in the page picture and decide.
4. Continue with SKILL.md step 2; a book that needed no edits is verified with an empty ledger file. A model reading a page can "tidy" a sentence without noticing, and two
   readings may tidy it the same way, so also check a few random paragraphs of each packet against the picture.

One agent working alone should transcribe, then go through every page again against an enlarged picture. Tesseract
in any Latin-script language is still a useful check that no word is missing, though not of the diacritics. In a test
on five clean pages a single reading had every word right; poor scans will do worse.

**Only some pages of a book:** keep notes whose marker is not on the pages as ordinary paragraphs, and a marker
without its note as `¹ ² ³`. Say in the message that the excerpt starts or stops in the middle.

## Route B: OCR
- **Tesseract** needs the language data for the book (`tesseract --list-langs`; Polish is `pol`). Its text
  has the usual OCR errors, so treat it as `ocr_text`.
- **pdf-craft** (github.com/oomol-lab/pdf-craft) turns scanned books into Markdown or EPUB. According to its documentation
  (read December 2026) it needs Python 3.11 to 3.13 and poppler, and for local OCR an NVIDIA card with a matching
  PyTorch and several gigabytes of models: `pip install "pdf-craft[local]"`. Without that it sends pages to an outside OCR
  service. **It has not been tried with this skill.** Ask the user before the download and before sending pages
  anywhere, try 5 pages, and compare them with the pictures. Use its text only as a source: its EPUB has no ledger.
