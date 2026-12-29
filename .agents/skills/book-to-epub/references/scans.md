# Scans: pages that are only pictures

Use this route only for pages with no usable text layer. Try extraction first. Keep good text in mixed PDFs.
Create `pages/` and render the image pages with `pdftoppm -r 200 -gray -png BOOK.pdf pages/p` (about 1,600 to 2,000 pixels high is enough).

## Route A: agents read the pages
Follow the model and quota approval rules in SKILL.md before starting. Estimate two independent runs per batch of up to ten pages, plus proofreading separately.
1. One agent transcribes pages N to M into plain text, exactly as printed. One paragraph per line and an
   empty line between paragraphs; keep `<i>…</i>`, line-end hyphens joined, page numbers left out, `* * *`
   for a scene break, `[?]` for anything unreadable. If a paragraph runs over the page edge, join it.
2. A second agent transcribes the same pages without seeing the first result.
3. Save each as a `.txt` file and run `extract.py` on both: one is the source, the other the witness. This
   flags word differences, so also check punctuation and formatting visually:
   `python3 -I -c "import sys; sys.path.insert(0, sys.argv[1]); from blocks import load; from witness import compare; [print(*d, sep=' | ') for d in compare(load(sys.argv[2]), load(sys.argv[3]))]" $S src.jsonl wit.jsonl` Look at those places in the page picture and decide.
4. Continue with SKILL.md step 2; a book that needed no edits is verified with an empty ledger file. A model reading a page can "tidy" a sentence without noticing, and two
   readings may tidy it the same way, so also check a few random paragraphs of each packet against the picture.

One agent working alone should transcribe, then go through every page again against an enlarged picture. Tesseract
in any Latin-script language is still a useful check that no word is missing, though not of the diacritics. In a test
on five clean pages a single reading had every word right; poor scans will do worse.

**Only some pages of a book:** keep notes whose marker is not on the pages as ordinary paragraphs with their numbers. Review the proposed note edits before applying them. Keep a marker
without its note as `¹ ² ³`. Say in the message that the excerpt starts or stops in the middle.

## Route B: OCR
- **Tesseract** needs the language data for the book (`tesseract --list-langs`; Polish is `pol`). If the project contains `.tools/tessdata/pol.traineddata`, use `tesseract --tessdata-dir "$PROJECT/.tools/tessdata" PAGE.png stdout -l pol` with PROJECT set to the absolute repository root. Its text
  has the usual OCR errors, so treat it as `ocr_text`.
- [PDF Craft](https://github.com/oomol-lab/pdf-craft) can export Markdown or EPUB. Use the
  [installation guide](https://github.com/oomol-lab/pdf-craft#installation) for the current requirements.
  The documented Python route uses Python 3.11–3.13 and Poppler. Local OCR requires
  `python -m pip install "pdf-craft[local]"`, a compatible NVIDIA GPU, CUDA-enabled PyTorch,
  sufficient VRAM and model files. **Local PDF Craft is untested here.** Remote OCR needs an
  explicitly configured service. Even with local OCR, remote translation or contents analysis
  can send book text off-device. Ask before downloading models or transmitting pages or text.
  Pilot five pages against the images. Keep the raw output, convert Markdown to paragraph-per-line
  UTF-8 text with inline italics, and continue through extraction and ledger verification.
