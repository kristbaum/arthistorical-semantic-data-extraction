# §3 Text rules (3.1–3.10, 3.14)

The body rules. Read once per session before the first edit list; look things up by § afterwards.

The `{{Artikel …}}` template is copied **byte for byte**. Only the body is
edited. Rules 3.1–3.7 are the original pass-2 prompt; the rest go further.
(§3.10 "abbreviations … separate, later pass" means: never *expand* them in
the text. Tagging them with `{{Abk|…}}`, §3.12, is not an expansion.)

## 3.1 Line breaks (pass-2 rule 1)
Join paragraphs broken by the column layout into running text. Rejoin
hyphenated words (`Chrono-gramm`, `Moos¬müller` → `Chronogramm`, `Moosmüller`)
but keep real compound hyphens (`Hell-Dunkel-Kontrasten`, `Barock-Stuck`).

## 3.2 Punctuation (pass-2 rule 2)
- Add a missing sentence-final period.
- Dashes: `–` (en dash) for parenthetical dashes and for ranges:
  years `1759–67`, pages `S. 203–07`, Bible verses `Tob 11,13–15`, field
  ranges `D–G`, `B–C`. Leave hyphens in compounds.
- Quotations `»…«`, nested `›…‹`. Convert stray `"…"`/`„…“` to `»…«`.
- `×` (not `X`/`x`) between dimensions: `7,95 × 4,75 m`.
- Restore lost `†` and `*` in life dates: `(*1735 München †1791 München)`,
  `(Profeß 1758 †1797)` — check the Surya page, which usually kept them.
  No space after the sign, also before »um«: `*um 1715`, `†nach 1780`.
- `finalize.py` (via `src/articles/postprocess.py`) already turns `—` and a
  spaced ` - ` into ` – `, `<sub>1-4</sub>` into `<sub>1–4</sub>` and
  `A<sub>1</sub>–4` / `A<sub>1</sub>–<sub>4</sub>` into `A<sub>1–4</sub>`, and keeps
  a spaced ellipsis `. . .` — no need to edit those by hand. It also puts
  the en dash into unspaced year ranges (`(1746-1759)`, `1737-70`), page
  ranges after `S.` and verse ranges (`Mt 16,18-19`).
  It also drops the space after `*`/`†` before a year (`(* 1679 † 1754)` →
  `(*1679 †1754)`, `*um 1728`).
- Spaces: `z. Z.`, `z. B.`, `S. 334 f.`, `Bd 1` (as printed — the book writes
  `Bd` without a period), no space before `,.;:!?`, one space after.

## 3.3 Befund: Maße as a table (pass-2 rule 3)
Only when there is more than one measurement line. Keep the label line
(`'''Maße:'''` or `'''Maße (lichte Maße):'''`) before the table.
```
'''Maße:'''
{| class="wikitable"
|-
! Bereich !! Höhe !! Maße
|-
| A || 3,70 m || 1,80 × 1,80
|-
| B–C || 3,10 m || 1,95 × 2,15
|}
```
Add a column only when the data needs it (`Stich` for domes, `Bemerkung` for
trailing text like `Durchmesser` or `im Lichten`). A measurement that was
split across lines or pages belongs in one row. No other part of Befund
becomes a table.

## 3.4 Field identifiers (pass-2 rule 4, extended)
- Letter + number → subscript: `A1` → `A<sub>1</sub>`, `D1-4` →
  `D<sub>1–4</sub>`, `G1` → `G<sub>1</sub>`. Applies everywhere: Befund,
  Beschreibung, running text, captions. Do not double-format existing `<sub>`.
  `finalize.py` does this itself (`subscript_identifiers()` in
  `src/articles/postprocess.py`) for every letter the article already uses as
  a field — subscripted somewhere or opening an entry (`A1 Petrus`) — outside
  the bibliography, file names and templates. Don't spend edits on it; only
  subscript by hand what it cannot know: a field letter that occurs nowhere
  else, Transkribus letters (`Ai`, `Az`), `A<sup>3</sup>`. Letter ranges
  (`Ba-c` → `B<sub>a–c</sub>`) are converted when the article already writes
  that field with a letter subscript or opens two of its entries with them
  (`Ba …`, `Bb …`); Roman ones (`UI-IV` → `U<sub>I–IV</sub>`) when the
  article has one `U<sub>I</sub>` already (not inside quotations or caps
  inscriptions).
- Plain letters (`A`, `B`, `W`) stay plain.
- An entry that opens a description paragraph gets its ALL-CAPS title in
  bold: `D '''DER TEICH BETHESDA''' Im Mittelgrund …`,
  `A<sub>1</sub> '''HIMMELFAHRT CHRISTI''' …`. `check_headings.py --apply`
  bolds the caps run after an entry head itself (`TITLE` lines; also after
  a `{{Entität|A|…}}` head) — check the end of each bold run, and bold by
  hand what it leaves (a title with a lower-case word inside).
- Each such entry starts its own paragraph. If two entries were run together
  (`… Bibliothek. D<sub>3</sub> Abluor non Obruor …`), split them.
- A standalone caps line that introduces a group (`EMBLEME.`, `STUCK`,
  `ORNAMENTMALEREI`) becomes `=== Embleme ===` (title case, no period).
- An emblem lemma or Latin inscription that opens an entry in caps
  (`A<sub>1</sub> MATREM ASTRA SOLUMQUE CANUNT. …`) is bolded like a caps title,
  with its own period inside the bold.

## 3.5 Quellen und Literatur as bullets (pass-2 rule 5, extended)
One `* ` bullet per entry. `finalize.py` puts a bullet on every line of the
section (any `== …Literatur… ==` / `== Quellen … ==` heading, also
`Spezialliteratur zum Gang`), so you only need to split run-together entries onto their own lines
(and leave label lines like `Zum Bauwerk:` alone). It also splits before a
known short title that follows a finished entry (`… Capitulum 12.
Braun-Augsburg, …`, `KDB`, `Dehio`, `Mayer-Westermayer`, `Thieme-Becker`). Unprinted sources
(archives) come first, as in the
book. Entry boundaries: an author name (`Gruber, Max, …`), a known short
title (`Mayer-Westermayer`, `KDB`, `Thieme-Becker`, `Dehio`), or an archive
siglum (`BHStA`, `StAM`, `AEM`, `PfA`, `HStAM`, `BayHStA`, `KAM`, `StadtA`).
A run like `… Fasz. 15 A und 15 B StAM, LRA 34569; 34583.` is two entries:
`BHStA …` and `StAM, LRA 34569; 34583.` Sub-lists headed `Zum Bauwerk:` /
`Zur Ausstattung:` stay as label lines with their bullets below.

## 3.6 Signatures (pass-2 rule 6)
Remove the author initials at the very end (`C.B.`, `H.B.`). The authors are
in the template already.

## 3.7 Keep existing markup (pass-2 rule 7)
- `[[File:…]]`: filename and `thumb` never change. The caption follows §3.11.
  Only exception: images of a series move into a `<gallery>` (§3.11
  "Series"), where they lose the `[[…|thumb|` wrapper but keep filename and
  caption.
- Do not rename `== headings ==` except for plain OCR errors
  (`== Befnnd ==` → `== Befund ==`). The book's own titles (`== Beschreibung ==`
  in early bands vs `== Beschreibung und Ikonographie ==`) stay as they are.
- Keep `<sub>`, `<sup>`, `'''…'''`, `<br>` inside quotations, `{{…}}`.
- Don't add italics: the book's italic inscriptions and Latin stay plain
  text (keep `<i>…</i>` or `''…''` only where the formatted text has it).
- Remove OCR garbage (meaningless character/number runs).

## 3.8 Page-break and layout debris (new)
- **Running page headers**: a line that is only a place name in caps
  (`ASCHERING`, `ANDECHS`) or a leftover `<!-- header: … -->` sits where a
  page broke. Delete it and join the sentence it interrupted
  (`… kein symbolischer Verweis ASCHERING vorhanden ist` → `… Verweis
  vorhanden ist`). Also delete bare page numbers and footer lines.
- **Sentences split by an image or page break**: rejoin them and move the
  `[[File:…]]` line to where §3.11 puts it.
- **Citation split across lines or pages**: join the halves, but keep the
  printed form — a citation inside an inscription is part of the quotation:
  `Luc: 10. U` + `34. wiedergegebene` → `Luc: 10. V: 34. wiedergegebene`
  (Klosterapotheke p007: the scan shows italic `V:` = Vers, the OCRs read
  `U`/`O:`). Crop the spot (§2.1) before normalising anything.
- **Headings left over from splitting** (main task 1): the articles were cut
  from the volumes automatically, and the cut often kept a heading that
  belongs to the neighbour — the next article's place or title as the last
  line (`== HAGNBERG ==`, `== LUSTHAUS IM NACHMALIGEN HOFGARTEN ==`,
  `== Filialkirche St. Katharina ==`), the article's own place repeated as a
  heading at the top (`== WIES bei Steingaden ==`), or a book-part title
  (`== EINGEMEINDETE VORORTE ==`, `== ANHANG VERLORENE DECKENMALEREIEN ==`,
  `== NICHT HÖFISCHE BAUTEN ==`). Delete the heading and log `LEFTOVER`.
  The same for the article's own sub-title as a bare heading at the top
  (`== Kalvarienberg ==`); a first line that names the building in running
  text (»Sakristei der Filialkirche St. Laurentius, …«) is the lead and stays.
  `check_headings.py` lists the candidates (§3.14).
- **Text or images from a neighbouring article** (the head of the next
  lemma, the tail of the previous one — often right after such a leftover
  heading —, a neighbour's photo; lint: `FOREIGN-CROP`, unless both share the
  spread) — **move** them to the article they belong to, never delete them.
  Check on the overview that they really belong there (a floor plan or a
  photo on the shared spread is often the article's own — Iffeldorf p008
  img001). Then record the move; it takes the block out of this article:
  ```bash
  S=.claude/skills/clean-cbd-skill/scripts
  cat > "$SCRATCH/block.txt" <<'EOF'
  <the lines exactly as they stand in the FROM article>
  EOF
  uv run python $S/move.py add "$TARGET_ROOT" "$SRC_FROM" "$SRC_TO" "$SCRATCH/block.txt" \
      --note "Literatur of Haunshofen, printed at the top of p004"
  ```
  The ledger `{target}/_moves.jsonl` tells `check_preservation.py` that the
  block left FROM and arrives in TO (no false »words/images lost/added«), and
  `move.py` writes a `MOVED` entry into both report parts. Then **place** it
  in TO with an ordinary edit, following the rules for its kind (a
  Literatur paragraph into TO's empty `== Quellen und Literatur ==`, as
  bullets; an image after its entry with its caption, §3.11; a paragraph at
  its place in reading order):
  - TO already cleaned: `apply_edits.py` on the cleaned TO file (in place),
    `finalize.py`, then `move.py check "$TARGET_ROOT"` — the move must show
    `done`. TO keeps its done stamp.
  - TO not cleaned yet: leave it; `prepare.py --target` shows the cleaner of
    TO a `MOVE-IN` line with the block to insert (and the cleaner of a FROM
    article not yet cleaned a `MOVE-OUT` line — remove the block there).
  - The neighbour already holds the same text (its cleaner restored it from
    the OCR): record the move anyway, nothing to insert — `move.py check`
    sees it as placed (Hohenfurch → Haunshofen).
  - A move recorded by mistake: `move.py remove "$TARGET_ROOT" N` (N from
    `move.py list`) drops it from the ledger and both report parts; never
    edit `_moves.jsonl` by hand. Put back by hand what it already removed.
  Moves are only between articles of the same band. Content whose home you
  cannot decide stays where it is and is logged `FOREIGN`.
- **The book's list of buildings of a place** at the top of the first article
  (»Kapelle Maria-Eich Pfarrhof S. 76«): if the place has its own overview
  article (Band01 »Andechs, Ehem. Benediktinerabtei«), it belongs there and is
  formatted as a list; otherwise it is navigation the wiki provides anyway —
  delete it and log `LEFTOVER`.

## 3.9 Section labels (new)
`check_headings.py --apply` fixes the plain cases (`Erhaltungszustand:` →
`'''Erhaltungszustand:'''`, `'''Maße'''` → `'''Maße:'''`) and lists labels that
lost both bold and colon (`NOLABEL`). The rule:
The inline labels are bold with the colon inside, content on the same line:
`'''Patrozinium:'''`, `'''Zur Geschichte:'''`, `'''Zum Bauwerk:'''`,
`'''Auftraggeber:'''`, `'''Autor und Entstehungszeit:'''`, and inside Befund
`'''Träger der Deckenmalerei:'''`, `'''Rahmen:'''`, `'''Technik:'''`,
`'''Maße:'''`, `'''Erhaltungszustand und Restaurierungen:'''`. Fix OCR-broken
labels (`Auftragqeber`, `Zum Bauwcrk`) and labels that lost their bold.
Some early articles print just `Erhaltungszustand:` — bold it, don't extend it.
Each Befund label starts its own paragraph (a blank line between them —
single line breaks are joined by MediaWiki). Labels run into the previous
line (`stuckierte Flachdecke Rahmen · Stuckprofil`, `Öl auf Leinwand Maße: …`,
`… 1,60 × 1,00 Erhaltungszustand und Restaurierungen: Das …`) are split off (`check_headings.py` lists them as `RUNIN` when the article has the label nowhere in bold).
Do not add a label the article lacks and do not reorder sections.
Befund lines that are OCR garbage (`T-1 1 F 1 1 1 cemin. Tresno, poryentom
Mala …`) are rebuilt from Transkribus and checked on a crop.

## 3.10 OCR word errors (new)
Fix letters the OCR misread when the right word is certain — from context
plus at least one of the OCR sources: `rn`↔`m`, `l`/`I`/`1`, `ii`→`ü`,
`c`↔`e`, `fi`/`ff` ligatures, `ſ`→`s`, split words (`Stichkap pen` →
`Stichkappen`), glued words (`imChor` → `im Chor`).
Chronograms are deliberate mixed case (`P. FeLIXpharMaCopaeVs`) — leave them.
A chronogram's capitals must add up to the year the book prints with it:
`chronogram.py --file "$TARGET"` checks every one before a `(= YYYY)` (also `(= 1786, zitiert …` and `« = 1076)`), and
`chronogram.py "DVLCe LIgnVM …" --year 1779` a single one (`--file` also
tries the whole run back to the previous `(= YYYY)`, »Chronogramm«, a colon
or the paragraph start, without field references like `(D<sub>1</sub>)`, so
chronograms spread over commas, dashes or captions add up). A mismatch points
to a misread letter (I/l, C/G, V/U) — fix it from the other OCR or a crop; if
the print itself does not add up, keep it and log `CHECK`.

**Never touch** — even if it looks wrong:
- the authors' 1976–2010 orthography (`läßt`, `Profeß`, `daß`, `Jh.s`),
- quotations from sources: Latin, Baroque German, inscriptions, archival
  spellings (`Churcöllnischen Hofmallern`, `Kürchen`, `bezalt`) — only fix a
  quote if an OCR source shows a different reading,
- abbreviations (`KDB`, `Bd`, `fl.`, `frdl. Mitt.`) — expanding them is a
  separate, later pass,
- names, dates and numbers, unless an OCR source or the scan proves the
  misreading. Even an implausible printed date stays as printed — log it
  instead (Band01 Adelshausen: »Fresken von 1795« by Anwander, †1770).

## 3.14 Headings: formatting only (new)

Main task 2. Section headings vary a lot across the volumes (*Beschreibung und
Ikonographie*, *Bildabfolge*, *Darstellung*, *Ikonologie*, room headings …);
the variants are the authors' structure and **stay as printed** — the
deckenmalerei-lab skill reads them through a lookup table. Only formatting
changes are allowed:

- **Painting entries that came out as headings** (about 250 in the corpus):
  `== A AUFFINDUNG DER GEBEINE DES SELIGEN RATHARD ==` becomes the entry
  paragraph `A '''AUFFINDUNG DER GEBEINE DES SELIGEN RATHARD''' <text>` (§3.4).
  `check_headings.py --apply` does this, joining the following text line.
- **Group heads with an identifier range** (`== A<sub>1</sub>-<sub>4</sub> EMBLEME ==`)
  become a paragraph of their own: `A<sub>1–4</sub> '''EMBLEME'''` (range with an
  en dash inside one `<sub>`); the member entries `A<sub>1</sub> …` follow as
  separate paragraphs. `--apply` does this and never joins an entry head onto
  it. `finalize.py` marks the group head as one painting (`titel=Embleme`).
- **Labels** without bold or colon (§3.9) — `--apply` for the plain cases.
- **Caps headings** inside the article (`CAPS`): a running header
  (`== STADT FREISING ==`, `== WIES BEI STEINGADEN ==`) is deleted like any
  running header (§3.8); the title of a group of entries
  (`== PAULUSFOLGE ==`, `== GLORREICHER ROSENKRANZ ==`) becomes
  `=== Paulusfolge ===` (§3.4). Decide by the scan or the context.
- **Room-group heads inside a section** (palace articles: `Erdgeschoß`,
  `Obergeschoß`, `Erstes Vorzimmer` inside *Befund* or *Beschreibung*), and
  scene titles printed as their own line inside one large entry, become
  `=== Title ===`, never `==` (a `==` ends the section early). Keep the
  printed wording.
- **Leftovers from splitting** (`LEFTOVER`): delete (§3.8). This includes the
  book's running header / part line `LANDKREIS TRAUNSTEIN · GRASSAU`,
  `STADT FREISING` — with or without `== ==`, also glued to the start of a
  text line (remove it and join the text).
- **Label alone on its line** (`LABELONLY`): join its text onto it by hand
  when the text below is really that label's content; `--apply` itself only
  adds the blank line between Befund labels on consecutive lines.
- **Empty section at the end** (`EMPTY`): its text is usually missing from the
  OCR or sits elsewhere — find it; never delete the heading on a guess.
- A section title the book prints bold and run-in at the start of a
  paragraph (`'''Ikonographie''' Die Deckenbilder …`, Perchting) becomes a
  heading `== Ikonographie ==` with the text below it, as in the rest of
  the corpus (log `LAYOUT`); labels like `Ergänzungen zur Ikonographie:`
  with a colon stay labels.
- An OCR slip in a section name (`Ikonologi`) is corrected like any OCR error;
  `--sections` lists names outside the known variants.

Never rename, merge, reorder or add a section, and never turn a room heading
into a label or vice versa.

```bash
uv run python .claude/skills/clean-cbd-skill/scripts/check_headings.py "$SRC"            # plan (step 1)
uv run python .claude/skills/clean-cbd-skill/scripts/check_headings.py "$TARGET" --apply # safe fixes (step 3)
```

## Gotchas

- The `<sub>` range uses an en dash: `D<sub>1–4</sub>`, not `D<sub>1-4</sub>`.
- `== Quellen und Literatur ==` in early bands, where the book prints just
  `Literatur`, comes from an earlier normalisation step — keep it, don't
  revert it.
- A page break inside a hyphenated word can come out as a finished word plus a
  stray fragment at the top of the next paragraph:
  »… bezeichnen.« / »nen (Ripa, s. v. perfidia); …« → »… bezeichnen (Ripa …«.
  A paragraph that starts with a lowercase fragment is the sign.
- `postprocess()` once ate the spaces before `!!` in wikitable headers. That is
  fixed now, but if a table header ever comes out as `! Bereich!! Höhe`,
  check `_SPACE_BEFORE_PUNCT_RE` in `src/articles/postprocess.py`.
