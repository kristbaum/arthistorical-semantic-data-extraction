# Lint codes of `prepare.py`

Look a code up here when `prepare.py`'s lint section prints it. The fix
column is what to do; the § points at the full rule.

| Code | What it means | Fix |
|---|---|---|
| `UNCLOSED` | a `[[File:` link without `]]`: the rest of the article hides inside the caption (Burggen St. Stephan) | close it, move the text back (§3.11) |
| `BARE-HEADING` | a section title without `== ==` | make it a heading, log `LAYOUT` |
| `UNUSED-CROP` | a crop of the article's pages that no article embeds (pass 1 dropped it) | add it if it is this article's (§2.2) |
| `FOREIGN-CROP` | a crop from a page outside the article (unless both share the spread) | move it with `move.py` (§3.8) |
| `CAPTION-TEXT` | a caption that is really body text | move the text back (§3.11) |
| `DUPLICATE-EMBED` | the same file embedded twice; one copy usually stands for an `UNUSED-CROP` | re-point it; the image-multiset FAIL that follows is expected, log it |
| `MATH` | `<math>` LaTeX that pass 1 made of measurements | restore the printed form |
| `ELLIPSIS` | an unspaced `…` mid-sentence or after a function word at a paragraph end: pass-1 filler at a page break (Oberhausen »eine... typische Symbolik der...«) | replace with the printed text from the OCRs |
| `LOST-ENTRIES?` | a run of lower-case entry heads (a, b, c …) that Transkribus reads on the article's pages but the article never names: a whole group dropped (Obermeitingen a–c) | restore it if it is this article's |
| `PLACEHOLDER` | a pass-1 stand-in like `{{ZITAT|005}}` | restore the quotation from Transkribus |
| `INDENTED` | a line with a leading space (renders as a preformatted box) | strip the space |
| `MARKDOWN` | pass-1 Markdown: `**bold**`, `- ` bullets, numbered lists, `*single-star italics*` | convert; check the numbers against the OCRs |
| `MODERN` | `ss` where the OCRs print `ß` (`lässt` for `läßt`) | restore, log `SLIP` |
| `BUILDING-LIST` | the book's list of a place's buildings at the top | §3.8 |
| `DUPLICATE-TEXT` | a sentence that stands twice (pass-1 repeat at a page break) | keep one, `SLIP`; a bibliography entry printed twice stays |
| `MASSE-TABLE?` | several measurements after `Maße:` but no table | §3.3 |
| `DITTO-DASH` | a Literatur line starting with »,«: the ditto dash »–,« was lost | restore it |
| `REPEATED-IDENT` | an identifier opens entries in two description sections (Nymphenburg Steinerner Saal: `A` of 1701 and `A` of 1755) — `finalize.py` makes one template per section | check each section's `titel`/`bild` after `finalize.py`; if one occurrence is really a room label (`I Vorzimmer`), make it a heading (§3.13) |
| `BAD-FILENAME` | an image name without `_pNNN_imgNNN` (pass 1 made up a whole-page name, Ettal Stadthaus) | replace it with the page's real crop (an `UNUSED-CROP` in `page_images.py`), log it; the preservation FAIL »images lost« for the made-up name is then expected |
| `SURYA-FAILED` | Surya read almost nothing on that page: the article's text there is raw Transkribus, its two columns often interleaved line by line (Paulaner p012) | rebuild the stretch in reading order from Transkribus (columns on the overview); `ocr_diff` cannot help there |

For a page without images (no overview), use
`scan_crop.py PAGE --box 0,0,1,1 --out …` to see the layout.
