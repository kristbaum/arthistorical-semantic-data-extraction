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
uv run python $S/inscriptions.py "$TARGET" --wrap 1,2:Bei,4-7 [--text "missed one|de|Lemma"]
```

Each line is `[n] L<line> <kind> <sprache> <typ> <jahr> »text« …context`.
Kinds: `caps`, `lemma` (bold caps title read as Latin), `quote` (»…« after
Inschrift, Lemma, Spruchband, signiert …), `chrono`, `initials`, `motto`.
The list is generous: about a third are not inscriptions (emblem-book
comparisons, literature quotes, a German title). Decide each from its
context and pass only the numbers you want. Don't retype any text.
`--wrap all --except 3,5` is fine when most fit (overrides then with
`--set 4:de:Bei`).

What the list misses, add with `--text "exact string"`. The usual misses are
mixed-case inscriptions in running text and German mottos without an entry
head. Read the passages around »Inschrift«, »Spruchband«, »Lemma«,
»bezeichnet«, »signiert«, »Chronogramm« in the article once. A candidate
whose span is wrong (too short, or including the book's words) is skipped and
the right span given with `--text`. `--text` matches whole words only and
wraps the first free occurrence; add `|all` for every occurrence (a repeated
»Gestiftet / von Maria Mair / 1912«) or `|#2` for the second one. A shorter
string inside a longer one wrapped in the same run is skipped, never nested.
To undo a wrap, remove the template with an ordinary edit.

## Parameters: `sprache`, `typ`, `jahr`

```
{{Inschrift|ECCLESIA RENOVATA / 1753|sprache=la|typ=Bauinschrift|jahr=1753}}
```

The script writes its guesses as shown in the list (`?` / `-` = left out).
**Check the three columns of every candidate you wrap** and correct only
what is wrong, after a colon behind the number: `3:de`, `3:Beischrift` (or
a unique prefix: `Bau`, `Sig`, `Chr`, `Lem`, `Bib`, `Bei`, `Mon`), `3:1754`,
`3:-typ` / `3:-jahr` / `3:-sprache` to drop a guess. Several are chained:
`3:de:Bei:-jahr`. With `--text`, the same tokens follow the text after `|`.

- **`sprache`**: ISO 639 code, needed by Wikidata (`P1684` is
  monolingual text). `la`, `de` (also Early New High German and Baroque
  German: `seyn`, `Gfahren`), `el`, `he`. The script guesses `la`/`de` from
  word cues and leaves the rest open. Fill in an open `?` when the language
  is plain. Leave it out only for a monogram or initials (`IHS`, `M.A.I.M.`)
  and when the language is honestly unclear. A mixed inscription takes its
  main language.
- **`typ`**: exactly one of
  | typ | for |
  |---|---|
  | `Bauinschrift` | building, renovation, foundation, donation, consecration (`ECCLESIA RENOVATA`, `ME FECIT … ANNO`) |
  | `Signatur` | the artist's (or restorer's) signature, with or without date (`PINXIT`, `pInXerat …`, »Die Signatur »Kirzinger««) |
  | `Chronogramm` | a chronogram that is not better described as one of the above |
  | `Lemma` | an emblem motto (bold caps title, mixed-case motto after an entry head) |
  | `Bibelzitat` | a Bible text, usually with a reference after it (`Sap 4 v 1`, `psal: 67. V. 33`) |
  | `Beischrift` | names a figure or scene or labels an attribute: `INRI`, `S./JOSEPH`, a book title, scroll text that is no quotation |
  | `Monogramm` | `IHS`, an initial series (`I.C.D.A.M.D.S.E.B.C.A.M.C.`) |

  When two fit, take the more specific one for research: a dated signature
  is `Signatur`, a chronogram on the chancel arch about the renovation is
  `Bauinschrift` (its year still goes into `jahr`). Leave `typ` out when
  none fits.
- **`jahr`**: the year the inscription itself states or encodes: the book's
  `(= 1759)` after a chronogram, `ANNO MDCCLX`, `1753`, or the sum of a
  mixed-case chronogram (`pInXerat InDIgnVs …` = 1736). It is evidence, not
  automatically the painting's date. Never take it from the surrounding
  sentence. If `chronogram.py` shows a misread letter, fix the text first.
  If the sum still disagrees with the year the book prints, the book's year
  goes in (log `CHECK`).

`finalize.py` may be re-run afterwards. It keeps the templates, each at the
same occurrence of its text (counted as a whole word, captions apart from
running text: a monogram `ME` never lands inside `MONOGRAMME` or in a gallery
caption), and prints `WARN {{Inschrift}} lost` if it cannot re-find one; wrap
that one again.
`check_preservation.py`, `check_support.py`, `consensus.py` and
`chronogram.py` read a template as its text.

Log only doubtful calls, as `INSCRIPTION pNNN: »…« — quoted lemma, unclear
whether painted here; left plain`.
