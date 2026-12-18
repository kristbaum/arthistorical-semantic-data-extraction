# §3.13 Entities: `{{Entität|…}}`

Read before marking persons and rooms (step 3) and when checking the automatic painting templates after `finalize.py`.

The building, rooms, the people behind the paintings and the paintings are
marked with `{{Entität}}` (`templates/Entität.template`, `Modul:Entität`). The
Wikidata extraction notes each template's `id` for the item it reconciles or
creates; `apply_qids.py` later writes the `qid=` back by that id, and the page
shows the Wikidata data on hover. The cleaning step only marks — **never write
`qid=` or `id=`**. **Each entity is marked once**: one template per building,
room, person and painting in the article.

```
{{Entität|<text as printed>|rolle=<Rolle>|titel=<Bildtitel>|bild=<file>|id=<auto>}}
```
- `1` — the marked text, unchanged; the article still reads as printed (use
  `1=…` if it contains `=`).
- `rolle` — one of exactly these eleven:

  | Rolle | for |
  |---|---|
  | `Bauwerk` | the building (automatic, first sentence) |
  | `Raum` | a room or part of the building holding paintings: `Langhaus`/`LHs`, `Altarraum`/`AR`, `Chor`, `Empore`, `Vierung`, `Fürstensaal`, `Bibliothek` |
  | `Auftraggeber` | whoever commissioned or paid for the paintings |
  | `Maler` | painter, also of a model or sketch |
  | `Stuckateur` | stuccoist, also sculptor of stucco figures |
  | `Baumeister` | architect, master builder |
  | `Stecher` | engraver (of a model print, a portrait) |
  | `Kistler` | cabinet-maker, joiner (Kistler, Schreiner) |
  | `Vergolder` | gilder, also Fassmaler |
  | `Person` | any other historical person: teacher, intermediary, lord of the manor |
  | `Deckenbild` | a painting (mostly automatic) |
- `titel` — paintings only: the title without the identifier, for the data
  (not shown in the text).
- `bild` — paintings only: image file name without `File:`; the text then
  links to the image file.
- `id` — set by `finalize.py`: a unique 8-character key (a-z0-9) for every
  template, the automatic ones and the ones you mark by hand. Never type,
  change or copy an id; an existing id is kept on every run, because claims
  and QIDs are attached to it. Other skills ignore it.

**Automatic** (`finalize.py`, via `entities.py`) — don't type these:
- **Building**: the part of the article's first sentence that names it, up to
  the first comma or semicolon: `{{Entität|Pfarrkirche|rolle=Bauwerk}}, Pfarrei …`,
  `{{Entität|Kapelle im Holz Maria Eich|rolle=Bauwerk}}, Gemeinde Weil …`.
  A §3.8 list of the place's buildings above it (`* Felixkapelle S. 112`) is
  skipped. A parish named after the building type is cut off:
  `Filialkirche der Stadtpfarrei St. Nikolaus, …` → `Filialkirche`.
- **Paintings with identifiers**, in every section that describes paintings
  — *Beschreibung*, *Beschreibung und Ikonographie*, *Bildabfolge (und
  Inschriften)*, *Darstellung*, *Rekonstruierende …*, *Erste Ausstattung*,
  *Ikonographie*, room headings — i.e. every section except *Befund*,
  *Quellen und Literatur*, *Zeichnung/Entwurf*, registers and the plans and
  views of a palace (*Pläne und Historische Ansichten*, *Ansichten*,
  *Baugeschichtlicher Überblick*: the plan numerals `IV`, `IX` of a legend are
  no paintings). Entry heads may be letters, subscripts or numbers
  (`1 Zacharias …` medallions), and in palace articles Roman room numerals
  (`III`, `III<sub>1–4</sub>`, `VIII`). A Roman numeral before a room name
  (`I Vorzimmer`, `III, IV Kabinette`) is a room label, not an entry head —
  make it a heading (`==== I Vorzimmer ====`). The template
  goes on the entry head, else the first mention in such a section, else the
  first mention anywhere if the field has an image. `titel` comes from the
  caption (its own part, before `und B<sub>1</sub> …`), else the bold caps
  title of the entry, else the text before the first `;` (Asch: `B Huldigung
  an die Immaculata; …`), else a short entry as a whole; a member of a
  list inside a group paragraph (`B<sub>1</sub> Gregor, B<sub>2</sub>
  Ambrosius, …`, Prem) gets the name after its identifier. After `und`/`mit`
  in a caption a bare capital pair counts as a second field only if the
  article opens an entry with it (`… mit Initialen FM und HA`: `HA` is a
  monogram). An automatic `titel` drops a trailing state or collection note
  (`(verschollen)`, `(Kriegsverlust; …)`, `, BSGS`).
- **Repeated identifiers** (palace volumes: a hall painted in 1701 and again
  in 1755, both with `A`, `A<sub>1</sub>`, `W<sub>1</sub>` …): when an
  identifier opens entries in more than one description section (`==`
  level; *Ikonographie*/*Ikonologie*/*Ergänzungen* and the topic sections
  after them only comment on the paintings already described and don't
  count), each section's painting gets its own template, `titel`, `bild` and
  `id`. Its scope runs from its section heading to the next such section (the
  first scope also covers everything before); `bild` comes from the images
  in its own section, else in its scope — never from the other painting's.
  Hand-made templates and hand-set values are kept per scope too.
  `prepare.py` flags such articles with `REPEATED-IDENT`.
  A field letter the article never uses itself (no entry head, caption or
  Befund mention) is another building's field (»Fresko S<sub>3</sub> von 1744
  in Rottenbuch«) and is not marked. A room prefix in a caption
  (»Kapitelsaal: A<sub>1</sub> Oboedientia«) is read past. So is a position prefix (»oben: C …«, »unten: D …«), and a general view whose caption opens without a field (»Das südliche Emporengewölbe mit ED<sub>1</sub> …«) loses to the field's own photo. An automatic
  `titel` drops a trailing Bible reference (`… generatio! Sap 4 v 1` →
  `… generatio!`), the printed line breaks of an inscription
  (`In / prin/cipio` → `In principio`), a photo note in parentheses and a
  closing credit or date in parentheses (`Isidor von Madrid (N. Miller 1737)`
  → `Isidor von Madrid`). A hand-set `titel` is kept, so existing articles
  are not changed.
  A caps title is re-cased for `titel` (`VERHERRLICHUNG MARIENS` →
  `Verherrlichung Mariens`): each word as the article spells it elsewhere,
  function words lower, the rest capitalised.
- **Bold caps titles**: in an article without identifier entries, each bold
  caps title opening a paragraph in such a section becomes
  `'''{{Entität|ENGELSTURZ|rolle=Deckenbild|titel=Engelsturz|bild=…}}'''`.
  In an article *with* identifier entries only a bold caps title that an
  image is captioned with is marked (Prälatenkapelle main fresco) — group
  and altar titles are not (Ursulinenkloster »DER RATSCHLUSS DER
  ERLÖSUNG«). A real painting with such a title but no captioned image is
  marked by hand (`'''{{Entität|ANGELA MERICI|rolle=Deckenbild|titel=Angela Merici}}'''`);
  later runs keep it.
- **Not automatic — mark by hand:** a bold caps title after a room name
  (palace articles, Band 3: `Küche '''GROTESKENMALEREI''' …`,
  `Vorraum im S '''GROTESKEN''' …`). Wrap only the title, inside the bold:
  `Küche '''{{Entität|GROTESKENMALEREI|rolle=Deckenbild|titel=Groteskenmalerei|bild=…}}'''`
  (`bild=` from the caption naming that room). Several rooms with the same
  title each get their own template; later runs keep them. Compass points
  heading a list (`NO Sternzeichen Widder …`) are not field identifiers and
  are not marked, unless an image is captioned with them or a bold caps
  title follows (a wall painting `W '''KREUZIGUNG''' An der …` is marked).
  A second run of numbered entries in one section (Sankt Erasmus: Kirchenväter
  1–4, then the scenes `1 Hl. Eraßme …` … `12 …` of the wall painting W) is a
  picture cycle, not ceiling paintings: from the repeated number up to the next
  lettered entry nothing is marked.

Check the automatic `titel` values in the dry run
(`entities.py FILE.wiki`). A missing or wrong `titel` (a description
fragment instead of a title) is fixed by hand after `finalize.py`; later runs
keep an existing `titel` (and `qid`, `id`). To have a `titel` rebuilt from a changed
caption, delete it and run `finalize.py` again. A field that should have no
`titel` at all (only a description fragment is available) gets `titel=-`;
later runs keep it and never rebuild one.

**By hand**, as part of the edit list (§4 step 3), on the untagged text:
- **Persons** in `'''Zum Bauwerk:'''`, `'''Auftraggeber:'''` and
  `'''Autor und Entstehungszeit:'''` (architects and stuccoists are often
  named only in *Zum Bauwerk*): every named historical person, **once per article** — at the first mention
  that gives the full name, else at the first mention (`der Hofmaler Schöpf`
  … `Johann Adam Schöpf` → mark only the second). Role by what the person
  does in the article (table above); `Person` only when no other role fits
  (`den Porträtstich von {{Entität|Haid|rolle=Stecher}} nach {{Entität|Bergmüller|rolle=Maler}}`).
- **Rooms** that hold paintings (named in *Träger der Deckenmalerei* or where
  the description places a painting): the first mention of each in running
  text, usually in *Zum Bauwerk* — never in a heading. The abbreviation stays
  inside: `das {{Entität|{{Abk|LHs}}|rolle=Raum}} neu aufgeführt`,
  `eingezogener {{Entität|Chor|rolle=Raum}}`. A room named first in a passage
  about an earlier building is marked where the paintings are placed
  (`Kuppelfresko über der {{Entität|Vierung|rolle=Raum}}`).
- Not marked: names in inscriptions and signatures (`Inschrifttafel: … unter
  dem Baumeister Johannes Kleinhans …`). If the painter (or another
  artist) is named *only* in a signature, mark the first mention outside it
  instead, wherever it is (Obereglfing: »Requisit {{Entität|Lederers|rolle=Maler}}«
  in Beschreibung).
- Not marked: researchers cited as references (`Schulten`, `Keim`,
  `Thieme-Becker`, the source of a `Frdl. Mitt.`), names inside signatures and
  »quotations«, depicted saints, persons known only by office (`der Abt`).
- Artists named only for comparison — their works elsewhere (»wie bei
  Matthäus Günther in …«, Luca Giordano) — are marked `Person`, not `Maler`;
  `Maler` is for whoever painted (or designed) this article's paintings.
- Wrap the name as printed, with forenames, particles and inflection
  (`Emanuel Maximilian Freiherrn von Perfall`, `Johann Baptist Anwanders`),
  not the office before it or the dates after it:
  `Pfarrer {{Entität|Matthias Johann Nepomuk Bayerlacher|rolle=Auftraggeber}} von Beuern (1750–72)`.
- **One painting with neither identifier nor printed title**: wrap the phrase
  that names its subject in the first Beschreibung sentence, with title and
  image: `der {{Entität|hl. Benedikt|rolle=Deckenbild|titel=Hl. Benedikt|bild=Band01_chunk001_p019_img001.jpg}}`.
  `finalize.py` leaves such hand-made painting templates alone — also a
  hand-made template on a bare identifier the automatic pass would not mark
  (Bauerbach: »Die in {{Entität|D|…}} wiedergegebene Szene«). On an
  automatic template `titel`/`qid`/`id` are always kept, but `bild=` is
  rebuilt from the captions on every run: a hand-set `bild` survives only
  when no caption (in the field's scope) starts with the identifier. To
  change the image, fix the caption; for a field that should have no image
  although a caption names it (a whole-ceiling view), set `bild=-` — later
  runs keep it. An existing `rolle=Bauwerk` template is never rebuilt (fix it
  by hand if the automatic one is too long).
- **No opening building sentence** (sub-articles that start with
  `'''Zum Bauwerk:'''`, Perchting Kalvarienberg): `finalize.py` builds no
  Bauwerk template; mark the building by hand at its first naming in
  *Zum Bauwerk* (`rolle=Bauwerk`). When the Bauwerk is itself a room
  (Pflugdorf »Sakristei der …«), don't mark that room again as `Raum`.
- **No Beschreibung heading** (the book prints the entries right under
  Befund, Bernbeuren Pfarrkirche): `finalize.py` then treats entry heads in
  Befund as paintings; don't add a heading the book lacks.

`check_preservation.py` reads a template as its shown text, so marking never
shows up as a lost or added word.
