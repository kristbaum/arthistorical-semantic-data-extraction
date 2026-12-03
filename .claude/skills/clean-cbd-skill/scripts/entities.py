#!/usr/bin/env python3
"""Mark the building and the paintings with {{Entität}} (rule 3.13), give
every {{Entität}} a stable id.

The deterministic part of the entity markup; persons are marked by hand.
Every entity gets exactly one template — its first (best) mention.

1. Building: the part of the article's first sentence that names it, up to
   the first comma or semicolon:
       {{Entität|Pfarrkirche|rolle=Bauwerk}}, Pfarrei …, Diözese Augsburg; …
2. Paintings with identifiers, in the painting sections (Beschreibung,
   Beschreibung und Ikonographie, Bildabfolge, Bildabfolge und Inschriften,
   Darstellung, Rekonstruierende …, Erste Ausstattung, Ikonographie,
   Ikonologie, room headings — every section except Befund, Quellen/Literatur,
   Zeichnung/Entwurf and registers). The template goes on
     - the entry head (a paragraph starting with the identifier: `A '''TITEL'''`,
       `A<sub>2</sub> Ein Engel …`, `B Huldigung an die Immaculata; …`,
       numbered medallions `1 Zacharias …`), else
     - the first subscripted mention in a painting section (`D<sub>2</sub> Gregor`
       inside another entry), else
     - the first subscripted mention anywhere, if the field has an image:
   {{Entität|A<sub>2</sub>|rolle=Deckenbild|titel=Gericht|bild=Band01_….jpg}}
   `titel` = the caption without its identifier, else the bold caps title of
   the entry, else the text before the first `;` (≤ 80 chars), else the whole
   entry if it is a short phrase. `bild` = the image whose caption starts with
   the identifier (first full view, not »Ausschnitt«/»Detail«).
3. Articles without identifier entries: each bold caps title opening a
   paragraph in a painting section becomes
   '''{{Entität|ENGELSTURZ|rolle=Deckenbild|titel=Engelsturz|bild=…}}''';
   `bild`/`titel` from the image captioned with that title, else the only
   non-plan image.

Building and painting templates are removed and rebuilt on every run, so they
follow the current captions; a `qid=` or `titel=` already set is carried
over (keyed by role and shown text) — so a hand-fixed titel survives; delete
it to have it rebuilt from a changed caption. Finally every {{Entität}} —
also the persons marked by hand — without `id=` gets a new unique id
(8 characters a-z0-9); an existing id is never changed. The id is the key the
Wikidata extraction notes for each item, and apply_qids.py writes the QID back
by it. Painting templates set by hand elsewhere in a sentence
(a subject phrase) are left alone. Old [[:File:…|A]] links and the former
names {{StructuredData}} and {{DynamicInfoPopover}} are converted. Used by finalize.py; standalone for
a dry run:

    uv run python .claude/skills/clean-cbd-skill/scripts/entities.py FILE.wiki
"""

import re
from collections import Counter
import secrets
import string
import sys

TPL = "Entität"
_TPL_NAMES = r"(?:Entität|StructuredData|DynamicInfoPopover)"  # old names are migrated
# shown text may contain {{Abk|…}}
_INNER = r"(?:[^{}]|\{\{[^{}]*\}\})*?"
_PARAMS = r"((?:\|(?:rolle|titel|bild|qid|id)=[^|{}]*)*)"
_ANY_TPL_RE = re.compile(r"\{\{" + _TPL_NAMES + r"\|(?:1=)?(" + _INNER + r")" + _PARAMS + r"\}\}")
_OLD_LINK_RE = re.compile(r"\[\[:(?:File|Datei):[^|\]]*\|([^\]]*)\]\]")
_QID_RE = re.compile(r"\|qid=(Q\d+)")
_TITEL_RE = re.compile(r"\|titel=([^|{}]*)")
_BILD_RE = re.compile(r"\|bild=([^|{}]*)")
_ROLLE_RE = re.compile(r"\|rolle=([^|{}]*)")
_ID_RE = re.compile(r"\|id=([a-z0-9]+)")
# every Entität template, for the id pass
_EVERY_TPL_RE = re.compile(r"\{\{Entität\|" + _INNER + r"\}\}")
ROLLEN = ("Bauwerk", "Raum", "Auftraggeber", "Maler", "Stuckateur", "Baumeister",
          "Stecher", "Kistler", "Vergolder", "Person", "Deckenbild")

_IDENT = r"[A-Z]{1,2}(?:<sub>\d+</sub>)?"
# subscripts are numbers or letters: A<sub>1–4</sub>, W<sub>a–b</sub>, also
# Roman numerals (Vilgertshofen ED<sub>I</sub>)
_SUBS = r"(?:\d+|[a-f]|[IVX]{1,4})(?:–(?:\d+|[a-f]|[IVX]{1,4}))?"
_HEAD_IDENT = rf"(?:[A-Z]{{1,2}}(?:<sub>{_SUBS}</sub>)?|\d{{1,2}})"
# lower-case fields: cartouche grids run a … k (Winkl: a–h, i, k; »j« is skipped in print)
_LC = r"[a-m]"
# every identifier a painting template of this script can carry — also lower-case
# fields and ranges (»a«, »c<sub>1</sub>«, »a–h«, »1–4«): a template on one of these
# is rebuilt, or kept as hand-made only when the automatic pass would not make it
_OURS_IDENT = rf"(?:{_HEAD_IDENT}|{_LC}(?:<sub>{_SUBS}</sub>)?|{_LC}–{_LC}|\d{{1,2}}–\d{{1,2}})"
# an entry head, or the first identifier of a list head (»EU, EU<sub>1–4</sub> …«)
# a subscripted identifier may also open a lower-case Latin motto
# (Iffeldorf: »A<sub>1</sub> mereor candore coronam. – Lilie. …«)
_HEAD_RE = re.compile(
    rf"^({_HEAD_IDENT}|{_LC}–{_LC}|{_LC})(?=\s+(?:'''|\(|[A-ZÄÖÜ])|,\s+{_HEAD_IDENT}[\s,])"
    rf"|^([A-Z]{{1,2}}<sub>{_SUBS}</sub>)(?=\s+[a-zäöü][^.;–]{{2,60}}\.?\s+–\s)")
_SUB_RE = re.compile(r"(?<![\w:|=])([A-Z]{1,2}<sub>(?:\d+|[a-f]|[IVX]{1,4})</sub>)(?![\w–-])")
_LINK_OR_TPL_RE = re.compile(r"\[\[[^\]]*\]\]|\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}")
_DETAIL_RE = re.compile(r"\b(?:Ausschnitt|Detail|Teilansicht|aus gesehen)\b")
# a caption that only names the viewpoint is no title (Wies: »ED<sub>2</sub> vom Altarraum aus gesehen«)
_VIEWPOINT_RE = re.compile(r"^(?:vo[mn]|aus)\b.*\bgesehen\b")
_PLAN_RE = re.compile(r"\b(?:Übersicht|Grundriss|Grundriß|Schnitt)\b")
_GALLERY_OPEN_RE = re.compile(r"<gallery\b[^>]*>")
_TITLE_HEAD_RE = re.compile(r"^'''([A-ZÄÖÜ0-9][^'a-zäöüß]{2,})'''(?=\s)")
_BOLD_AFTER_HEAD_RE = re.compile(r"^\s*(?:\(keine Abbildung\)\s*)?'''([^']+)'''")
# »… und B<sub>1</sub> …«, »… mit C<sub>1–4</sub> Evangelisten«, »…; B …«
_NEXT_FIELD_RE = re.compile(r"\s*(?:\bund\b|\bmit\b|;)\s*(?=[A-Z]{1,2}(?:<sub>|\s))")
_ABK_RE = re.compile(r"\{\{Abk\|([^|}]*)(?:\|([^|}]*))?[^}]*\}\}")
_NOT_PAINTINGS_RE = re.compile(
    r"^(?:Befund|Quellen|Literatur|Spezialliteratur|Nachrichten in den Quellen|"
    r"Zeichnung|Entwurf|Entwurfszeichnung|.*[Rr]egister|.*Lemmata|Bildmotive|Dank)", re.I)


def _plain(s: str) -> str:
    return _ABK_RE.sub(lambda m: m.group(2) or m.group(1), s)


_LOWER_WORDS = {
    "der", "die", "das", "des", "dem", "den", "und", "oder", "mit", "im", "in",
    "von", "vom", "zu", "zur", "zum", "über", "auf", "aus", "als", "am", "an",
    "bei", "ein", "eine", "einer", "eines", "einem", "nach", "vor", "für",
    "unter", "durch", "ohne", "gegen",
    "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
}
# short words that are abbreviations or ordinary words, not monograms
_KEEP_LOWER_SHORT = {"st", "hl", "hll", "jh", "nr", "abb", "ab", "ad", "de", "ex", "et",
                     "per", "pro", "sub", "cum", "non", "est", "sed", "sic", "me", "te",
                     "ut", "nec", "tod", "see", "tag", "ort", "rat", "eva", "gut", "not"}
_SEP_RE = re.compile(r"(\s+|[–/,;:()»«›‹-]+)")
# German-only words: their presence marks a German title (else: Latin sentence case)
_LATIN_WORDS = {"et", "in", "ab", "ad", "non", "sed", "sic", "de", "ex", "cum", "per",
                "est", "ut", "nec", "me", "te", "sub", "pro", "omnia", "omne", "nisi",
                "inter", "sine", "super", "supra", "vel", "qui", "quae", "quod", "quo",
                "tibi", "mihi", "sibi", "ego", "tu", "semper", "deus", "dei", "deo",
                "vas", "lux", "pax", "rex", "sol", "sola", "solus", "ubi", "hic", "haec",
                "ne", "nil", "nihil", "dum", "post", "ante", "contra", "tamen", "etiam"}
_LATIN_ENDINGS = ("que", "unt", "atur", "itur", "etur", "bus", "orum", "arum", "ibus",
                  "ionis", "tatis", "itas", "untur", "antur", "abit", "ebit", "ibit")
_GERMAN_MARKERS = {"der", "die", "das", "des", "dem", "den", "und", "mit", "zum", "zur",
                   "vom", "über", "für", "eine", "einer", "eines"}


def decaps(titel: str | None, body: str) -> str | None:
    """»VERHERRLICHUNG MARIENS« -> »Verherrlichung Mariens«.

    Only for all-caps titles: each word takes its casing from its non-caps use
    in the article; unseen words are lower-cased if they are function words,
    else capitalised; the first word is always capitalised. Mixed-case titles
    come back unchanged."""
    if not titel or not re.search(r"[A-ZÄÖÜ]{3}", titel) or titel != titel.upper():
        return titel
    text = re.sub(r"'''.*?'''|\{\{.*?\}\}", " ", body)
    seen: dict[str, Counter] = {}
    for w in re.findall(r"[\wÄÖÜäöüß]+", text):
        if w != w.upper():
            seen.setdefault(w.casefold(), Counter())[w] += 1

    def fix(i: int, w: str) -> str:
        if not re.search(r"[A-ZÄÖÜ]", w) or re.fullmatch(r"[IVXLC]+\.?", w):
            return w
        core = w.rstrip(".")
        key = core.casefold()
        # short caps words that never occur in lower case are monograms or
        # acronyms: »IHS«, »AM« (Ave Maria) — keep them (not ST., HL., function words)
        if (len(core) <= 3 and key not in seen and key not in _LOWER_WORDS
                and key not in _KEEP_LOWER_SHORT and not latin and w == core):
            return core
        if latin or key in _LOWER_WORDS:
            new = key  # sentence case: »Vis nvlla tenebit«; »der«, not »Der«
        elif key in seen:
            new = seen[key].most_common(1)[0][0]
        else:
            new = core[:1] + core[1:].lower()
        new += w[len(core):]
        return new[:1].upper() + new[1:] if i == 0 else new

    words = [w.rstrip(".").casefold() for w in _SEP_RE.split(titel)
             if w and not _SEP_RE.fullmatch(w)]
    # a Latin lemma (»NICHIL AB AEQUORE SUGIT«) gets sentence case, not title case
    # (inscriptional V for U — »NVLLA«, »TVENDO«, »FOECVNDIOR« — marks Latin too;
    # the lemma is often quoted in the body, so seen words don't rule it out)
    # umlauts and ß never occur in a Latin lemma (»KIRCHENVÄTER« is no »NV«)
    latin = (len(words) >= 2 and not _GERMAN_MARKERS & set(words)
             and not any(re.search(r"[äöüß]", w) for w in words)
             # German suffixes: »BROTVERMEHRUNG« has a »tv« but is no Latin »NVLLA«
             and not any(re.search(r"(?:ung|ungen|heit|keit|schaft|lich|isch|chen|lein)$", w)
                         for w in words)
             and any(w in _LATIN_WORDS or w.endswith(_LATIN_ENDINGS)
                     or re.search(r"[bcdfghklmnpqrstx]v", w) for w in words)
             and not any(w in seen and w not in _LATIN_WORDS
                         and not re.search(r"[bcdfghklmnpqrstx]v", w)
                         and not w.endswith(_LATIN_ENDINGS) for w in words[1:]))

    out, i = [], 0
    for part in _SEP_RE.split(titel):
        if part and not _SEP_RE.fullmatch(part):
            part = fix(i, part)
            i += 1
        out.append(part)
    return "".join(out)


def _captioned_files(body: str):
    """Yield (file, caption) for every thumb and gallery line."""
    in_gallery = False
    for line in body.splitlines():
        line = line.strip()
        if _GALLERY_OPEN_RE.match(line):
            in_gallery = True
            continue
        if line.startswith("</gallery"):
            in_gallery = False
            continue
        if in_gallery and re.match(r"(?:File|Datei):", line):
            fname, _, caption = line.partition("|")
            yield fname.split(":", 1)[1].strip(), caption.strip()
        elif re.match(r"\[\[(?:File|Datei):", line):
            parts = line.strip("[]").split("|")
            fname = parts[0].split(":", 1)[1].strip()
            caption = parts[-1].strip() if len(parts) > 2 or (
                len(parts) == 2 and parts[1].strip() not in ("thumb", "mini")) else ""
            yield fname, caption


def image_map(body: str) -> dict[str, tuple[str, str]]:
    """identifier → (file, caption without identifier): the first full view,
    an »Ausschnitt«/»Detail« only when the field has no full view."""
    # rank (detail, shared, via range): a full view of this field alone beats a crop shared
    # with other fields (»B Esthers Gastmahl; B<sub>1</sub> und B<sub>2</sub>«),
    # which beats a detail
    out: dict[str, tuple[str, str, tuple[bool, bool, bool]]] = {}

    def put(ident: str, fname: str, own: str, rank: tuple[bool, bool, bool]) -> None:
        if ident not in out or rank < out[ident][2]:
            out[ident] = (fname, own, rank)
        # a range »A<sub>1–4</sub>« also stands for its members A<sub>1</sub> … A<sub>4</sub>
        # (shared crop, no title of their own)
        r = re.fullmatch(r"([A-Z]{1,2})<sub>(\d+|[a-f])–(\d+|[a-f])</sub>", ident)
        if r and r[2].isdigit() == r[3].isdigit():
            lo, hi = (int(r[2]), int(r[3])) if r[2].isdigit() else (ord(r[2]), ord(r[3]))
            for i in range(lo, hi + 1) if hi - lo < 30 else ():
                member = f"{r[1]}<sub>{i if r[2].isdigit() else chr(i)}</sub>"
                # a crop that names the member itself (»D<sub>1</sub>; D<sub>1–6</sub> …«)
                # beats one that only covers it through the range (Bad Heilbrunn)
                if member not in out or (rank[0], True, True) < out[member][2]:
                    out[member] = (fname, "", (rank[0], True, True))

    for fname, full in _captioned_files(body):
        # one crop, two printed captions: »EU<sub>1</sub> Caritas; EU<sub>2</sub> Spes«
        # also »C Marienkrönung mit C<sub>1</sub> Mariä Tod«, »… und B<sub>1</sub> …«
        # and lower-case fields after »;« (Unterigling: »B Predigt …; a Taufe Jesu; b …«)
        parts = re.split(rf"(?:;|\s+und|\s+mit)\s+(?={_HEAD_IDENT}(?:\s|;|$))|;\s+(?={_LC}(?:\s|;|$))", full)
        for caption in parts:
            # a room prefix before the field: »Kapitelsaal: A<sub>1</sub> Oboedientia«,
            # »Sommersakristei: B Abels und Kains Opfer« (Ettal)
            caption = re.sub(rf"^[A-ZÄÖÜ][\w.\- ]{{2,40}}:\s+(?=(?:{_HEAD_IDENT}|{_LC})(?:\s|$))", "", caption)
            # lower-case fields too: »a Porträt«
            # (»1; 1–8 Brunnen-Zyklus«: the field 1, then the group's caption)
            m = re.match(rf"((?:{_HEAD_IDENT}|{_LC})(?:[\s,]+{_HEAD_IDENT}(?=[\s,;]|$))*)(?:\s+|$|(?=;))", caption)
            if not m:
                continue
            # »B B<sub>1</sub> B<sub>2</sub> Nikolaus-Szenen«: several fields, one title
            idents = re.findall(rf"{_HEAD_IDENT}|{_LC}", m.group(1))
            shared = len(parts) > 1 or len(idents) > 1
            detail = (bool(_DETAIL_RE.search(caption)), shared, False)
            # "Kreuzabnahme und A<sub>1–4</sub> Szenen …" -> "Kreuzabnahme"
            own = _NEXT_FIELD_RE.split(caption[m.end():], 1)[0].strip()
            # a second printed caption without identifier on the same crop:
            # »A Patron St. Valentin; Hofmarkswappen« -> »Patron St. Valentin«
            own = re.split(r";\s+", own, maxsplit=1)[0].strip()
            if re.fullmatch(rf"(?:[\s,;]*{_HEAD_IDENT})*[\s,;]*", own):
                # »B<sub>2</sub> B<sub>4</sub>«: identifiers only, no title
                idents += re.findall(_HEAD_IDENT, own)
                own = ""
            for ident in idents:
                put(ident, fname, own, detail)
    return {k: (v[0], v[1]) for k, v in out.items()}


def _sd(text: str, rolle: str, titel: str | None = None, bild: str | None = None,
        qid: str | None = None, ref: str | None = None) -> str:
    first = f"1={text}" if "=" in _plain(text) else text
    titel = _plain(titel).strip().rstrip(":").strip() if titel else None
    # drop a sentence period, not an abbreviation's (»Johannes Ev.«, »hl.«)
    if titel and titel.endswith(".") and not re.search(
            r"(?:^|\s)(?:Ev|hl|hll|St|Ä|J|Jh|sen|jun|Bd|Nr|Abb|[A-ZÄÖÜ])\.$", titel):
        titel = titel.rstrip(".").strip()
    if titel and titel[0].islower():
        titel = titel[0].upper() + titel[1:]
    return ("{{" + TPL + f"|{first}|rolle={rolle}"
            + (f"|titel={titel}" if titel else "")
            + (f"|bild={bild}" if bild else "")
            + (f"|qid={qid}" if qid else "")
            + (f"|id={ref}" if ref else "") + "}}")


def _strip(body: str, keep: frozenset = frozenset()) -> tuple[str, dict[tuple[str, str], dict[str, str]]]:
    """Remove the templates this script makes (all Bauwerk, identifier and
    title-head Deckenbild ones) and old file links; keep their qid and titel
    (keyed by role and shown text)."""
    kept: dict[tuple[str, str], dict[str, str]] = {}

    def unwrap(m: re.Match) -> str:
        text, params = m.group(1), m.group(2)
        rolle = (_ROLLE_RE.search(params) or [None, ""])[1]
        line_start = body.rfind("\n", 0, m.start()) + 1
        title_head = body[line_start:m.start()] == "'''"
        # an existing Bauwerk template stays as it is (hand fixes survive)
        ours = (rolle == "Deckenbild" and text not in keep and (
            re.fullmatch(_OURS_IDENT, text) or title_head))
        if not ours:
            # hand-made: keep, but under the current template name
            return re.sub(r"^\{\{" + _TPL_NAMES + r"\|", "{{" + TPL + "|", m.group(0))
        k = kept.setdefault((rolle, text), {})
        for name, rx in (("qid", _QID_RE), ("titel", _TITEL_RE), ("id", _ID_RE),
                         ("bild", _BILD_RE)):
            v = rx.search(params)
            if v and v.group(1).strip():
                k.setdefault(name, v.group(1).strip())
        return text

    body = _ANY_TPL_RE.sub(unwrap, body)
    return _OLD_LINK_RE.sub(r"\1", body), kept


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", _plain(s)).strip().casefold()


def _title_image(body: str, title: str, only: bool = True) -> tuple[str | None, str | None]:
    """(file, caption) of the image captioned with this title, else of the
    article's only image that is not a plan."""
    norm = lambda s: re.sub(r"\W+", " ", s).strip().casefold()  # noqa: E731
    files = list(_captioned_files(body))
    for f, cap in files:
        if cap and norm(cap) == norm(title):
            return f, cap
    # »Ausschnitte: Apollo als Schutzherr der Wissenschaften« under the fresco
    # »APOLLO ALS SCHUTZHERR DER WISSENSCHAFTEN UND KÜNSTE« (Polling Saal): the
    # image is the painting's, but the caption is no title
    detail = re.compile(r"^(?:Ausschnitte?|Details?)\b\s*:?\s*", re.IGNORECASE)
    for f, cap in files:
        core = norm(detail.sub("", cap)) if cap else ""
        if len(core) >= 8 and (norm(title).startswith(core) or core.startswith(norm(title))):
            return f, None
    files = [(f, cap) for f, cap in files if not _PLAN_RE.search(cap)]
    if len(files) == 1:
        return files[0]
    if not only:
        return None, None  # several caps titles: no guessing by elimination
    # several images, but only one carries a caption: that one is the painting's
    captioned = [(f, cap) for f, cap in files if cap]
    if len(captioned) == 1:
        f, cap = captioned[0]
        return f, None if detail.match(cap) else cap
    return None, None


_VIEW_RE = re.compile(
    r"(?:Zentrale|Schräge)?\s*Untersicht|Einansichtig|Mehransichtig|Betrachter|Aufnahmestandort"
    r"|Allansichtig|Zweiansichtig", re.IGNORECASE)


# a Bible reference after an emblem lemma: »… casta generatio! Sap 4 v 1.«,
# »… Frumento. Psalm. 64 v 14«, »… (Eccli 24,23)«
# also the inscription style »… Joa. 4«, »… Gen. 21. 19« (abbreviated book with
# a period, the chapter alone or a period before the verse)
_REF_TAIL_RE = re.compile(
    r"[\s(]+(?:[1-5]\s*|[IV]{1,3}\.\s?)?[A-Z][a-z]{1,7}"
    r"(?:\.?\s*\d+\s*(?:v\.?|V:?|,|:|\s)\s*\d+|\.\s*\d+(?:\.\s*\d+)?)[\w,.–\- ]*\)?\.?$")


def _entry_title(rest: str) -> str | None:
    """Title of an entry from the text after its identifier."""
    t = _entry_title_raw(rest)
    if t:
        cut = _REF_TAIL_RE.sub("", t).strip()
        if cut != t and len(cut) >= 3:
            t = cut.rstrip(" .;,")
    return t


def _entry_title_raw(rest: str) -> str | None:
    m = _BOLD_AFTER_HEAD_RE.match(rest)
    if m:
        return m.group(1)
    rest = re.sub(r"^\s*\(keine Abbildung\)\s*", "", rest).strip()
    # italics are print style, not part of the title: »<i>Domus aurea</i> – Kuppelbau«
    plain = re.sub(r"</?i>|''", "", _plain(rest))
    if _VIEW_RE.match(plain):
        return None  # »Zentrale Untersicht; …« describes the view, not the subject
    # drop citations: »Geißelung Jesu (Mt 27,27 u. Par.)« -> »Geißelung Jesu«
    plain = re.sub(r"\s*\([^()]*\d[^()]*\)", "", plain).strip()
    # position notes »(östlich)« at the start, »(modern)« at the end
    plain = re.sub(r"^\([^()]*\)\s*|\s*\((?:modern|neu|erneuert|übermalt|keine Abb(?:ildung|\.))\)\.?$",
                   "", plain).strip()
    # Bildabfolge lists: »3 Verkündigung – Ave gratia plena …«
    if " – " in plain and len(plain.split(" – ", 1)[0]) <= 60:
        return plain.split(" – ", 1)[0]
    # a sentence break, not an abbreviation's period (»St. Leonhard«, »hl. Veit«)
    sentence = lambda t: re.search(r"\w{4,}\.\s", t)  # noqa: E731
    head = plain.split(";", 1)[0]
    if ";" in plain and len(head) <= 80 and not sentence(head):
        return head
    if len(plain) <= 60 and not sentence(plain.rstrip(".")):
        # the subject, not its description: »Auge Gottes im Dreiecksnimbus, von
        # Puttoköpfchen umgeben« -> »Auge Gottes im Dreiecksnimbus«
        # a state note in parentheses is no part of it: »Mariensymbole (schwer
        # beschädigt, übermalt)« -> »Mariensymbole«
        plain = re.sub(r"\s*\([^()]*,[^()]*\)", "", plain)
        return plain.split(", ", 1)[0].rstrip(":").strip()
    return None


def _tidy_titel(titel: str) -> str:
    """An automatic titel without the printed line breaks of an inscription
    (»In / prin/cipio / erat« → »In principio erat«) and without a photo note
    (»… (photographische Aufnahme vor der Restaurierung)«)."""
    t = re.sub(r"(?<=[^\W\d])/(?=[^\W\d])", "", titel)
    t = re.sub(r"\s+/\s+|(?<=[^\W\d])/\s+|\s+/(?=[^\W\d])", " ", t)
    t = re.sub(r"\s*\([^()]*(?:Aufnahme|Foto|Photo|photograph|Zustand vor)[^()]*\)", "", t,
               flags=re.IGNORECASE)
    return t.strip() or titel


_LIST_MEMBER_RE = re.compile(r"[A-Z]<sub>[\w]{1,3}</sub>\s+[A-ZÄÖÜ]")
_MEMBER_NAME_RE = re.compile(
    r"\s+([A-ZÄÖÜ][\w’'.\-]*(?: (?:[A-ZÄÖÜ][\w’'.\-]*|von|der|de|vom|im|am))*?)"
    r"(?=\s*(?:[,;]|\s\(|\s–|\s+und\s|\s+mit\s|\.?$))")


def _list_member_title(line: str, end: int) -> str | None:
    """»A<sub>1</sub> Petrus, A<sub>2</sub> Paulus, …« in a group paragraph
    (Prem, Reichling): the name after a member identifier is its title."""
    if len(_LIST_MEMBER_RE.findall(line)) < 3:
        return None
    m = _MEMBER_NAME_RE.match(line[end:])
    return m.group(1) if m and len(m.group(1)) <= 40 else None


def _outside_markup(text: str):
    """Yield (offset, chunk) of the parts of a line outside [[…]] / {{…}}."""
    pos = 0
    for m in _LINK_OR_TPL_RE.finditer(text):
        yield pos, text[pos:m.start()]
        pos = m.end()
    yield pos, text[pos:]


def mark_body(body: str, _keep: frozenset = frozenset()) -> str:
    original = body
    body, kept = _strip(body, _keep)
    qid = lambda rolle, text: kept.get((rolle, text), {}).get("qid")  # noqa: E731
    ref = lambda rolle, text: kept.get((rolle, text), {}).get("id")  # noqa: E731
    old_titel = lambda text: kept.get(("Deckenbild", text), {}).get("titel")  # noqa: E731
    old_bild = lambda text: kept.get(("Deckenbild", text), {}).get("bild")  # noqa: E731
    images = image_map(body)
    lines = body.split("\n")

    # --- classify lines: section, gallery, skippable -------------------------
    section, in_gallery, info, sections = "", False, [], []
    for line in lines:
        s = line.strip()
        if _GALLERY_OPEN_RE.match(s):
            in_gallery = True
        skip = in_gallery or not s or s.startswith(("[[File:", "[[Datei:", "{|", "|", "!", "="))
        if in_gallery and s.startswith("</gallery"):
            in_gallery = False
        if re.match(r"^==[^=].*==$", s):
            section = s.strip("= ")
        paint = bool(section) and not _NOT_PAINTINGS_RE.match(section)
        info.append((skip, paint, section))
        sections.append(section)
    # no painting section at all (Bernbeuren Pfarrkirche: the book prints the
    # entries under »Befund« without a »Beschreibung« heading): entry heads in
    # Befund count
    if not any(p for _s, p, _sec in info):
        info = [(sk, sec == "Befund" and bool(_HEAD_RE.match(ln)), sec)
                for (sk, _p, sec), ln in zip(info, lines)]
    info = [(sk, p) for sk, p, _sec in info]

    # the article's own field letters: entry heads, captioned images, the
    # fields Befund names — a mention of another letter is a field of another
    # building (»Fresko S<sub>3</sub> von 1744 in Rottenbuch«, Eschenlohe)
    own = {re.match(r"[A-Za-z]+", k)[0] for k in images if re.match(r"[A-Za-z]", k)}
    for li, line in enumerate(lines):
        hm = _HEAD_RE.match(line)
        if hm:
            own.add(re.match(r"[A-Za-z]*", hm[1] or hm[2])[0])
        if sections[li] == "Befund":
            own.update(re.findall(r"(?<![\w'])([A-Z]{1,2})(?=<sub>|[\s,;:.)]|$)", line))
    own.discard("")

    # --- candidates for each painting: (priority, line, start, end, ident) ----
    cand: dict[str, tuple] = {}

    def offer(key, prio, li, start, end):
        c = (prio, li, start, end)
        if key not in cand or c < cand[key]:
            cand[key] = c

    bare = sorted((k for k in images if re.fullmatch(r"[A-Z]{1,2}", k)), key=len, reverse=True)
    bare_re = re.compile(rf"(?<![\w<>/'’.\-–])({'|'.join(bare)})(?![\w<'’\-])") if bare else None
    has_ident_heads = False
    for li, line in enumerate(lines):
        skip, paint = info[li]
        if skip:
            continue
        if paint:
            m = _HEAD_RE.match(line)
            if m:
                has_ident_heads = True
                g = 1 if m[1] else 2
                # »B<sub>1–2</sub>, A<sub>1–4</sub> ZWÖLF APOSTEL«, »1–4, W<sub>1–2</sub> …«
                members = [(m[g], m.start(g), m.end(g))]
                pos = m.end(g)
                while True:
                    nxt = re.match(rf"(?:,|\s+und)\s*({_HEAD_IDENT}|\d{{1,2}}–\d{{1,2}})(?=[\s,])", line[pos:])
                    if not nxt:
                        break
                    members.append((nxt[1], pos + nxt.start(1), pos + nxt.end(1)))
                    pos += nxt.end()
                # a list head (»A, A<sub>1–4</sub>, E<sub>1–4</sub> THEATRUM MUNDI«) ranks
                # below an entry head of the identifier alone further on
                # (»A DER HL. ISIDOR«, Bayrischzell; Alter Festsaal)
                for key, s0, e0 in members:
                    offer(key, 0 if len(members) == 1 else 0.5, li, s0, e0)
        for off, chunk in _outside_markup(line):
            for m in _SUB_RE.finditer(chunk):
                if own and re.match(r"[A-Za-z]+", m[1])[0] not in own:
                    continue
                if paint:
                    offer(m[1], 1, li, off + m.start(1), off + m.end(1))
                elif m[1] in images and sections[li] and not re.match(
                        r"Befund|Quellen|Literatur", sections[li]):
                    # not in the lead labels, Befund or the bibliography
                    offer(m[1], 2, li, off + m.start(1), off + m.end(1))
            if paint and bare_re:
                # a bare field letter in running text (Kaufering: »Das Bild C über
                # dem Altar«) — only fields that have a captioned image
                for m in bare_re.finditer(chunk):
                    before = chunk[:m.start()]
                    if (before.count("'''") % 2 or before.count("»") > before.count("«")
                            or before.count("›") > before.count("‹")
                            or (chunk[m.end():m.end() + 1] == "."
                                and re.search(r"\b[A-Z]\.\s*$", before))):
                        continue  # bold title, quotation, initials »J. B. Zimmermann«
                    offer(m[1], 3, li, off + m.start(1), off + m.end(1))

    # an identifier template the automatic pass would not re-create was made by
    # hand (Bauerbach: »in D wiedergegebene Szene«) — keep it as it is
    if not _keep:
        lost = frozenset(t for (r, t) in kept if r == "Deckenbild"
                         and re.fullmatch(_OURS_IDENT, t) and t not in cand)
        if lost:
            return mark_body(original, lost)

    # --- wraps per line: (start, end, replacement) ----------------------------
    wraps: dict[int, list] = {}
    for ident, (prio, li, start, end) in cand.items():
        bild, cap = images.get(ident, (None, None))
        bild = bild or old_bild(ident)
        if cap and ((prio < 1 and _DETAIL_RE.search(cap) and _BOLD_AFTER_HEAD_RE.match(lines[li][end:]))
                    or _VIEWPOINT_RE.match(cap)):
            cap = None  # only »Ausschnitt …« views: the entry's caps title (Weilheim Leichenhaus A)
        titel = old_titel(ident) or cap or decaps(
            # »A<sub>1–2</sub>, B<sub>1–4</sub> runde Medaillons«: skip the list tail
            _entry_title(re.sub(r"^\s*(?:zeigen|sind|enthalten)\s+", "", re.sub(
                rf"^(?:(?:,|\s+und)\s*(?:{_HEAD_IDENT}|\d{{1,2}}–\d{{1,2}}))+", "", lines[li][end:])))
            if prio < 1 else None, body)
        if not titel and prio == 1:
            titel = _list_member_title(lines[li], end)
        if titel and not old_titel(ident):
            titel = _tidy_titel(titel)
        if not bild and titel:
            # caption printed without identifier: »Antoniuswunder« under entry A
            bild = next((f for f, c in _captioned_files(body)
                         if c and _norm(c) == _norm(titel)), None)
        rep = _sd(ident, "Deckenbild", titel, bild, qid("Deckenbild", ident), ref("Deckenbild", ident))
        wraps.setdefault(li, []).append((start, end, rep))

    # bold caps titles without identifier: the only painting of an article, or
    # the main fresco next to identified wall paintings (Prälatenkapelle:
    # »HULDIGUNG DER ERDTEILE« + W<sub>1–5</sub>)
    if True:
        seen = set()
        n_titles = len({m[1] for li, line in enumerate(lines)
                        if info[li][1] and not info[li][0] and (m := _TITLE_HEAD_RE.match(line))})
        for li, line in enumerate(lines):
            skip, paint = info[li]
            m = _TITLE_HEAD_RE.match(line) if paint and not skip else None
            if m and m[1] not in seen:
                seen.add(m[1])
                bild, cap = _title_image(body, m[1], n_titles == 1)
                if (has_ident_heads and not (cap and _norm(cap) == _norm(m[1]))
                        and ("Deckenbild", m[1]) not in kept):  # an earlier run's stays
                    # an article with identifier entries: a bold caps title is a
                    # painting only when an image is captioned with it
                    # (Prälatenkapelle main fresco), not a group or altar title
                    # (Ursulinenkloster »DER RATSCHLUSS DER ERLÖSUNG«)
                    continue
                bild = bild or old_bild(m[1])
                rep = "'''" + _sd(m[1], "Deckenbild", old_titel(m[1]) or cap or ((d := decaps(m[1], body)) and _tidy_titel(d)), bild,
                                  qid("Deckenbild", m[1]), ref("Deckenbild", m[1])) + "'''"
                wraps.setdefault(li, []).append((0, m.end(), rep))

    # building: first sentence of the first plain paragraph of the body
    for li, line in enumerate(lines):
        if "rolle=Bauwerk" in body:
            break  # already marked (by an earlier run or by hand): keep it
        if info[li][0] or line.startswith(("{{", "<")):
            continue
        if line.startswith("'''"):
            break  # labels before any plain line: the article has no lead
        if info[li][1] or li and any(re.match(r"^==", x) for x in lines[:li]):
            break  # first paragraph is already inside a section: no lead
        # up to the first , ; or ( : »Törringkapelle (auch Jäger-, …)« -> »Törringkapelle«
        # (a colon too: »Kapelle: Gemeinde Ammerhöfe«, St. Leonhard)
        m = re.match(r"^([^,;:(]{3,160}?)(?=\s*[,;:(]|\s*$)", line)
        if m:
            name = m.group(1).rstrip()
            wraps.setdefault(li, []).append(
                (0, len(name), _sd(name, "Bauwerk", qid=qid("Bauwerk", name), ref=ref("Bauwerk", name))))
        break

    for li, ws in wraps.items():
        line = lines[li]
        for start, end, rep in sorted(ws, reverse=True):
            line = line[:start] + rep + line[end:]
        lines[li] = line
    return assign_ids("\n".join(lines))


def new_id(taken: set[str]) -> str:
    """8 characters a-z0-9, starting with a letter; never reused."""
    while True:
        s = secrets.choice(string.ascii_lowercase) + "".join(
            secrets.choice(string.ascii_lowercase + string.digits) for _ in range(7))
        if s not in taken:
            taken.add(s)
            return s


def assign_ids(body: str) -> str:
    """Give every {{Entität}} without `id=` (automatic or hand-made) a new id.
    Existing ids are never changed — they link the claims of the Wikidata
    extraction to this spot (apply_qids.py)."""
    taken = set(_ID_RE.findall(body))

    def add(m: re.Match) -> str:
        tpl = m.group(0)
        if _ID_RE.search(tpl):
            return tpl
        return tpl[:-2] + f"|id={new_id(taken)}}}}}"

    return _EVERY_TPL_RE.sub(add, body)


def main() -> None:
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[4] / "src"))
    from articles.helpers import parse_article_file
    for arg in sys.argv[1:]:
        text = open(arg, encoding="utf-8").read()
        _tpl, _f, body = parse_article_file(text)
        new = mark_body(body)
        print(f"== {arg}: {len(image_map(body))} captioned images")
        for a, b in zip(body.split("\n"), new.split("\n")):
            if a != b:
                print(f"  - {a[:110]}\n  + {b[:220]}")


if __name__ == "__main__":
    main()
