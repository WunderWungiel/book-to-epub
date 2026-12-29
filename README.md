# Book to EPUB

Turn a PDF, scan or damaged EPUB into a reflowable EPUB 3. The workflow preserves the source, logs corrections and checks the finished text by replaying the edits. It includes guidance for Polish books.

## Using the skill

Open this repository in an agent and ask “zrób mi z tego EPUB” or “convert this scanned book into a proofread EPUB”. Identify the source and any second copy to compare against. Working files go in `work/<book>/` and finished books in `Gotowe/`.

The shared [Agent Skill](.agents/skills/book-to-epub/SKILL.md) lives in [Codex’s repository discovery directory](https://learn.chatgpt.com/docs/build-skills). The [Claude Code project path](https://code.claude.com/docs/en/skills) is a relative symlink to the same folder. On hosts without symlink support or automatic discovery, point the agent directly to the shared SKILL.md and keep its sibling folders together.

## Choosing models

| Role | OpenAI example | Anthropic example | Other providers |
| --- | --- | --- | --- |
| Propose edits and independently check them | Luna | Sonnet | Fast model fluent in the book’s language |
| Lead the conversion and resolve disputes | Sol | Opus | Strong reasoning model for comparing evidence |

Choose available models in your agent host. These examples are suggestions, not API identifiers or automatic routing. Use separate contexts for the proposer and checker even when they use the same model. Scans need image input or local OCR.

## Local checks

Use Python 3.10+ with lxml, Pillow and Poppler utilities. For the final checks use EPUBCheck with a compatible Java runtime, plus calibre for rendering. The unit tests use synthetic fixtures.

```sh
python3 -I -m unittest discover -s .agents/skills/book-to-epub/tests
```

See the [eval cases](.agents/skills/book-to-epub/evals/README.md) for the private sample runs. Keep originals and generated books out of version control.
