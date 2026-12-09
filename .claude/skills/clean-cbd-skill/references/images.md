# §2.2 Locating images, §3.11 captions, position, galleries

Read for every article that embeds `[[File:…]]` or whose lint shows `UNUSED-CROP` / `FOREIGN-CROP`.

## 2.2 Locating the images (every article with `[[File:…]]`)

```bash
uv run python .claude/skills/clean-cbd-skill/scripts/page_images.py \
    "data/formatted/{Band}/{Lemma}.wiki"
```
It downloads the crops the article embeds from the wiki, finds each one on its
page scan (score ≥ 0.6 is a sure match; anything lower is flagged), and
prints per image the printed page (`L`/`R` half of the spread), its box and
the caption the article currently has. It writes per page into
`data/cache/page_images/`:

- `{chunk}_{pNNN}_captions.png` — **always read this.** One strip per image:
  the printed line(s) directly under it at full resolution — the caption as
  the book prints it. Small and cheap.
- `{chunk}_{pNNN}_overview.jpg` — the spread downscaled with every image boxed
  and labelled `img001`, `img002` … (~1.5k tokens each — the costliest part
  of an image-heavy article). `page_images.py` prints a verdict behind each
  overview path: `[READ — reason]` (low match, overlap, EMPTY-ZONE, region or
  crop hints, UNUSED-CROP): read it; `[only if …]` / `[skip unless …]`: read
  it only when the captions sheet leaves a caption or an image's position
  unsettled (§3.11) or for a layout question (§2.1). Images printed in a row
  are listed as `ROW img003 img004` — no overview needed to spot a series.

Reading the sheet:
- `page_images.py` prints two hints for captions on the wrong image:
  `UNPLACED »Ai Petrus«` — a caption line the page prints (Transkribus) whose
  identifier no image of the article carries: the captions are shifted by one
  or the caption is missing (Issing, Kempfenhausen, Kaufering St. Leonhard);
  `EMPTY-ZONE imgNNN` — the image has a caption, but nothing is printed right
  under it: a floor plan carrying an entry's caption, or a caption beside the
  image. Both are hints; settle them on the sheet and the overview. An
  `UNPLACED` line can also be a short entry line the article dropped
  (Leonhardskapelle B<sub>1</sub>–B<sub>4</sub>) — grep the article for it and restore it.
  Transkribus lines that are body text (an entry line cut mid-sentence, a
  two-letter non-field head like »AR Flachtonne«) are not reported, and a
  list caption (`D<sub>1</sub>; D<sub>2</sub>`) counts for every field it names.
  A cleaned article should show no `UNPLACED` line.
- The caption is the short line in small type that starts with the identifier
  (`A₂ Johannes`). A strip may also catch a line of body text or a page
  number below it — ignore those.
- A strip with no text means the caption is beside or above the image, the
  image shares a caption with its neighbour (two medallions side by side under
  one `B₁₋₂ Verkündigung`), or it has none (floor plans) — look at the
  overview before deciding.
- A caption can also stand to the lower right of a tall image, so the strip
  only catches its edge (Fürstenzimmer p006 img003 `A₂ Genius`) — look at the
  overview.
- In the overview, look for **pictures without a red box**. First check the
  `UNUSED-CROP` lines of `prepare.py`'s lint: pass 1 often *dropped* crops
  that Surya made, and those show no box either (Band01 Sakristei p003
  img002–005, Egling St. Vitus six medallions, Bauerbach floor plan). A
  dropped crop that belongs to this article is **added** (§3.11 caption and
  position rules, then re-run `page_images.py` to confirm) and logged
  `RESTORED pNNN imgNNN: crop dropped by pass 1, added`; `check_preservation.py`
  reports it as `WARN images restored from the Surya page`. Only a picture
  with no crop anywhere (Band01 Aich p010: the `A₁ Matthäus` medallion) is
  `MISSING`.
- Look also for **red boxes that do not fit a picture** — a crop that cuts
  across two pictures and the text column. Keep the image (the set must not
  change), give it no caption and log `BADCROP` so it can be re-cropped —
  or re-cut it yourself (next point).
- **Re-cutting bad and missing crops** (`recrop.py`). `page_images.py`
  detects the photos on each page of the article (`pictures.py`) and prints
  hints; the overview then shows the detected photos as green boxes `R0`,
  `R1` … (bottom right corner):
  `REGION Rn … photo without a crop — MISSING?`,
  `REGION Rn … only partly covered by imgNNN — BADCROP?`,
  `CROP imgNNN: cuts across Rn — BADCROP`, `CROP imgNNN: holds text`.
  They are hints: the detector misses line drawings and vignetted medallions,
  can merge two touching pictures and flags the neighbour article's photos
  on a shared spread (a `MISSING?` on the half outside the article's
  printed pages says `the neighbour's, not this article's to-do`). Confirm
  each on the overview first. Then:
  ```bash
  S=.claude/skills/clean-cbd-skill/scripts
  # BADCROP: a new version of the same file — the article does not change
  uv run python $S/recrop.py cut "$TARGET" pNNN --region R3 --replace img006 --out "$SCRATCH"
  # MISSING: a new file …_img101.jpg — insert it like any image (§3.11)
  uv run python $S/recrop.py cut "$TARGET" pNNN --region R0 --new --out "$SCRATCH"
  # no green box on the picture: give the box by eye from the overview,
  # fractions of the spread; it is snapped to the picture's edge
  uv run python $S/recrop.py cut "$TARGET" pNNN --frac 0.05,0.15,0.26,0.37 --new --out "$SCRATCH"
  ```
  Read the printed preview (~900 px, cheap). Right → log it; wrong → **one**
  more try with a corrected `--frac`; still wrong →
  `recrop.py undo <file>` and log `BADCROP`/`MISSING` as before.
  **Budget — give up quickly:** at most 2 cuts per picture and 4 pictures
  per article; skip floor plans and drawings (only photos), pictures that
  belong to the neighbour article, and BADCROP crops that only duplicate a
  good one (they are logged, not re-cut — §2.2 overlapping crops). A
  `--replace` keeps the old caption and position; a `--new` crop gets the
  printed caption from the sheet and its place by §3.11, after which
  `finalize.py` picks it as the field's `bild` (a single-field photo wins
  over a shared one). Log a fix as
  `RECROPPED pNNN imgNNN: <what was wrong> — re-cut (Rn)` or
  `ADDED pNNN img101: »<caption>« — cut from the scan, placed after …`;
  `check_preservation.py` reports the new file as
  `WARN images newly cut from the scan`. The files go to `data/recrops/`
  and are uploaded by a human (`python -m src.mediawiki.upload_images
  --recrops`); the global report lists those not yet uploaded.
- One crop can hold **two pictures** (a fresco with the cartouche below it, two
  medallions side by side); the book then prints their captions side by side
  under it.
- **Overlapping crops** — `page_images.py` prints `OVERLAP imgA lies NN %
  inside imgB — near-duplicate | sub-crop of imgB`. Surya sometimes cut the
  same picture two or three times (Inning p015 img003/004/005). Keep the one
  crop that shows the whole picture; a near-duplicate or sub-crop that is an
  `UNUSED-CROP` is **not** restored (log nothing beyond one `CHECK pNNN:
  img004, img005 near-duplicates of img003 — not restored`). If duplicates
  are already embedded, keep them (the image set must not change), give the
  extra ones no caption and log `BADCROP` so they can be removed. If no crop
  shows the whole picture, log `BADCROP` for the best one.

## 3.11 Images: captions, position, links (new)

Over half the images in the corpus have no caption, and existing captions
are often **on the wrong image**: Surya matched them to the nearest crop, so
whole runs are shifted by one (Band01 Aich: the caption of img002 sat on
img001, that of img004 on img003). Captions carry the identifier that ties an
image to its description, so check **every** caption against the
`…_captions.png` sheet (§2.2) — the present ones too, not just the missing.

**Captions**
- Write the caption as printed under the image, after the last `|`:
  `[[File:Band01_chunk001_p011_img001.jpg|thumb|A<sub>1</sub> Himmel]]`.
  Apply the body rules: subscripts (`A1` → `A<sub>1</sub>`, ranges
  `D<sub>1–4</sub>`), dashes, OCR fixes. Keep the book's wording and case
  (`St. Joseph`, not the caps title of the entry).
- A wrong caption (`Joseph W`, or another image's caption) is replaced by the
  printed one; a missing one is added. Each change is a `CAPTION` line in the
  report.
- One printed caption under two adjacent images goes on the image it is
  printed under; the other gets none (`NOCAPTION … shares caption`).
- Two captions printed side by side under one crop that holds both pictures
  are joined with `; `:
  `S<sub>1</sub> Die Stola des hl. Johannes; S<sub>b</sub> Putti mit …`.
  The image goes to the entry of the first identifier. The same for one crop
  holding a grid of pictures that are labelled only by identifier:
  `A<sub>1</sub>; A<sub>2</sub>; …; A<sub>6</sub>` (Antdorf), placed after the
  last of those entries; `finalize.py` links every listed identifier to it.
- An overview photo without identifier whose caption lists several fields
  (»Altarraumgewölbe: D …; D<sub>1–4</sub> …; E …«) goes after the last
  entry it lists.
- If the strip shows no caption and the overview shows none either, leave the
  image without one and log `NOCAPTION`. Never invent a caption from the
  description text.
- A caption that is unreadable in the strip: keep what the article has (or
  nothing) and log `UNSURE`.

**Position**
- An image whose caption starts with an identifier goes directly **after the
  paragraph of that entry** (`[[File:…|thumb|A<sub>2</sub> Gericht]]` after
  the `A<sub>2</sub> Ein Engel …` paragraph). Not after a paragraph that only
  mentions the identifier.
- An entry can run over several paragraphs (entry A of a large fresco often
  does); its images go after the last of them, before the next entry.
- Several images for one entry stay together, in file order. A group heading
  entry (`A<sub>1–4</sub> ALLEGORISCHE DARSTELLUNGEN`) does not pull the
  single images — each goes to its own entry. If the single fields have no
  entries of their own (`A<sub>1–4</sub> EVANGELISTENBILDER … Matthäus (A1),
  Johannes (A2) …`), their images go after the group paragraph.
- When the article has a separate `== Ikonographie ==` section repeating the
  entries, images go to the entry in `== Beschreibung ==`.
- Floor plans (`Übersicht in Höhe des Kirchenraums`, or no caption) go to the
  end of `== Befund ==`, after Erhaltungszustand. So does the single image of
  an article with one fresco and no identifiers (Fürstensaal: »Das
  Wittelsbacher Wappen«) — never inside the Befund list.
- An image without identifier whose caption names the room of a room-led
  entry (palace articles: caption `Salon, Decke mit …` for the entry
  `Salon '''GROTESKEN''' …`) goes after that room's entry, like an identifier.
- Other images without an identifier (general views, details) stay where the
  book prints them: after the paragraph that precedes them in reading order
  on the page (use the overview). Never between two halves of a sentence.
- An image whose entry is not in this article (it shows a neighbouring
  article's fresco) is moved to that article with `move.py` (§3.8) and
  placed there after its entry; only if its home is unclear it stays at the
  end of the body, logged `FOREIGN`.
- Entries marked `(keine Abbildung)` have no image; that is expected.

**Series → gallery**
- A series is ≥ 2 images of fields that belong together and are short entries
  of one group: the same letter with subscripts (`A<sub>1</sub>`–`A<sub>4</sub>`
  Zwickel, `M<sub>1–8</sub>` medallions, `W<sub>1</sub>`/`W<sub>2</sub>`), or
  images the book prints side by side in a row (overview). A main fresco with
  its `Ausschnitt`/`Detail` views is **not** a series — those stay `thumb`s.
- Put the whole series in one gallery, in identifier order (`A1, A2, A3, A4`,
  not file order), after the **last** entry of the series — or after the
  group paragraph when the fields have no entries of their own. This replaces
  the "after its own entry" rule for these images.
- Each image keeps its caption exactly as §3.11 "Captions" says, so it shows
  under the picture; a series image without a printed caption gets just the
  identifier (`File:…|A<sub>3</sub>`) — that is the printed label, not an
  invented caption — and is still logged `NOCAPTION`.
  ```
  <gallery mode="packed" heights="160">
  File:Band01_chunk001_p011_img001.jpg|A<sub>1</sub> Himmel
  File:Band01_chunk001_p011_img002.jpg|A<sub>2</sub> Gericht
  </gallery>
  ```
  `mode="packed"` shows the captions under the images (never use
  `packed-hover` / `packed-overlay`, which hide them). No `thumb`, no `[[ ]]`,
  one `File:` line per image, no blank lines inside.
- A `BADCROP` image of a series stays outside the gallery, as a caption-less
  `thumb` right after it.
- Wall paintings (W, W<sub>a</sub> …) are `rolle=Deckenbild` too — the role
  stands for »painting« here; the field letter tells where it is.
- Log each gallery as `GALLERY <identifiers>` in the report.

**Links** — don't type them. `finalize.py` (§4 step 4) builds the painting
templates (§3.13) from the captions (`[[File:…|thumb|…]]` and gallery lines
alike): each field gets **one** `{{Entität|A<sub>2</sub>|rolle=Deckenbild|titel=Gericht|bild=Band01_chunk001_p011_img002.jpg}}`
— on its entry head, else on its first mention (a bare field letter in a
painting section counts too, when the field has a captioned image: »Das Bild C
über dem Altar«). A shared caption gives its crop to every field it names:
`B B<sub>1</sub> B<sub>2</sub> Nikolaus-Szenen` → B, B<sub>1</sub>, B<sub>2</sub>;
`A … mit A<sub>1–4</sub> Schiffsszenen` → A<sub>1</sub> … A<sub>4</sub> as well;
lower-case fields (`a Porträt`) are linked like the others. The shown identifier links to
the image's file page; a field with several images points to its first full
view, not to an `Ausschnitt`/`Detail`. Further mentions stay plain. The
templates are rebuilt from the captions on every `finalize.py` run (a `qid=`
already set is kept), so after a caption fix just run it again.

## Gotchas

- Image captions are often garbled (`Joseph W`) or missing. Restore them from
  the `…_captions.png` sheet (§2.2, §3.11); never invent one.
- `page_images.py` needs network access to the wiki the first time per image;
  crops are cached in `data/cache/wiki_images/` afterwards. An image that is
  not on the wiki cannot be located — log it as `LOWMATCH`.
