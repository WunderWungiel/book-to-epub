# Book to EPUB

Turn a PDF, scan or damaged EPUB into a reflowable EPUB 3. The workflow preserves the source, logs corrections and checks the finished text by replaying the edits. It includes guidance for Polish books.

## Using the skill

Open this repository in an agent and ask “zrób mi z tego EPUB” or “convert this scanned book into a proofread EPUB”. Identify the source and any second copy to compare against. Working files go in `work/<book>/` and finished books in `Gotowe/`.

The shared [Agent Skill](.agents/skills/book-to-epub/SKILL.md) lives in [Codex’s repository discovery directory](https://learn.chatgpt.com/docs/build-skills). The [Claude Code project path](https://code.claude.com/docs/en/skills) is a relative symlink to the same folder. On hosts without symlink support or automatic discovery, point the agent directly to the shared SKILL.md and keep its sibling folders together.

For example, `$book-to-epub Zrób EPUB z „Tytuł”.` is enough in Codex. Add `Pełna korekta.` to request a full read even for clean source text. Reports follow your preferred language.

## Models and quota

The skill stays on your selected model. It asks before switching, increasing reasoning effort, using a paid service, launching extra agents or starting full manual proofreading or transcription. One approval can cover a bounded plan. For independent review, use separate contexts and a model fluent in the book's language. Scans need image input or local OCR.

A run limit controls the number of agent calls. Token and quota usage per call can vary. For a lower-cost workflow, ask for `Tylko lokalne narzędzia i kontrola wskazanych miejsc, bez dodatkowych agentów.`

## Local checks

Use Python 3.10+ with lxml, Pillow and Poppler utilities. For the final checks use EPUBCheck with a compatible Java runtime, plus calibre for rendering. For optional Polish OCR use Tesseract with the `pol` data installed system-wide or in `.tools/tessdata/`. The unit tests use synthetic fixtures.

```sh
python3 -I -m unittest discover -s .agents/skills/book-to-epub/tests
```

See the [eval cases](.agents/skills/book-to-epub/evals/README.md) for the private sample runs. Keep originals and generated books out of version control.
