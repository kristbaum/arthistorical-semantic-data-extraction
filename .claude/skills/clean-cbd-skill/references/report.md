# §5 Report tags and the global report

Every article has its own report part
`{target}/_report_parts/{Band}/{Lemma}.md`, only for things a human must look
at. `report.py start` writes the heading and the start stamp; append the
entries below it (with `cat >> "$PART" <<'EOF'`), and `report.py done` adds
the done stamp last. `pNNN` is the **PDF page** (as in the image names), not
the printed page; in an article that spans chunks write `chunkNNN_pNNN`:

```markdown
## Band01 / Andechs, Ehem. Benediktinerabtei, Ehem. Klosterapotheke
<!-- started: 2026-12-02T10:04:11+01:00 -->
- LEFTOVER: last line »== HAGNBERG ==« (next article's place) — removed.
- CHECK p008: »F<sub>3</sub> ist kein Emblem« — the book probably means F<sub>4</sub>; left as printed.
- UNSURE p007: »Luc: 10. U 34.« — scan not readable at this spot.
- FOREIGN: last paragraph »G1 … Misere.« may belong to the next article.
- MOVED → Hagnberg: 1 image(s) »…« — photo of Hagnberg's fresco B (written by move.py).
- SCAN p008: »A<sub>4</sub>« (Surya) vs »Al« (Transkribus) — scan shows A<sub>4</sub>.
- CAPTION p011 img003: »Joseph W« → »W<sub>1</sub> St. Joseph« (from scan).
- NOCAPTION p012 img002: no caption printed.
- LOWMATCH p013 img001: not found on the scan (score 0.41) — position not checked.
- ABK p014: »Mal 3« is the noun, not Malachias — unwrapped.
- INSCRIPTION p009: »USQUE AD OCCASUM SEQUOR« — lemma of Zoller's emblem book, not painted here; left plain.
- RESTORED p023: »… das bedeutendste Heiltum von Andechs. Sie ist mit einem …« — line dropped by Surya, from Transkribus.
- MISSING p024: photo »S<sub>4</sub> Hl. Michael« has no crop.
- BADCROP p024 img002: crop cuts across two cartouches and the text.
- RECROPPED p015 img006: crop cut into A<sub>4</sub> — re-cut to A<sub>3</sub> alone (R3).
- ADDED p008 img101: »B<sub>1</sub> Abigail« — cut from the scan, gallery after B<sub>2</sub>.
- SLIP p009: signature »Mathee Gindter« restored (pass 1: »Mattheus«).
- OCR p009: »Ornamenstuckrahmung« → »Ornamentstuckrahmung« (Transkribus).
- LAYOUT p012: page-break fragment »nen (Ripa …« rejoined to »bezeichnen (Ripa …«.
- ENTITY: »Saal« marked as Raum for the Langhaus (fresco A).
- TODO: the book prints »KIRNBERG«, the lemma says »Kienberg« — template left unchanged.
<!-- done: 2026-12-02T10:17:52+01:00 -->
```

**Pick the most specific tag** — the statistics are counted from them:
`SLIP` (pass-1 LLM change reverted: year, name, spelling, inserted word,
invented heading), `OCR` (misread word fixed from the other OCR), `LAYOUT`
(running header, page-break fragment, label run into a line, entry made a
heading, duplicated text), `SCAN` (anything settled on the scan), `CHECK`
only for what fits nowhere else or was left as printed. A crop problem you
fixed with `recrop.py` is `RECROPPED` (was BADCROP) or `ADDED` (was
MISSING), never both for one picture. `INSCRIPTION` only for a doubtful inscription call (§3.15); routine wraps are not logged. `TODO` for a fix a
human must make outside the text (wrong lemma, `|Ort=`, `|Chunk=` or other
template field, a source page missing) — the skill never changes the template
itself. The entries tagged `MISSING`, `BADCROP`, `LOWMATCH`, `UNSURE`,
`FOREIGN` and `TODO` are repeated in the global report as the to-do list for
humans, so write them so they can be acted on without opening the article
(page, image, what is wrong). `move.py add` writes the `MOVED` entries into
both parts itself — don't add your own. Never edit the `## {Band} / {Lemma}` heading or
the stamps by hand — `report.py` keys on them. To add an entry to a part
that is already stamped done (a late fix, a hint from another agent), use
`report.py add "$TARGET_ROOT" "$SRC" "SLIP p003: …"` — it inserts the entry
before the stamp.

Never put such notes into the article itself.

**Global report.** `{target}/_cleaning_report.md` is generated from the
parts — never edit it, never write findings into it. After the last article
of a run (and after merging a parallel run):
```bash
uv run python .claude/skills/clean-cbd-skill/scripts/report.py build "$TARGET_ROOT" --apply
```
It shows the run status (articles done / interrupted), the open items for a
human (the tags above, grouped, each linked to its part) and the statistics
over all finished parts: error kinds and tags with shares, and some insights
(captions fixed, LLM slips, scans used). Parts without a done stamp are left
out of the statistics.
