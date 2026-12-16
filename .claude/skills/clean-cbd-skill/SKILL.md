---
name: clean-cbd-skill
description: "Use when asked to clean, correct, proofread or finish formatting CbDD articles (Corpus der barocken Deckenmalerei) from data/formatted/ — one article, a list of lemmas, or a whole band — and write the result to a target folder. Goes beyond the run_pass2 LLM prompt: fixes OCR errors by cross-checking both OCR sources, removes running headers and page-break debris, rejoins split sentences, normalises section labels, Befund tables, identifiers (A<sub>1</sub>) and bibliographies, locates every image on the page scan to fix its position and restore lost captions, removes headings left over from splitting the volumes, normalises heading and label formatting, marks building, rooms, persons and paintings with {{Entität}} (with a stable id for the Wikidata link), marks every inscription with {{Inschrift}}, tags the non-obvious abbreviations with {{Abk}}, and verifies nothing was lost. Opens the scan only where the OCRs contradict each other or the layout is in doubt. Trigger on 'clean this article', 'fix Band05', 'pass 2 by hand', 'proofread the CbDD text'."
---

# Clean CbDD articles

Turns an article from `data/formatted/{Band}/{Lemma}.wiki` into the cleanest
faithful MediaWiki text possible. It starts from the pass-2 prompt in
`src/run_pass2.py` (`PROMPT_TEMPLATE`, rules 1–7) and adds everything else that
can be fixed by reading the text against its sources. For the band/chunk/page
file layout and the page-comment metadata, see `AGENTS.md` in the repo root.

**The prime directive: this is an edition of a printed book.** Correct what the
OCR and the layout broke; never change what the authors wrote. No new content,
no paraphrase, no modernised spelling, no expanded abbreviations.

**Main tasks**, beyond the OCR fixes:
1. **Remove what the splitting left behind**: headings of the neighbouring
   article, book-part titles and running headers (§3.8).
2. **Normalise headings and labels, formatting only** (§3.9, §3.14): bold and
   colons, painting entries that came out as headings. Never rename a section.
3. **Images**: captions, positions, galleries (§2.2, §3.11).
4. **Markup for the data**: `{{Entität}}` for building, people, rooms and
   paintings (§3.13), `{{Inschrift}}` for every inscription (§3.15), `{{Abk}}`
   for the book's shorthand (§3.12).

## Where the rules are

The rules live in `references/` (paths relative to this skill's folder).
Read a file when the procedure (§4) reaches it, not all up front. The §
numbers are stable: scripts and reports cite them.

| § | File | Read |
|---|---|---|
| 2, 2.1 | [references/sources.md](references/sources.md) | first article of a session: OCR sources, `ocr_diff` / `check_support` / `consensus` output, when and how to look at the scan |
| 2.2, 3.11 | [references/images.md](references/images.md) | every article with images: captions sheet, overview, recrops, caption/position/gallery rules |
| 3.1–3.10, 3.14 | [references/text-rules.md](references/text-rules.md) | once per session before the first edit list: punctuation, Maße table, identifiers, bibliography, debris and moves, labels, OCR words, headings |
| 3.12 | [references/abbreviations.md](references/abbreviations.md) | before step 7 |
| 3.13 | [references/entities.md](references/entities.md) | before marking persons/rooms (step 3) and checking `titel` values |
| 3.15 | [references/inscriptions.md](references/inscriptions.md) | before step 6 |
| — | [references/lint.md](references/lint.md) | when `prepare.py` prints a lint code |
| 5 | [references/report.md](references/report.md) | the report tags (summary below) |
| — | [references/parallel.md](references/parallel.md) | only the orchestrator of a run over more than ~5 articles or with subagents |

---

## 1. Settle the job before touching anything

1. **Input**: a lemma, a list of lemmas, a band (`Band05`), or all bands.
   Resolve to paths with the shared helpers (`iter_formatted_articles`,
   `parse_article_file` from `src/articles/helpers.py`, see `AGENTS.md`).
2. **Target folder**: the user names it. If they did not, ask (one question,
   suggest `data/cleaned/`). Output mirrors the input tree:
   `{target}/{Band}/{Lemma}.wiki`. Never write into `data/formatted/` unless the
   user explicitly names it as the target.
3. **Skip** articles with a non-empty `|Meta=` (Register, Vorwort, Malerliste …)
   unless the user asks for them; they need different rules.
4. **Resume**: an article is finished only when its report part
   `{target}/_report_parts/{Band}/{Lemma}.md` carries a `<!-- done: … -->`
   stamp. Skip those unless the user says to redo. A `.wiki` in the target
   **without** a done stamp is an interrupted run: clean it again from the
   source (`prepare.py --target` lists it as pending). Check a target with
   `report.py status "$TARGET_ROOT"`.

For more than ~5 articles, work one article at a time; offer to fan a large
run out over subagents only if the user wants that, and then read
`references/parallel.md` first.

### Work quietly

The user reads the report and the final summary, not a running commentary.
- **No narration between tool calls.** Don't announce each step, don't explain
  decisions that go by the rules, don't restate what a script printed.
- **Never echo article text, diffs, edit lists or script output** into chat.
  Findings go into the article's report part (§5), nowhere else.
- **Progress**: at most one short line per finished article
  (`Aich — done, 4 report entries`). For runs over ~5 articles, one line per
  band instead.
- Speak up mid-run only to ask the target-folder question, or when something
  blocks the run (a script crashes, a source is missing, a
  `check_preservation.py` FAIL you cannot fix).
- Keep shell output small: pipe long outputs through `tail`/`grep` when you
  only need the result lines.

---

## 4. Procedure per article

`S=.claude/skills/clean-cbd-skill/scripts`, `$SRC` = the formatted article,
`$TARGET` = its file in the target, `$SCRATCH` = your scratch directory.

0. **Open the report part** (writes the heading and a start stamp, and discards
   a part left over from an interrupted run):
   ```bash
   uv run python $S/report.py start "$TARGET_ROOT" "$SRC"
   ```
1. **Gather everything in one call:**
   ```bash
   uv run python $S/prepare.py --target "$TARGET_ROOT" --band {Band}   # next article not yet cleaned
   uv run python $S/prepare.py "$SRC"                                 # a given one
   ```
   It prints the body with line numbers (blank lines as a bare number:
   reproduce them in `old` blocks, or better, copy those from the file),
   `check_headings.py` (§3.14), `ocr_diff.py` without the ORDER lines,
   `check_support.py` (and `--missing`: dropped OCR text), `consensus.py` (§2), a **lint** section
   ([references/lint.md](references/lint.md)) and, if the article has images,
   `page_images.py` (§2.2). Then read the captions sheet. For long articles,
   redirect the output to a scratch file and Read it.
   `find_sources.py --grep` gives the full readings of one spot when the diff
   context is too short.
2. **Decide which spots need the scan** (§2.1): usually none or a few per
   article. Use the overview for layout and a crop for small print.
3. **Edit the body** by §3.1–3.11 and §3.14, and mark persons and rooms
   (§3.13), as a **list of exact replacements** applied to a copy of the
   original. Never retype the article. Writing out text is the largest cost
   of the whole skill (output tokens), and the edits are a fraction of the
   article. Typical edits: move an image line (delete it in one edit, insert
   it after its entry in another), fix a caption, rejoin a sentence split by
   an image, bold an entry title, build the Maße table.
   Write the edits to a scratch file, then apply. If one edit fails,
   fix that block in the file instead of resending the list. Chain the
   following steps with `&&`:
   ```bash
   cat > "$SCRATCH/lemma.edits" <<'EOF'
   <<<
   Kapitelle und

   [[File:Band01_chunk008_p010_img001.jpg|thumb|A Ausschnitt Westseite: Sturz der Häretiker]]

   Balustraden
   ===
   Kapitelle und Balustraden
   >>>
   <<<
   @@L97-105@@
   ===
   <replacement for lines 97–105 of SRC>
   >>>
   EOF
   uv run python $S/apply_edits.py "$SRC" "$TARGET" "$SCRATCH/lemma.edits" \
     && uv run python $S/check_headings.py "$TARGET" --apply \
     && uv run python $S/finalize.py "$TARGET" \
     && uv run python $S/check_headings.py "$TARGET" --apply \
     && uv run python $S/check_preservation.py "$SRC" "$TARGET"
   ```
   - Each `old` must occur exactly once (add context until it does). It is
     matched against the **article**, not the diff output: copy it from the
     article text, because the diff shows Surya's reading.
   - `@@L97-105@@` as the whole `old` stands for those lines of SRC as
     `prepare.py` numbers them (exact, trailing spaces included). Use it in
     the first edits, before others shift the text. A range whose text stands
     twice is matched at its own lines. Range and text blocks mix freely.
   - **Images by token, never typed out**: `@@IMG p017_img003@@` as the
     whole `old` is that image's `[[File:…]]` line (empty `new` deletes it);
     in a `new`, `@@IMG p017_img003@@` re-inserts the line as SRC has it,
     `@@IMG p017_img003|A<sub>1</sub> Petrus@@` writes it with that caption,
     `@@GAL p017_img003|A<sub>1</sub> Petrus@@` writes a gallery line,
     `@@IMG p017_img003|@@` (bare `|`) writes it without a caption. A
     move is a delete edit plus the token in the edit after its entry, in
     either order (a re-inserted line never counts for the delete). Images
     moved in by `move.py` (MOVE-IN) work as tokens too.
   - An empty `new` deletes the block (a deleted `@@L…@@` range takes its
     blank-line gap with it). Edits apply in order; if any fails,
     nothing is written, and the closest article line is printed.
   - `WARN … range overshot?` means an `@@L…@@` replacement keeps few words of
     a long line in its range (a paragraph dropped by a wrong range). Check it.
   - The template is never touched. A stretch of raw, unjoined OCR (lines with
     `¬`) is replaced as one block. Only an article that needs rewriting
     throughout is written out in full.
4. **Finalize** (deterministic cleanups, bibliography bullets, building and
   painting templates with ids, §3.11/§3.13). The chain above already runs it.
   It is idempotent, so re-run it after any caption fix. Check the automatic
   `titel` values (`entities.py FILE.wiki` for a dry run).
5. **Verify** with `check_preservation.py "$SRC" "$TARGET"` (or
   `--orig-root data/formatted --clean-root {target} --band {Band}` for a
   run), then `check_support.py "$TARGET"` (must print `[OK]`):
   - `FAIL` (template changed, image lost or added, length off by >25 %) must
     be fixed. The exception is a length FAIL from text you removed on purpose
     (invented text, a duplicated neighbour paragraph) and logged.
   - Restored crops show as `WARN images restored from the Surya page`, new
     cuts as `WARN images newly cut from the scan`, not FAIL.
   - `WARN images reordered` is expected when §3.11 moved images. Confirm each
     move follows a caption identifier or the printed reading order.
   - Every word or number in `CHECK` lost/added must be explained by a rule
     (removed header, signature, rejoined hyphen, OCR fix, restored caption).
     Anything else is a mistake: restore it.
6. **Mark the inscriptions** (§3.15, [references/inscriptions.md](references/inscriptions.md)):
   ```bash
   uv run python $S/inscriptions.py "$TARGET"            # numbered candidates
   uv run python $S/inscriptions.py "$TARGET" --wrap 1,3:de:Bei,5-7 [--text "…|la|Lemma"]
   ```
   Each candidate shows the guessed `sprache`, `typ` and `jahr`. Check them
   and correct only what is wrong, behind a colon after the number.
7. **Tag the abbreviations** (§3.12) and review every `SUSPECT` line. Unwrap
   false matches by hand and don't run the tagger again:
   ```bash
   uv run python $S/tag_abk.py "$TARGET" --apply \
     && uv run python $S/check_preservation.py "$SRC" "$TARGET"
   ```
   The result must be `[OK]` or unchanged from step 5. `finalize.py` may be
   re-run afterwards, but edits must then match the tagged text
   (`{{Abk|LHs}}`, not `LHs`).
8. **Report and stamp.** Append the report entries (§5) to the part, then,
   only when every check passed or its exception is logged:
   ```bash
   uv run python $S/report.py done "$TARGET_ROOT" "$SRC"
   ```
   This is the last step. Without the stamp the article counts as
   interrupted and is cleaned again on the next run.

---

## 5. Report (summary — tags and examples in [references/report.md](references/report.md))

- One part per article, `{target}/_report_parts/{Band}/{Lemma}.md`, only for
  what a human must look at. Append with `cat >> "$PART" <<'EOF'`. For a part
  already stamped done, use `report.py add "$TARGET_ROOT" "$SRC" "SLIP p003: …"`.
- One line per finding: `- TAG pNNN: what — what you did`. Pick the most
  specific tag: `SLIP` `OCR` `LAYOUT` `SCAN` `RESTORED` `CAPTION` `NOCAPTION`
  `GALLERY` `LEFTOVER` `ENTITY` `ABK` `INSCRIPTION` `RECROPPED` `ADDED`; the
  human to-do tags are `MISSING` `BADCROP` `LOWMATCH` `UNSURE` `FOREIGN`
  `TODO`. Use `CHECK` only for what fits nowhere else or was left as printed.
  `move.py` writes `MOVED` itself.
- Never edit the `## {Band} / {Lemma}` heading or the stamps, never write
  notes into the article, never edit `_cleaning_report.md`. It is built by
  `report.py build "$TARGET_ROOT" --apply` after the last article of a run.

Finish with a short summary to the user: articles cleaned, skipped (meta /
finished), interrupted, failed checks, the number of report entries, two or
three numbers from the statistics, and the path to the report.

---

## Gotchas

- Run Python via `uv run python` (no bare `python` on this machine).
- Band directories with parts: `Band03-1`, `Band12-2`; their template `Band=`
  values are `31`, `122`.
- Preserve the trailing newline; files are UTF-8.
- Templates nest only as `{{Entität|{{Abk|LHs}}|…}}` or
  `{{Entität|{{Inschrift|…}}|…}}`, never the other way round.
- Deterministic rules you find yourself applying over and over belong in
  `src/articles/postprocess.py`. Suggest moving them there (see `AGENTS.md`).
