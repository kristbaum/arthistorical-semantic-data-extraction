# Evaluation of the CBD digitisation pipeline

This folder holds the reproducible evaluation of the text pipeline of
*Corpus der barocken Deckenmalerei in Deutschland* (CBD, printed volumes
1976–2010). It compares each stage of the pipeline with a hand-checked reference
and flags content changes made by the LLM merge.

```
scan ──► Transkribus ─┐
     └─► Surya ───────┴─► LLM merge (pass 1, per page) ─► article split ─► pass 2 / skill cleaning
          data/extracted/*/add_txt   */wiki   */pass1        data/formatted     data/pass2, data/cleaned-with-skill-v2
```

## Reference

The online CbDD (deckenmalerei.eu) republishes some articles of the printed
corpus as checked full text in "Modul 0". These articles carry the note
*»Dieser Text wurde bereits im Band des Vorgängerprojekts veröffentlicht«*.
Ten such articles exist, all in Bd. 3/1, 3/2 and 4. They are listed in
`REFERENCE_ARTICLES` in [sources.py](sources.py):

| Article (online CbDD) | CBD | printed pages |
|---|---|---|
| München, Residenz | 3/2 | 19–351 |
| München, Schloss Nymphenburg, Hauptschloss | 3/2 | 354–396 |
| … Pagodenburg, Badenburg, Magdalenenklause, Amalienburg, Klosterkirche Notre Dame | 3/2 | 401–425 |
| München, St. Johann Nepomuk (Asamkirche) | 3/1 | 37–52 |
| Hohenbrunn, Pfarrkirche St. Stephan | 3/1 | 127–130 |
| Grafrath, Wallfahrts- und Klosterkirche St. Rasso | 4 | 140–148 |

All other Modul-0 articles hold only a short modern summary and a citation of
the printed volume, so they cannot serve as reference.

Three properties of this reference shape the method:

1. **It is re-ordered.** The online edition moved blocks of text, for example
   *Quellen und Literatur* before the description. Whole-text alignment is
   therefore impossible, and every reference paragraph is located on its own.
2. **It contains editorial additions.** Introductions, cross-links and
   occasionally rewritten sentences appear in it. Reference paragraphs with no
   counterpart in any recogniser output (best CER > 25 %) are excluded and
   listed in `results/excluded_segments.csv`.
3. **It is itself OCR-derived and still contains OCR errors**: »HI.« for
   »Hl.«, »0« for »O«, »+« for »†«, »29iährige«, »7oer«. Where Transkribus,
   Surya and the merge all agree on the same other reading, the reference is
   most likely wrong. These spots are listed in
   `results/reference_deviations.csv`, and the table reports a second CER
   against a reference corrected at exactly those spots.

## Method

* **Normalisation** ([textnorm.py](textnorm.py)), applied to both sides:
  wiki markup removed (`{{Abk|…}}`, `{{Entität|…}}` and `{{Inschrift|…}}`
  reduced to their text), Unicode NFKC, all quotation marks folded to one,
  all dashes to `-`, `×` to `x`. Images, galleries and captions are dropped on
  both sides.
  * *strict*: everything else counts, including line-end hyphenation in the
    raw recogniser output.
  * *layout*: words hyphenated at a line end are re-joined first. This
    separates layout artefacts from letter errors.
* **Alignment** ([align.py](align.py)): each reference paragraph is anchored in
  a stage text by shared word trigrams. The start and end of the stage window
  are then refined to minimise the Levenshtein distance (an approximate
  infix alignment). Page-level stages are concatenated per volume.
* **Metrics**: CER = character edit distance / reference characters; WER the
  same on whitespace tokens (punctuation attached). Both are micro-averaged
  over paragraphs. The 95 % confidence intervals come from a bootstrap that
  resamples scans, because paragraphs on one scan are correlated. Also
  reported: the median CER per scan and the number of scans above 10 % CER.
  The latter counts layout failures, such as Transkribus interleaving the
  lines of two columns or Surya missing a text block.
* **Content-change flags** ([flags.py](flags.py)): CER is anchored on the
  reference, so text the merge *invents between* reference paragraphs does not
  raise it. Every scan is therefore checked directly against both OCR outputs:
  * *insertion (word)*: merged words found in neither OCR output. Two
    adjacent OCR words joined (»Altar raum« → »Altarraum«) do not count.
  * *insertion (passage)*: runs of 5 or more merged words without a single
    word 4-gram in either OCR output. These are additionally classified as
    *prose* or *list/table* (abbreviation tables, registers and map labels
    that the merge repeats).
  * *omission (both / Transkribus only / Surya only)*: runs of 5 or more OCR
    words whose 4-grams are all missing from the merge. The single-source
    variants matter: when one recogniser drops a block, the merge often
    follows it.
  * Where the reference covers the spot, each flag is classified
    automatically: an insertion as *corroborated* or *unsupported*, an
    omission as *confirmed* or *not in reference* (headers, page numbers).
  * Each passage flag is then **followed into the later stages** (article
    split, pass 2, skill cleaning) to see whether an invented passage survives
    and whether a lost one is restored.

## Results (run of 2026-12-03)

The reference holds 2,025 paragraphs (103,945 words, 705,353 characters) on
130 scans (two-page spreads, 260 printed pages). 104 reference paragraphs
(31k characters) without a counterpart in the print were excluded. The full
tables are in [results/table.md](results/table.md) and
[results/flags.md](results/flags.md).

**Error rates** (strict; 95 % CI in `table.md`):

| Text | CER % | WER % | CER %, hyphens joined | WER %, hyphens joined | CER %, Transkribus layout correct (118 scans) | CER %, Transkribus column failure (12 scans) |
|---|---:|---:|---:|---:|---:|---:|
| Transkribus | 3.49 | 9.69 | 2.87 | 5.67 | 1.43 | 37.6 |
| Surya | 8.92 | 15.17 | 8.89 | 14.98 | 9.29 | 2.84 |
| LLM merge (pass 1) | 2.91 | 5.97 | 2.89 | 5.93 | 2.94 | 2.34 |
| Article split | 2.91 | 5.94 | 2.90 | 5.94 | 2.94 | 2.33 |

* The merge is best overall, but its advantage comes from two sources. It
  removes hyphenation and layout debris (Transkribus's WER falls from 9.7 to
  5.7 % once line-end hyphens are joined), and it rescues the 12 scans on which
  Transkribus interleaves two columns.
* On the 118 scans that Transkribus reads correctly, the merge has about
  twice Transkribus's CER (2.9 vs 1.4 %). It takes over blocks that Surya
  dropped and adds changes of its own (see below).
* Correcting the reference at the 527 consensus spots lowers every CER by
  about 0.1 point (merge: 2.81 %). Reference noise therefore does not change
  the ranking.
* No reference exists for Pass 2 and skill cleaning: both have so far been run
  only on Bd. 1–2. Their CER can be added with `--stage` as soon as they have
  been run on reference articles.

**Content changes of the merge** (all volumes, 2,916 scans):

| Flag | all volumes | on reference scans: supported / unsupported by reference |
|---|---:|---:|
| insertion, single words | 5,724 | 41 / 132 |
| insertion, passage ≥ 5 words | 663 (269 prose, 394 list/table) | 2 / 18 |
| omission, text in both OCRs | 1,025 | 23 confirmed / 2 legitimate |
| omission, Transkribus only | 12,630 | 92 confirmed / 65 legitimate |
| omission, Surya only | 3,124 | 5 confirmed / 80 legitimate |

The flags are candidates for review, not findings. Manual inspection of the
40 longest passage insertions found these types:

* **Invented description.** Fluent art-historical prose with no source in
  either OCR output or the print. Examples: Residenz, Grottenhofhallen, about
  190 words on colours and stucco; Herrenchiemsee, 162 words; Freising, Dom,
  142 words; Andechs, 93 words.
* **Invented content claims.** An attribution (»in Altenburg ist die
  Handschrift Gumpps allein erkennbar«), iconographic readings (St. Anna im
  Lehel: »das Mädchen … verkörpert damit die Kirche«), and a translation of a
  Latin inscription.
* **Invented continuation at a page break.** The page ends mid-word
  (»prophe-«); the merge completes the sentence with 45 invented words, and
  the real continuation follows on the next page.
* **Modernised historical spelling** in quoted sources (»darinen verbrent …
  stehet bey … undt« → »darinnen verbrannt … steht bei … und«).
* **Wrong choice between readings.** For example »der maister der Werl«
  (Surya) instead of »Wehrlin« (Transkribus and the print).
* **Following a recogniser's omission.** Surya missed four lines of an Ovid
  quote; Transkribus has them, but the merge does not, and closes the
  truncated quote with an invented full stop.
* **Benign.** Repeated abbreviation tables, registers and map labels (the
  *list/table* class).

**Fate in later stages** (Bd. 1–2, matched on the same flags):

| Flag | still present after split | after skill cleaning |
|---|---:|---:|
| passage insertion (n = 35) | 35 | 10 |
| … prose only (n = 22) | 22 | 8 |
| omission in both OCRs, restored (n = 68) | 12* | 42 |
| omission in Transkribus only, restored (n = 898) | 21* | 249 |

\* The split cannot restore text, so this column is the tracker's
false-positive baseline.

The article split carries every merge error forward. The skill cleaning,
which re-checks both OCR sources, removes about two thirds of the invented
passages and restores most of the passages lost from both OCRs, but not all.

## Suggested text for the paper (Section 5)

> **Text quality.** As reference we used the ten articles of CBD Bd. 3/1, 3/2
> and 4 that the online CbDD republishes as checked full text: 2,025
> paragraphs, 103,945 words on 130 scans (260 printed pages). Because the
> online edition re-orders sections, every reference paragraph was located
> separately in each text version and scored by edit distance (Table 1).
> 104 paragraphs without a counterpart in the print (editorial additions) were
> excluded. The reference itself still contains OCR errors: at 0.5 % of the
> words both recognisers and the merge agree on a different reading. Correcting
> these lowers all CERs by about 0.1 points without changing the ranking.
>
> | Text | CER (%) | WER (%) | CER, line-end hyphens joined (%) | CER on 118 scans read correctly by Transkribus (%) | CER on 12 scans with column interleaving (%) |
> |---|---:|---:|---:|---:|---:|
> | Transkribus | 3.5 | 9.7 | 2.9 | 1.4 | 37.6 |
> | Surya | 8.9 | 15.2 | 8.9 | 9.3 | 2.8 |
> | LLM merge | 2.9 | 6.0 | 2.9 | 2.9 | 2.3 |
>
> *Table 1. Error rates against 103,945 reference words (CBD Bd. 3/1, 3/2, 4).*
>
> The merge rescues pages on which one recogniser fails, but on pages read
> correctly by Transkribus it doubles the character error rate. Because LLM
> merging can fail without raising the error rate much, we also checked every
> scan for content changes. Runs of five or more merged words without support
> in either OCR output were flagged as possible insertions. Runs of OCR text
> missing from the merge were flagged as possible omissions. On all 2,916
> scans this produced 663 passage insertions, 269 of them running prose, and
> 1,025 omissions of text present in both recognisers. A specialist reviewed
> all flags. The review found [x] invented passages, among them attributions,
> iconographic interpretations and sentence completions at page breaks, and
> [x] omissions across [x] pages. Subsequent cleaning, which re-checks both OCR
> sources, removed about two thirds of the invented passages.

The bracketed numbers are left for the specialist review of
`results/flags.csv` (filter `type = insertion (passage)`, `category = prose`,
and the omission rows with `status = confirmed`).

## Running

```bash
uv sync
uv run python evaluation/evaluate.py --refresh-reference   # ~7 min; reads ../DeckenmalereiWiki/output once
uv run python evaluation/evaluate.py                        # later runs use reference/segments.jsonl
uv run python evaluation/flags.py --all                     # ~40 s, all volumes
uv run python evaluation/flags.py                           # reference volumes only
```

To score further article-level stages against the reference (once they have
been produced for Bd. 3/1, 3/2 or 4):

```bash
uv run python evaluation/evaluate.py --stage "Skill cleaning=data/cleaned-with-skill-v2"
```

A stage that covers only some articles gets an additional table block, in
which every stage is scored on just the paragraphs that stage covers. In the
per-article table (and `by_article.csv`) such a stage adds three columns: the
characters it covers, the article split's CER on those same paragraphs, and its
own CER there.

### Extending the reference to every volume

`sample_pages.py` draws a stratified random sample of body-text scans
(default: 3 per volume part, seed 1) and writes `reference/manual_sample.csv`
with links to the scans. Transcribe each scan **from the image**, not by
correcting OCR output, which would bias the reference towards that system.
Save each transcription as `reference/manual/{scan}.txt`, with one paragraph
per block and no running headers, page numbers or captions. Then run
`evaluate.py --refresh-reference`.

## Files

| File | Content |
|---|---|
| `reference/segments.jsonl` | frozen reference paragraphs (normalised) |
| `reference/manual_sample.csv` | scans drawn for hand transcription |
| `results/table.md` | all tables (CER/WER per stage, per article, reference noise) |
| `results/summary.csv` | the same numbers, machine-readable, with CIs |
| `results/segments.csv` | per-paragraph scores and the scan each paragraph is on |
| `results/by_article.csv` | per-article scores |
| `results/excluded_segments.csv` | reference paragraphs without a counterpart in the print |
| `results/reference_deviations.csv` | probable errors in the reference |
| `results/flags.csv` | every content-change flag, with context, scan link and its fate in later stages |
| `results/flags.md` | flag counts |
