# §2 Sources, OCR checks and the page scan

Read at the start of the first article of a session. `prepare.py` already runs `ocr_diff.py`, `check_support.py` and `consensus.py`; this explains their output and when to open the scan.

The formatted body is the base text. For any doubtful word, consult the
page-level sources the body was merged from:

| Source | Path | Character |
|---|---|---|
| Surya OCR (wiki) | `data/extracted/{Band}_chunk{NNN}/wiki/p{NNN}.wiki` | good layout, images, `†`/`*` usually kept; drops bold labels, `<!-- header: … -->` comments mark running heads |
| Transkribus OCR | `data/extracted/{Band}_chunk{NNN}/add_txt/{NNNN}_p{NNN}.txt` | custom-trained model, better letters and punctuation; keeps line breaks, `¬` hyphens, page header in line 1 |
| LLM pass 1 | `data/extracted/{Band}_chunk{NNN}/pass1/p{NNN}.wiki` | merged result — **the usual origin of LLM slips** (e.g. a changed year) |
| Page scan | `data/extracted/{Band}_chunk{NNN}/pages/{Band}_chunk{NNN}_p{NNN}.jpg` | the printed spread itself, 300 dpi; the final authority — but expensive to read, see §2.1 |
| Image crops | wiki `File:{Band}_chunk{NNN}_p{NNN}_img{NNN}.jpg`, cached in `data/cache/wiki_images/` | what each `[[File:…]]` shows; located on the scan by `page_images.py` (§2.2) |

`{NNNN}` is the same page number as `p{NNN}`, padded to 4 (`0010_p010.txt`).

**Find the pages with the helper**, don't work them out by hand:
```bash
uv run python .claude/skills/clean-cbd-skill/scripts/find_sources.py \
    "data/formatted/{Band}/{Lemma}.wiki"
# compare all readings of a doubtful passage (regex, case-insensitive):
uv run python .claude/skills/clean-cbd-skill/scripts/find_sources.py \
    "data/formatted/{Band}/{Lemma}.wiki" --grep "Fresken von \d+"
```
It matches the printed range (`|Originalseitenvon=`–`|Originalseitenbis=`)
against the `<!-- citation-page-top/bottom: … pNN -->` comments, lists every
PDF page with the paths of all four sources, and with `--grep` prints the
matching snippet from each OCR source side by side (matched across line
breaks, `<br>` and `¬` hyphenation, so multi-word patterns work). Facts behind it:
- Each PDF page is a **two-page spread** (e.g. `p010` = printed S. 18/19).
- `|Chunkseite=` is **not reliable** as the first page — in Band01 it is one
  higher than the PDF page the article starts on, elsewhere it matches.
- An article can run into the next chunk; the helper checks it too.
- `[[File:Band01_chunk007_p007_img001.jpg]]` names tell you which PDF page an
  image sits on.

Transkribus quirks seen so far: line order is sometimes **reversed** for a
column next to an image (read the block bottom-up); subscript digits come out
as letters (`Ai`/`Al` = A1, `Az` = A2, `As` = A3 or A5); captions appear as
loose lines among the text. Surya quirks: lost periods (`St Martin`), `1.30`
for `1,30`, truncated words (`woh`).

**Get the disagreements, don't read both OCR pages in full:**
```bash
uv run python .claude/skills/clean-cbd-skill/scripts/ocr_diff.py \
    "data/formatted/{Band}/{Lemma}.wiki"
```
It aligns Surya against Transkribus for every page of the article and prints
only where they differ, restricted to the article's own text:
- `WORD` — a small disagreement with context (`[1.30]` vs `[1,30]`,
  `[A4]` vs `[Al]`). Known harmless differences are already filtered out:
  case, spacing, dash and `×` style, rejoined hyphens, and Transkribus' letter
  for a subscript digit when it agrees with Surya (`Ai` = A1, `Az` = A2,
  `As` = A3/A5/A6, `EDi` = ED1, `EDe` = ED6). A Surya word without the umlaut
  on its capital (`Uber`, `Asten`) is marked `Surya dropped the umlaut — take
  Transkribus` (no scan needed). Disagreements the article already resolved the way
  Transkribus reads them are only counted in the `TOTAL` line. Each shown
  line ends with `(article = surya)` — check whether Transkribus is right — or
  `(article: other)` — the article follows neither OCR, often a pass-1 slip
  (a changed year, an inserted word): look at it first.
- `BLOCK` — a longer stretch only one OCR has, or that the two read
  differently: a caption read into the text, a skipped line, a reversed
  column. This is a layout question.
- `ORDER` — the same text in a different reading order (Transkribus often
  interleaves the two columns line by line); ignore.

**Check every `BLOCK` where Surya has `∅` or a few tokens and Transkribus a
full sentence: Surya often drops lines at page breaks and next to images,
and the article inherited the gap.** Grep the article for the Transkribus
words; if they are missing, restore them from Transkribus (`RESTORED` in the
report; verify numbers on a crop). Band01 Andechs Klosterkirche lost three
passages this way (»das [bedeutendste Heiltum von Andechs. Sie ist mit einem]
Mantel umkleidet«, »Die Wappen ver[sinnbildlichen …]«). Signs in the article
itself: a sentence or word cut off before an image or a heading (`… das`,
`… Die Wappen ver`), or a phrase that does not parse (`zusammen mit einer
Art Thronaufbau bildet`).

The article has usually been built from Surya's reading order, so a page with
many `ORDER` stretches and a few layout `BLOCK`s is normal and not a reason to
open the scan by itself.

**Check for text in neither OCR** — pass 1 sometimes *invents* text, and
`ocr_diff.py` (which compares the OCRs with each other) can miss it:
```bash
uv run python .claude/skills/clean-cbd-skill/scripts/check_support.py \
    "data/formatted/{Band}/{Lemma}.wiki"
```
It prints every stretch of ≥ 8 words of the article that occurs in neither
OCR of the article's pages. Seen so far: a whole invented description
(Band01 Törringkapelle, 91 words: »… die vier Evangelisten darstellen …« for a
hunting scene), the model's own notes left in the text (Polling Bibliothek:
»Korrekturen an OCR Fehlern … aus Transkribus«, »Entfernte Scanfragmente«),
apologetic filler (Iffeldorf: »… aufgrund des Scanfragments nicht vollständig
rekonstruierbar«), and text of the neighbouring article.

A `[REF]` line lists Bible references whose chapter and verse stand together
in neither OCR: pass 1 sometimes invented or »corrected« them (Taufkirchen:
»Lk 3,16–17« for the printed »10 1,32–33«). Check each one on the scan and
restore the printed reference, even when it looks wrong; log `SLIP`, or
`CHECK` when the scan confirms it.

**Check for dropped text** — the reverse: `prepare.py` also runs
`check_support.py --missing`, which lists every OCR stretch inside the
article's part of its pages that the article lacks (`trkb`: only
Transkribus has it, typically lines Surya dropped next to an image and
pass 1 inherited; `surya`: confirmed by Transkribus). Each stretch is
printed in full as readable OCR text (hyphens rejoined) after the words
that precede it — copy it into the edit from there instead of reading the
Transkribus page; fix its OCR slips. Restore each from
Transkribus (checked on the scan when the reading is doubtful), log it
`RESTORED`; a caption, page furniture or the neighbour's text is not
restored. The cleaned article should print `[OK]` here too.
`--missing` bridges short stock phrases (»in der lauretanischen litanei«)
inside a dropped passage, so a passage comes out as one stretch. Still read
a large `ocr_diff` BLOCK (Surya a few tokens, Transkribus hundreds) against
the article: a whole page half that Surya dropped looks like that.

**Check single words both OCRs read alike** — `ocr_diff.py` compares the
OCRs with each other and `check_support.py` needs 8 words in a row, so a
single word pass 1 changed (»Umgebung« for printed »Umgegend«, »gemeinte«
for »gemeinter«, »BETRÜBTEN« for »BETRUEBTEN« in an inscription) passes both:
```bash
uv run python .claude/skills/clean-cbd-skill/scripts/consensus.py "$SRC"   # in prepare.py too
```
Each `CONSENSUS … [article] → OCRs: [printed]` line is a spot where both
OCRs agree against the article. Restore the printed word (`SLIP`), unless a
rule explains the difference. Both OCRs can share a misreading of the print
(`Vordergund`, `de` for `des`): fix those only when the word is plainly
broken, and crop the spot when in doubt. Run it again on the result; what
is left must be explained in the report. Replace invented text
by the printed one (from the OCRs, check the spot on the scan) and log it as
`SLIP`; a long list of hits on a page the helper did not search usually means
the printed page range in the template is off — check `find_sources.py`.
After cleaning the script must print `[OK]`.

Read only the passages you need to resolve; do not re-transcribe the article.
When both OCRs agree against the formatted text, follow the OCRs — the
formatted text then carries a pass-1 slip — and log it if it is a number or
name. When the two OCRs disagree, decide from context first (§2.1).

## 2.1 When to look at the page scan

Reading a whole spread costs about as many tokens as the article text itself,
so the scan is **not** checked by default. Open it only when one of these
holds and context cannot settle it:

1. **The OCRs contradict each other on something that matters** — a number,
   date, measurement, name, the subscript of an identifier (`A4` vs `Al`),
   `†`/`*`, a word only one OCR has, punctuation that changes the meaning.
   Not for disagreements where one reading is plainly a non-word
   (`Bildthena`, `MDK`) — fix those from the other OCR without looking.
2. **The layout is in question** — a `BLOCK` that touches the article's text,
   a sentence that seems to continue elsewhere, an entry whose order differs
   between the OCRs and the formatted text, text that may belong to the
   neighbouring article, a garbled caps title both OCRs share (`S./JOSEPH`).

Captions and image positions are always checked, but through the cheap
`page_images.py` outputs (§2.2), not the full scan.

How to look:
1. For **layout questions**, read the **overview** from §2.2
   (`…_overview.jpg`, ~2.3k tokens) — it shows which half and column a
   passage is in. Large print (Befund labels, signatures) is often readable
   there too.
2. For **small print** (subscripts, `†`, punctuation, digits, one word in a
   quotation) **crop** the spot at full resolution instead of reading the
   whole scan — sharper (the whole spread is downscaled when read) and
   ~0.5–1.5k tokens instead of ~4.8k:
   ```bash
   uv run python .claude/skills/clean-cbd-skill/scripts/scan_crop.py \
       data/extracted/{chunk}/pages/{chunk}_p{NNN}.jpg --col R1 --rows 0.2,0.31
   # or --box x1,y1,x2,y2 as fractions of the spread; columns L1 L2 R1 R2
   # parallel runs: --out "$SCRATCH/crop.png" (the default file is shared)
   ```
   Then Read `data/cache/page_images/{chunk}_p{NNN}_crop.png`. Locate the
   rows from the overview or from the line position in the Transkribus file
   (line 96 of ~110 → near the bottom). If you miss, move the window — a
   second small crop is still cheaper than the full scan.
3. The scan wins over both OCRs. Fix the text to what is printed and write
   `SCAN pNNN: …` in the report so the reviewer knows it was checked.
4. Check only the doubtful spots — never proofread the whole page against it.

`find_sources.py` shows the scan path in its `scan` line, or `—` when there is
none. Without a scan, decide from the OCRs and log doubtful spots as before.

## Gotchas

- Garbled caps titles (`S./JOSEPH`) that both OCRs share: settle them with the
  scan (§2.1 case 2). Band01 Adelshausen p011 really prints `S./JOSEPH` and
  `S./ANNA` in italics — keep such printed forms.
- Spread scans are landscape (`page L`/`R`); a few chunks have single-page
  scans (portrait, `page -`).
- Pass-1 slips to look for (they show up as `(article: other)` in the diff):
  inserted connector words before an entry head (Band01 Aich:
  »Dementsprechend A MARIA VOM SIEGE …« — not in the book), changed years
  (Adelshausen »1695« for printed »1795«), normalised names in quotations
  (signature »Mathee Gindter« made »Mattheus«).
- `ocr_diff.py` output is large for long multi-page articles (~1–2k tokens
  per page); read it once and work from the `(article: other)` lines first.
