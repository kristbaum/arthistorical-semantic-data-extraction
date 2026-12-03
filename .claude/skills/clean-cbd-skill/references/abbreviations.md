# §3.12 Abbreviations: `{{Abk|…}}`

Read before step 7 (tagging) of the procedure.

The book's glossary ([[Zur Benutzung]] on the Lab: general abbreviations,
Bible books, bibliographic short titles) is in `Modul:Abk/Daten`, kept in the
repo as `templates/Modul-Abk-Daten.lua`. `{{Abk|LHs}}` shows `LHs` with the
full form as a tooltip; bibliographic short titles also link to the
glossary section.

**Only where a reader needs it.** Abbreviations every reader understands —
`St.`, `S.` (Seite), `hl.`, `vgl.`, `z. Z.`, `Bd`, `Nr.`, `Jh.`, `f.`/`ff.`,
`Abb.`, `Anm.`, `ehem.`, the compass points `NO`/`SW` … — are marked
`generisch = true` in the data and stay plain; the tagger never wraps them
and unwraps them where an older run did. The tooltip is for the book's own
shorthand: `LHs`, `AR`, `QSch.`, `LKr.`, `OB`, archive sigla, Bible books,
bibliographic short titles. To move a key between the two groups, add or
remove `generisch = true` in `templates/Modul-Abk-Daten.lua`, never decide
per article.

**Don't type them — tag the finished article** (§4 step 7). `tag_abk.py`
wraps **every** occurrence of a non-generic glossary key in the main text,
exactly as spelled in the table (`LKr.`, `Mayer-Westermayer`, `Lc` before
`1,26`). It leaves out quotations (`»…«`, `›…‹`), the `== Quellen und
Literatur ==` section, headings, links, templates, bold titles and labels,
and `<sub>`. The text shown by a `{{Entität|…}}` is tagged like
running text; its `rolle=`/`bild=`/`qid=` are not. It applies the context rules from the data (Bible books only
before a chapter number — `Lc 1,26`, `Gen 9)`, also `Act. 7,54`; `f.`/`v.` only after a number; `F.`/`H.` only before
one). Keys marked `manuell` (`S`, `W`, `O`, `x`) are never tagged.

```bash
uv run python .claude/skills/clean-cbd-skill/scripts/tag_abk.py "$TARGET" --apply
```

It prints one `SUSPECT` line per tag of an ambiguous key — Bible books that
are also German words (`Am`, `Is`, `Rom`, `Mal`, `Gen` …), compass and region
codes (`AR`, `AT`, `NO`, `SO`, `OB` …) — with the tag marked `⟦…⟧`. **Check
every SUSPECT line**: if the match is not the abbreviation (the city »Rom«,
`AT` in a caps title that lost its bold), unwrap it with an edit and log
`ABK` in the report. Don't run the tagger again after unwrapping — it would
re-tag the spot; it runs once per article, at the end.

What else stays with you:
- Fix the OCR form of an abbreviation during cleaning (`LKr ,` → `LKr.`).
  The tagger only finds exact keys; `Bd.` as printed stays `Bd.` and is not
  the key `Bd`.
- Add `{{Abk|S}}` / `{{Abk|W}}` / `{{Abk|O}}` by hand only where the letter
  is plainly a compass point (`Fenster von O und SO`). Never for field
  identifiers — they are painting templates (§3.11, §3.13).
- An abbreviation the book uses that is missing from the table: leave it
  plain and log `ABK missing: …` — new keys go into
  `templates/Modul-Abk-Daten.lua` (and Modul:Abk/Daten on the wiki), not
  into the article. Never write `{{Abk|…}}` for an unknown key; it would
  land in `Kategorie:Unbekannte Abkürzung`.
