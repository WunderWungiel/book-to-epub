# Book conversion evaluations

Supply private fixtures in each case’s ignored `files/` directory, using the names in `prompt.md`.
The original runs used an OCR-damaged EPUB excerpt with a longer PDF witness, pages 1–17
of volume 13, and five pages rendered as an image-only PDF. Use the same input for each pair.

1. For each case, create two empty working directories outside the project discovery tree.
   Run the case’s `place-files.sh` from each using its absolute path.
2. Give fresh sessions the prompt body and the same tools, model and budget. Load the shared
   skill only in the first session. Keep the second isolated from the skill and prior answers.
3. Save each EPUB, reply and change list under `<case>/{with_skill,without_skill}/outputs/`.
   Keep the prompt in `<case>/eval_metadata.json` under the `prompt` key for a skill-creator viewer.
4. Apply the criteria in `graders/` to both results. Run EPUBCheck and compare UTF-8 chapter
   text in spine order with the reference, separately checking notes, navigation and punctuation.
   Replaying the ledger checks the build but cannot detect missing text in the initial extraction.
   Keep the viewer and all inputs and outputs private under `work/`.
