# §3.15 Inscriptions: `{{Inschrift|…}}`

Every inscription the article reproduces is wrapped in `{{Inschrift|…}}`
(`templates/Inschrift.template`). The text stays exactly as printed, and the
template only marks it, so the Wikidata extraction finds it (`P1684`
inscription) without guessing. Read this before step 6 of the procedure.

## What is an inscription

Text **written on the object the article describes**, as the book quotes it:
- writing inside a painting: banderoles, scrolls, tablets, books, shields
  (»Die Inschrift auf seinem Schild QUIS / UT DEUS«);
- cartouches, chancel arch, building and renovation inscriptions
  (»Inschrift am Chorbogen: ECCLESIA RENOVATA / 1753«);
- **emblem lemmas** of this building's emblems: the bold caps motto that
  opens an emblem entry (`'''MIRO MIXTUS ODORE DECOR.'''`) and a mixed-case
  motto right after an entry head (`24 Süß allein kann ich seyn. (Inschrift
  verschmiert)`);
- chronograms (`StephanVs DIspVtans / CoMparVerat …`), monograms and
  initial series (`I.C.D.A.M.D.S.E.B.C.A.M.C.`, `IHS`);
- signatures and dates on the painting (»Die Signatur »Kirzinger««,
  `PINXIT. / ANNO MDCCLXXV`).

**Not** inscriptions (leave them plain):
- quotations from archives, contracts, letters, chronicles (»Dem Herrn Johann
  von Schöpf, Churcöllnischen Hofmallern …«);
- literature cited to explain the picture: Bible, Fathers, legends
  (»Quid hic, inquit, adstas …«), unless the book says the words are written
  in the painting;
- **emblem books cited for comparison**: »Zoller Nr. 58 mit dem sinngemäß
  ähnlichen Lemma »USQUE AD OCCASUM SEQUOR«« is the lemma of another work.
  Only if the same words are painted here is it an inscription;
- German caps painting titles (`'''HIMMELFAHRT CHRISTI'''`), which the book
  invents;
- the book's own additions: `(= 1759)`, `(Inschrift verschmiert)`, `[…]`
  editorial brackets, translations like `(= idolum)`, Bible references after
  the text (`Sap 4 v 1`);
- captions, headings and the `Quellen und Literatur` section.

## Boundaries

- Wrap the inscription only: no guillemets, no surrounding sentence, no
  trailing sentence period (the script trims it; the period of an initial
  `D.` stays).
- The line-break slashes ` / ` belong inside.
- If the book interrupts an inscription with its own words (`… RENASCI
  (= 1759 / DUM ABBAS …`), wrap the parts separately.
- Wrap **every** verbatim reproduction, also a repeated or partial quotation
  of the same inscription in the discussion, unlike `{{Entität}}`, which is
  marked once.
- Inside bold the template sits within the bold:
  `'''{{Inschrift|NUNTIA PACIS}}.'''`. Inside an `{{Entität}}` it is nested:
  `'''{{Entität|{{Inschrift|ENGELSTURZ}}|rolle=Deckenbild|…}}'''`.
- Never change the inscription's text while wrapping. OCR fixes inside
  inscriptions happen during cleaning (§3.10: only when an OCR source or the
  scan shows a different reading).

## Procedure (step 6)

After `check_preservation.py` and `check_support.py` pass (step 5), and
before `tag_abk.py` (step 7, which leaves wrapped inscriptions alone):

```bash
S=.claude/skills/clean-cbd-skill/scripts
uv run python $S/inscriptions.py "$TARGET"              # numbered candidates
uv run python $S/inscriptions.py "$TARGET" --wrap 1,2,4-7 [--text "missed one"]
```

Each line is `[n] L<line> <kind> <lang> »text« …context`. Kinds: `caps`,
`lemma` (bold caps title read as Latin), `quote` (»…« after Inschrift,
Lemma, Spruchband, signiert …), `chrono`, `initials`, `motto`. The list is
generous: about a third are not inscriptions (emblem-book comparisons,
literature quotes, a German title). Decide each from its context and pass
only the numbers you want. Don't retype any text. `--wrap all --except 3,5`
is fine when most fit.

What the list misses, add with `--text "exact string"`. The usual misses are
mixed-case inscriptions in running text and German mottos without an entry
head. Read the passages around »Inschrift«, »Spruchband«, »Lemma«,
»bezeichnet«, »signiert«, »Chronogramm« in the article once. A candidate
whose span is wrong (too short, or including the book's words) is skipped and
the right span given with `--text`. To undo a wrap, remove the template with
an ordinary edit.

`finalize.py` may be re-run afterwards. It keeps the templates (and prints
`WARN {{Inschrift}} lost` if it cannot re-find one; wrap that one again).
`check_preservation.py`, `check_support.py`, `consensus.py` and
`chronogram.py` read a template as its text.

Log only doubtful calls, as `INSCRIPTION pNNN: »…« — quoted lemma, unclear
whether painted here; left plain`.
