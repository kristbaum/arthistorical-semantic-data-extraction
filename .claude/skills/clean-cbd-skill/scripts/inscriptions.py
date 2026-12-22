#!/usr/bin/env python3
"""Mark the inscriptions of a cleaned article with {{Inschrift|…}} (rule 3.15).

Inscriptions are texts written on the object itself — in a painting, a
cartouche, a banderole, on the chancel arch, a signature — that the book
quotes as printed: caps with » / « line breaks (»ECCLESIA RENOVATA / 1753«),
emblem lemmas (»'''MIRO MIXTUS ODORE DECOR.'''«), chronograms, quotations
introduced by »Inschrift«, »Spruchband«, »bezeichnet« … Deciding which caps
or quotation is an inscription needs judgment, so the script only *proposes*
numbered candidates; the model picks them by number — no text to retype.

    S=.claude/skills/clean-cbd-skill/scripts
    uv run python $S/inscriptions.py "$TARGET"                  # list candidates
    uv run python $S/inscriptions.py "$TARGET" --wrap 1,3:de:Bei,4   # wrap those
    uv run python $S/inscriptions.py "$TARGET" --wrap all --except 2 --set 5:-typ
    uv run python $S/inscriptions.py "$TARGET" --text "Süß allein kann ich seyn|de|Lemma"

Each candidate line: `[n] L<line> <kind> <sprache> <typ> <jahr> »text« …context`.
Kinds: `caps` (caps run in running text), `lemma` (bold caps title that
reads as Latin — an emblem motto), `quote` (»…« after an inscription
keyword), `chrono` (before »(= YYYY)«), `initials` (»I.C.D.A.M.«), `motto`
(a short sentence right after an entry head, followed by » – « or
»(Inschrift«).

sprache / typ / jahr are the script's guesses and are written as shown
(`?` / `-` = left out). Override per candidate after a colon: a language
code (`de`), a typ or its prefix (`Bei` = Beischrift), a year (`1754`), or
`-sprache` / `-typ` / `-jahr` to drop a guess. typ is one of TYPEN.

`--text` wraps the first unwrapped whole-word occurrence of an exact string
the list missed (repeatable), overrides after `|`. Add `|all` to wrap every
occurrence (a repeated »Gestiftet / von Maria Mair / 1912«) or `|#2` for the
second one only (#N counts only the occurrences not yet wrapped). Already wrapped text, and text inside a span wrapped in the
same run (a shorter string inside a longer one), is never wrapped twice.

finalize.py calls `unwrap_all()` / `rewrap()` so that re-running it after
the inscriptions are marked keeps them (entities.py sees the plain text).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from entities import _GERMAN_MARKERS, _LATIN_ENDINGS, _LATIN_WORDS
from wikitext import INSCHRIFT_RE, shown_text

REPO_ROOT = HERE.parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
from articles.helpers import parse_article_file

TPL = "Inschrift"
MASK = "\x00"

_KEYWORD_RE = re.compile(
    r"(?:Inschrift|Beischrift|Umschrift|Aufschrift|Spruchband|Schriftband|Banderole|"
    r"Kartusche|Devise|Lemma|Motto|bezeichnet|signiert|Signatur|Chronogramm|"
    r"Tafel|lautet|liest man|zu lesen|Worte[n]?)\w*",
    re.IGNORECASE,
)
_SEP_TOK_RE = re.compile(r"^[/–\-·|\d.,;:!?]+$")
# »B.tae«, »U.nis/« — an abbreviation with a superscript ending inside a caps inscription
_ABBR_TOK_RE = re.compile(r"^[A-ZÄÖÜ]\.[a-zäöü]{1,4}/?$")
_BOLD_RE = re.compile(r"'''([^']+?)'''")
_QUOTE_RE = re.compile(r"»([^»«]{3,300})«")
_INITIALS_RE = re.compile(r"(?<![\w.])(?:[A-Z]\.\s?){4,}")
_CHRONO_YEAR_RE = re.compile(r"\(\s*=\s*1[0-8]\d\d\s*[),]")
# field identifiers, compass points, archive sigla, Roman numerals: no inscription
_NOT_WORD_RE = re.compile(
    r"^(?:[A-Z]{1,2}|[IVXLCDM]+|N|S|O|W|NO|NW|SO|SW|KDB|AEM|BHSTA|STAM|LRA)$"
)
# a heading, image, gallery or table line
_SKIP_LINE_RE = re.compile(
    r"^\s*(?:=|\[\[(?:File|Datei):|<gallery|</gallery|File:|\{\||\||!)"
)
_LIT_RE = re.compile(r"^==+\s*(?:Quellen|.*Literatur)", re.IGNORECASE)
_TEMPLATE_RE = re.compile(r"\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}|\[\[[^\]]*\]\]")
_ENTITY_SHOWN_RE = re.compile(r"^\{\{Entität\|(?:1=)?([^{}|]*)\|")
_ENTRY_HEAD_RE = re.compile(
    r"^\x00*(?:[A-Za-z]{1,2}(?:<sub>[^<]{1,5}</sub>)?|\d{1,2})?\x00*\s+(?:\(keine Abbildung\)\s*)?"
)


@dataclass
class Cand:
    start: int  # offset in the body
    end: int
    kind: str
    line: int

    def text(self, body: str) -> str:
        return body[self.start : self.end]


def guess_language(text: str) -> str:
    """la / de / el / he / ? — the same Latin cues entities.decaps uses."""
    if re.search(r"[Ͱ-Ͽ]", text):
        return "el"
    if re.search(r"[֐-׿]", text):
        return "he"
    words = [w.casefold() for w in re.findall(r"[^\W\d_]+", text)]
    if not words:
        return "?"
    if (
        re.search(r"[äöüßÄÖÜ]", text)
        or _GERMAN_MARKERS & set(words)
        or {"ich", "ist", "sich", "nicht", "mein", "dein", "gott"} & set(words)
        or any(
            re.search(
                r"(?:ung|ungen|heit|keit|schaft|lich|isch|chen|lein|szenen|folge|bilder)$",
                w,
            )
            for w in words
        )
    ):
        return "de"
    if any(
        w in _LATIN_WORDS
        or (len(w) > 3 and w.endswith(_LATIN_ENDINGS))
        or w.endswith(("us", "um", "ae", "is", "ii", "it", "nt", "ote", "ate", "ite"))
        or re.search(r"[bcdfghklmnpqrstx]v", w)
        for w in words
    ):
        return "la"
    return "?"


# --- typ and jahr -------------------------------------------------------------

TYPEN = (
    "Bauinschrift",
    "Signatur",
    "Chronogramm",
    "Lemma",
    "Bibelzitat",
    "Beischrift",
    "Monogramm",
)

_SIGNATURE_RE = re.compile(
    r"\b(?:PINX|PINXIT|PINXERAT|DELIN|SCULP|INVENIT|INV\.|pinx|pinxit|del\.|fec\.)",
    re.IGNORECASE,
)
_BUILDING_RE = re.compile(
    r"(?:RENOV|RENASC|ERECT|AEDIFIC|EXSTRUCT|CONSTRUCT|FUNDAT|RESTAURAT|CONSECRAT|"
    r"ME FECIT|FIERI FECIT|ERBAU|RENOVIERT|ERNEUERT)",
    re.IGNORECASE,
)
_MONOGRAM_RE = re.compile(r"^(?:IHS|JHS|IHC|XPS|MRA|MARIA)\.?$")
# »… GREGI (= 1759« — the year the book gives for a chronogram right after it;
# a gloss the book marks as uncertain »(= 1879?)« is no year
_PRINTED_YEAR_RE = re.compile(r"^[\s»«.,;:/–-]*\(\s*=\s*(1[0-9]\d\d)\b(?!\s?\?)")
# a Bible reference right after the text: »Sap 4 v 1«, »psal: 67. V. 33«, »(Lc 1,26)«
_BIBLE_AFTER_RE = re.compile(
    r"^[\s»«.,;:(–-]*(?:[1-4]\s?)?[A-Za-z]{2,6}\.?:?\s?\d{1,3}\s?(?:[,.:]|v\b|V\.)"
)
_ROMAN_RE = re.compile(
    r"(?<![A-Za-z])(M{1,2}(?:CM|CD|D?C{0,4})(?:XC|XL|L?X{0,4})(?:IX|IV|V?I{0,4}))(?![A-Za-z])"
)
_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _roman(s: str) -> int:
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = _ROMAN[a]
        total += -v if b != " " and _ROMAN[b] > v else v
    return total


def guess_year(text: str, after: str = "") -> str:
    """The year an inscription gives: the book's »(= 1759)« right after it,
    else a Roman (»ANNO MDCCLX«) or Arabic year inside it."""
    m = _PRINTED_YEAR_RE.match(after)
    if m:
        return m.group(1)
    # a Roman year split by a printed line break: »MDCC/LXII«, »MDCC / LXII«
    joined = re.sub(r"(?<![A-Za-z])(M{1,2}[DCLXVI]*)\s*/\s*(?=[DCLXVI]+(?![A-Za-z]))", r"\1", text)
    for rm in _ROMAN_RE.finditer(joined):
        if len(rm.group(1)) >= 4 and 1000 <= (v := _roman(rm.group(1))) <= 2010:
            return str(v)
    am = re.search(r"(?<!\d)(1[0-9]\d\d)(?!\d)", text)
    if am:
        return am.group(1)
    # a mixed-case chronogram without the book's year (»pInXerat InDIgnVs …«):
    # the sum of its numeral capitals, when that is a plausible year
    words = text.split()
    mixed = [
        w for w in words if re.search(r"[a-z]", w) and re.search(r"(?<=.)[IVXLCDM]", w)
    ]
    if len(mixed) >= 2 and len(mixed) * 2 >= len(words):
        from chronogram import total

        v, _used = total(text)
        if 1400 <= v <= 1850:
            return str(v)
    return ""


def guess_type(kind: str, text: str, before: str = "", after: str = "") -> str:
    """One of TYPEN, or "" when nothing points to one."""
    # the more specific kind first: a dated signature is a Signatur, a
    # renovation chronogram a Bauinschrift (its year still goes into jahr)
    if _SIGNATURE_RE.search(text) or re.search(
        r"(?:Signatur|signiert)\W*$", before[-40:]
    ):
        return "Signatur"
    if _BUILDING_RE.search(text):
        return "Bauinschrift"
    if kind == "chrono" or _PRINTED_YEAR_RE.match(after):
        return "Chronogramm"
    if kind == "initials" or _MONOGRAM_RE.match(text):
        return "Monogramm"
    if kind in ("lemma", "motto") or re.search(
        r"(?:Lemma|Motto|Devise)\W*$", before[-40:]
    ):
        return "Lemma"
    if re.search(r"(?:Bau|Stifter|Weihe)inschrift", before[-80:]):
        return "Bauinschrift"
    if _BIBLE_AFTER_RE.match(after):
        return "Bibelzitat"
    return ""


def guess_params(body: str, start: int, end: int, kind: str = "") -> dict[str, str]:
    """sprache / typ / jahr as the script guesses them for body[start:end]."""
    text = body[start:end]
    ls = body.rfind("\n", 0, start) + 1
    le = body.find("\n", end)
    before = shown_text(body[max(ls, start - 160) : start])
    after = shown_text(body[end : le if le != -1 else len(body)][:60])
    lang = guess_language(text)
    typ = guess_type(kind, text, before, after)
    # a monogram or a bare run of letters (»AD«, »I.H.S.«) has no language
    if typ == "Monogramm" or not re.search(r"[^\W\d_]{3}", text):
        lang = "?"
    return {
        "sprache": "" if lang == "?" else lang,
        "typ": typ,
        "jahr": guess_year(text, after),
    }


def apply_overrides(params: dict[str, str], tokens: list[str]) -> dict[str, str]:
    """»de«, »Beischrift« (or a prefix: »Bei«), »1754«, »-jahr« / »-typ« / »-sprache«."""
    params = dict(params)
    for tok in tokens:
        tok = tok.strip()
        if not tok:
            continue
        if tok.startswith("-") and tok[1:] in params:
            params[tok[1:]] = ""
        elif re.fullmatch(r"\d{3,4}", tok):
            params["jahr"] = tok
        elif re.fullmatch(r"[a-z]{2,3}", tok):
            params["sprache"] = tok
        else:
            hits = [t for t in TYPEN if t.casefold().startswith(tok.casefold())]
            if len(hits) != 1:
                raise ValueError(f"unknown override »{tok}« (typ: {', '.join(TYPEN)})")
            params["typ"] = hits[0]
    return params


def param_string(params: dict[str, str]) -> str:
    return "".join(
        f"|{k}={params[k]}" for k in ("sprache", "typ", "jahr") if params.get(k)
    )


def _mask(body: str) -> str:
    """Body with templates and links masked (same length), except the shown
    text of an {{Entität}} (»'''{{Entität|ENGELSTURZ|…}}'''« holds a lemma).
    Existing {{Inschrift}} is masked whole, so it is never proposed again."""
    out = list(body)
    for m in _TEMPLATE_RE.finditer(body):
        keep = None
        em = _ENTITY_SHOWN_RE.match(m.group(0))
        if em and "{{" not in em.group(1):
            keep = (m.start() + em.start(1), m.start() + em.end(1))
        for i in range(m.start(), m.end()):
            if keep is None or not keep[0] <= i < keep[1]:
                out[i] = MASK
    return "".join(out)


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    """Drop surrounding spaces, trailing , ; : – and a sentence period after
    a word (not the period of an initial: »I.C.D.«)."""
    while start < end and text[start] in " /":
        start += 1
    while end > start and text[end - 1] in " ,;:–/":
        # the colon of an initial stays, like its period: »H: F:«
        if text[end - 1] == ":" and re.search(r"(?:^|[\s.:])[A-ZÄÖÜ]:$", text[start:end]):
            break
        end -= 1
    if end > start and text[end - 1] == "." and re.search(r"\w{2}\.$", text[start:end]):
        end -= 1
    return start, end


def _letters(s: str) -> int:
    return sum(c.isalpha() for c in s)


def _caps_runs(mline: str, bold_spans: list[tuple[int, int]]):
    """Yield (start, end, real_words) for each run of caps tokens, allowing
    » / «, » – «, numbers and abbreviations like »B.tae« inside. A run breaks
    at a lower-case word, a template, bold text, »(« and at quotation marks."""
    run: list[tuple[int, int, str]] = []  # (start, end, "w" word | "s" separator)

    def flush():
        while run and run[-1][2] == "s":
            run.pop()
        while run and run[0][2] == "s":
            run.pop(0)
        if run:
            real = [
                w
                for s, e, k in run
                if k == "w"
                for w in [mline[s:e].strip(".,;:!?'’/–-")]
                if _letters(w) >= 2 and not _NOT_WORD_RE.match(w.upper())
            ]
            yield run[0][0], run[-1][1], real
        run.clear()

    for m in re.finditer(r"\S+", mline):
        s, e, tok = m.start(), m.end(), m.group(0)
        # the book's editorial gloss inside an inscription »TO(=R)ANSLATA«,
        # »Ü(= II)« does not end the run: read it as capitals
        gloss = re.sub(r"\(\s?=\s?[A-ZÄÖÜ]{1,4}\)", lambda g: "X" * len(g[0]), tok)
        if gloss != tok and re.fullmatch(r"X+[.,;:]?", gloss):
            run.append((s, e, "s"))  # a gloss standing alone »Ü (=II)«
            continue
        tok = gloss
        # the book's completion inside a word »GAVD[E]BVNT«, »DE[O]« is part of it
        tok = re.sub(
            r"(?<=[A-ZÄÖÜ])\[[A-ZÄÖÜ]{1,4}\]|\[[A-ZÄÖÜ]{1,4}\](?=[A-ZÄÖÜ])",
            lambda g: "X" * len(g[0]),
            tok,
        )
        if (
            MASK in tok
            or "''" in tok
            or tok.startswith(("(", "["))
            or any(bs <= s < be for bs, be in bold_spans)
        ):
            yield from flush()
            continue
        if tok.startswith(("»", "›")):
            yield from flush()
            s, tok = s + 1, tok[1:]
        lead = len(tok) - len(re.sub(r"^(?:<[^>]+>)+", "", tok))  # <i>INRI</i>
        s, tok = s + lead, tok[lead:]
        # a closing quote, bracket or tag ends the run: »… ERAT</i>)«, »… PARATUS).«
        cm = re.search(r"(?:[«‹)\]]|</?[a-z]+>)", tok)
        close = cm is not None
        if close:
            e, tok = s + cm.start(), tok[: cm.start()]
        letters = [c for c in re.sub(r"<[^>]+>", "", tok) if c.isalpha()]
        if tok and _SEP_TOK_RE.match(tok):
            run.append((s, e, "s"))
        elif (
            letters
            and (
                all(c.isupper() for c in letters)
                # a chronogram word »FeLIX«, »SanCto«, »AEDes« counts:
                # capitals beyond the first two are Roman numerals;
                # »In«, »Die«, »NW-Ecke« do not
                or len(letters) >= 3
                and letters[0].isupper()
                and all(c in "IVXLCDMUJ" for c in letters[2:] if c.isupper())
                and any(c in "IVXLCDM" for c in letters[1:] if c.isupper())
                or _ABBR_TOK_RE.match(tok)
            )
        ):
            run.append((s, e, "w"))
        else:
            yield from flush()
            continue
        if close:
            yield from flush()
    yield from flush()


def candidates(body: str) -> list[Cand]:
    masked = _mask(body)
    found: list[Cand] = []

    def add(s: int, e: int, kind: str, li: int) -> None:
        s, e = _trim(body, s, e)
        if e - s < 3:
            return
        for c in list(found):
            if s <= c.start and c.end <= e:  # a larger find swallows a smaller one
                found.remove(c)
            elif s < c.end and c.start < e:
                return
        found.append(Cand(s, e, kind, li))

    pos, in_lit = 0, False
    for li, line in enumerate(body.split("\n"), 1):
        base, mline = pos, masked[pos : pos + len(line)]
        pos += len(line) + 1
        if line.lstrip().startswith("=="):
            in_lit = bool(_LIT_RE.match(line.strip()))
        if in_lit or _SKIP_LINE_RE.match(line) or not line.strip():
            continue
        bold_spans = [(m.start(1), m.end(1)) for m in _BOLD_RE.finditer(mline)]
        has_kw = lambda s, ml=mline: bool(_KEYWORD_RE.search(ml[max(0, s - 120) : s]))

        # bold caps titles: an emblem lemma reads as Latin, a German title is no inscription
        for bs, be in bold_spans:
            # only the visible part: »'''{{Entität|ENGELSTURZ|…}}'''« -> ENGELSTURZ
            inner = mline[bs:be].strip(MASK)
            if not inner or MASK in inner:
                continue
            bs = bs + mline[bs:be].index(inner)
            be = bs + len(inner)
            if (
                inner == inner.upper()
                and _letters(inner) >= 4
                and not inner.endswith(":")
                and guess_language(inner) == "la"
            ):
                add(base + bs, base + be, "lemma", li)
        # caps runs in running text — before chronograms: a chronogram is often
        # the end of a longer caps inscription (Arnried); a single caps word
        # counts right after a keyword (»Götzenbild mit der Inschrift DOLVM«)
        for s, e, real in _caps_runs(mline, bold_spans):
            if (
                len(real) >= 2
                and _letters(" ".join(real)) >= 6
                or "/" in mline[s:e]
                and real
                or real
                and len(real[0]) >= 4
                and has_kw(s)
            ):
                add(base + s, base + e, "caps", li)
        # chronograms before »(= 1779)«
        for m in _CHRONO_YEAR_RE.finditer(mline):
            seg = _chrono_before(mline[: m.start()])
            if seg:
                s = mline.rfind(seg, 0, m.start())
                add(base + s, base + s + len(seg), "chrono", li)
        # »quotations« after an inscription keyword
        for m in _QUOTE_RE.finditer(mline):
            if has_kw(m.start()) and MASK not in m.group(1):
                add(base + m.start(1), base + m.end(1), "quote", li)
        for m in _INITIALS_RE.finditer(mline):
            add(base + m.start(), base + m.end(), "initials", li)
        # a short motto right after an entry head: »24 Süß allein kann ich seyn. (Inschrift …)«
        hm = _ENTRY_HEAD_RE.match(mline)
        if hm and not mline[hm.end() :].startswith("'''"):
            rest = mline[hm.end() :]
            mm = re.match(r"([^.!?;\x00]{6,90}[.!?])\s+(?:–\s|\(Inschrift)", rest)
            if mm and len(mm.group(1).split()) >= 2:
                add(base + hm.end(), base + hm.end() + mm.end(1), "motto", li)
    return sorted(found, key=lambda c: c.start)


def _chrono_before(text: str) -> str:
    """The chronogram before »(= 1779)«: tokens back to a dash, colon, »
    or a word without a Roman-numeral capital (chronogram.py's rule)."""
    out: list[str] = []
    for tok in reversed(text.rstrip().split()[-40:]):
        if MASK in tok or tok in ("–", "-") or tok.endswith((":", "»")):
            break
        if (
            tok != "/"
            and not re.search(r"[IVXLCDM]", re.sub(r"^[A-ZÄÖÜ]", "", tok))
            and not re.fullmatch(r"[IVXLCDM][a-z]*\W*", tok)
        ):
            break
        # an all-caps chronogram is not continued by a capitalised prose word
        # (»am Chorbogen OMNIPOTENTI …«); mixed-case ones (»Deo«) still are
        if (
            re.fullmatch(r"[IVXLCDM][a-zäöüß]+\W*", tok)
            and out
            and all(t.isupper() for t in out if t != "/")
        ):
            break
        out.append(tok)
    words = [t for t in out if t != "/"]
    return " ".join(reversed(out)).strip("«» ") if len(words) >= 2 else ""


def wrap_span(body: str, start: int, end: int, params: str = "") -> str:
    text = body[start:end]
    if "|" in text or "{{" in text:
        raise ValueError(f"cannot wrap »{text}«: contains | or a template")
    first = f"1={text}" if "=" in text else text
    return body[:start] + "{{" + TPL + "|" + first + params + "}}" + body[end:]


def _bounded_pattern(text: str) -> str:
    """text as a regex that matches whole words only: »MA« not inside »MARIA«."""
    return ((r"(?<!\w)" if re.match(r"\w", text) else "") + re.escape(text)
            + (r"(?!\w)" if re.search(r"\w$", text) else ""))


def find_all_unwrapped(body: str, text: str) -> list[int]:
    """Offsets of every whole-word occurrence of text that is not inside a
    template parameter (»|titel=…«) or an existing {{Inschrift}}."""
    masked = _mask(body)
    return [m.start() for m in re.finditer(_bounded_pattern(text), body)
            if MASK not in masked[m.start():m.end()]]


def find_unwrapped(body: str, text: str, frm: int = 0) -> int:
    """First such occurrence at or after frm; -1 if none."""
    return next((i for i in find_all_unwrapped(body, text) if i >= frm), -1)


# --- used by finalize.py ------------------------------------------------------


_GALLERY_RE = re.compile(r"<gallery\b[^>]*>.*?</gallery>", re.S)
_THUMB_RE = re.compile(r"\[\[(?:File|Datei):[^\]]*\]\]")


def _occurrences(body: str, text: str, bounded: bool) -> list[tuple[int, bool]]:
    """(offset, in a caption) of every occurrence of `text` outside templates
    and links; `bounded`: only as a whole word (»ME« not in »MONOGRAMME«)."""
    masked = list(_mask(body))
    captions = [(m.start(), m.end()) for m in _GALLERY_RE.finditer(body)]
    # the caption of a thumb counts as caption text, not as a masked link
    for m in _THUMB_RE.finditer(body):
        link = m.group(0)
        depth, cut = 0, None
        for i, ch in enumerate(link):
            depth += (link[i:i + 2] == "{{") - (link[i - 1:i + 1] == "}}" if i else 0)
            if ch == "|" and depth == 0:
                cut = i + 1
        if cut is None:
            continue
        a, b = m.start() + cut, m.end() - 2
        for t in _TEMPLATE_RE.finditer(body, a, b):
            a2 = t.start()
            if a2 > a:
                masked[a:a2] = body[a:a2]
            a = t.end()
        if b > a:
            masked[a:b] = body[a:b]
        captions.append((m.start() + cut, m.end()))
    masked = "".join(masked)
    pat = re.escape(text)
    if bounded:
        pat = (r"(?<!\w)" if re.match(r"\w", text) else "") + pat + (
            r"(?!\w)" if re.search(r"\w$", text) else "")
    out = []
    for m in re.finditer(pat, body):
        if MASK not in masked[m.start():m.end()]:
            out.append((m.start(), any(a <= m.start() < b for a, b in captions)))
    return out


def unwrap_all(body: str) -> tuple[str, list[tuple]]:
    """Body without {{Inschrift}}, and per inscription (text, params, k, in
    caption, bounded): it is the k-th such occurrence of its text (whole word
    or not, in a gallery caption or not) — rewrap() puts it back there."""
    found, parts, pos, length = [], [], 0, 0
    for m in INSCHRIFT_RE.finditer(body):
        before = body[pos:m.start()]
        parts += [before, m.group(1)]
        found.append((m.group(1), m.group(2), length + len(before)))
        length += len(before) + len(m.group(1))
        pos = m.end()
    plain = "".join(parts) + body[pos:]
    items = []
    for text, params, at in found:
        after = plain[at + len(text):at + len(text) + 1]
        bounded = not (at > 0 and re.match(r"\w", plain[at - 1]) and re.match(r"\w", text)) and not (
            after and re.match(r"\w", after) and re.search(r"\w$", text))
        occ = _occurrences(plain, text, bounded)
        here = next(((p, c) for p, c in occ if p == at), None)
        if here is None:
            items.append((text, params, None, False, bounded))
            continue
        k = [p for p, c in occ if c == here[1]].index(at)
        items.append((text, params, k, here[1], bounded))
    return plain, items


def rewrap(body: str, items: list[tuple]) -> tuple[str, list[str]]:
    """Wrap each inscription again at the same occurrence it had (counted
    among the whole-word occurrences outside templates, captions apart from
    running text); last first, so the counts before each stay valid. Returns
    the body and the texts that could not be found (printed as a warning by
    finalize)."""
    lost = []
    for item in reversed(items):
        text, params = item[0], item[1]
        k, caption, bounded = item[2:5] if len(item) >= 5 else (None, False, True)
        occ = _occurrences(body, text, bounded)
        same = [p for p, c in occ if c == caption]
        if k is not None and k < len(same):
            i = same[k]
        else:
            # not found where it was: the first whole-word one outside captions
            i = next((p for p, c in _occurrences(body, text, True) if not c), -1)
        if i == -1:
            lost.append(text)
            continue
        body = wrap_span(body, i, i + len(text), params)
    return body, lost[::-1]


# --- CLI ----------------------------------------------------------------------


def _ids(spec: str, n: int) -> dict[int, list[str]]:
    """»1,3:de:Bei,5-7« -> {1: [], 3: ["de", "Bei"], 5: [], 6: [], 7: []}."""
    if spec == "all":
        return {i: [] for i in range(1, n + 1)}
    if spec == "none":
        return {}
    out: dict[int, list[str]] = {}
    for part in spec.split(","):
        num, *over = part.strip().split(":")
        a, _, b = num.partition("-")
        for i in range(int(a), int(b or a) + 1):
            out[i] = over
    return out


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("article", type=Path)
    ap.add_argument(
        "--wrap",
        help="candidate numbers to wrap: 1,3:de:Bei:1754,5-7, all (with --set) or none (only --text)",
    )
    ap.add_argument(
        "--set",
        action="append",
        default=[],
        help="override guesses with --wrap all: »3:de:Beischrift« (repeatable)",
    )
    ap.add_argument(
        "--except",
        dest="exclude",
        default="",
        help="numbers to leave out of --wrap all",
    )
    ap.add_argument(
        "--text",
        action="append",
        default=[],
        help="exact string to wrap, overrides after | : »Süß allein|de|Lemma«; "
        "add |all for every occurrence or |#2 for the second not yet wrapped one (repeatable)",
    )
    args = ap.parse_args()

    text = args.article.read_text(encoding="utf-8")
    template_block, _fields, body = parse_article_file(text)
    cands = candidates(body)

    if not args.wrap and not args.text:
        if not cands:
            print("  [OK] no candidates")
        for n, c in enumerate(cands, 1):
            t = c.text(body)
            g = guess_params(body, c.start, c.end, c.kind)
            ls = body.rfind("\n", 0, c.start) + 1
            ctx = body[max(ls, c.start - 40) : c.start].replace("\n", " ")
            print(
                f"[{n}] L{c.line} {c.kind:<8} {g['sprache'] or '?':<2} {g['typ'] or '-':<12} "
                f"{g['jahr'] or '-':<4} »{t}«  …{ctx[-40:]}"
            )
        already = len(INSCHRIFT_RE.findall(body))
        if already:
            print(f"  ({already} already marked)")
        return

    spans: dict[tuple[int, int], dict[str, str]] = {}
    missed: list[str] = []
    try:
        if args.wrap:
            chosen = _ids(args.wrap, len(cands))
            for i in _ids(args.exclude, len(cands)) if args.exclude else {}:
                chosen.pop(i, None)
            for spec in args.set:
                chosen.update(
                    {i: o for i, o in _ids(spec, len(cands)).items() if i in chosen}
                )
            bad = [i for i in chosen if not 1 <= i <= len(cands)]
            if bad:
                sys.exit(f"no such candidate: {bad} (1–{len(cands)})")
            for i, over in sorted(chosen.items()):
                c = cands[i - 1]
                spans[(c.start, c.end)] = apply_overrides(
                    guess_params(body, c.start, c.end, c.kind), over
                )
        # longest first, so a shorter string never takes the place of a longer
        # one that contains it
        for spec in sorted(args.text, key=lambda x: -len(x.split("|")[0])):
            t, *over = spec.split("|")
            which = [o.strip() for o in over if o.strip() == "all" or re.fullmatch(r"#\d+", o.strip())]
            over = [o for o in over if o.strip() not in which]
            occ = find_all_unwrapped(body, t)
            # #k counts every occurrence; otherwise skip those inside a span
            # chosen earlier in this run
            free = [i for i in occ if not any(s < i + len(t) and i < e for s, e in spans)]
            if not which:
                free = free[:1]
            elif which[-1] != "all":
                k = int(which[-1][1:])
                free = occ[k - 1:k]
            if not free:
                missed.append(t)
                continue
            if re.search(r"[a-zäöüß]{2}[.!?]\s+[A-ZÄÖÜ]\w*\s+\w", t):
                print(f"  [WARN] --text runs over a sentence end, check its end: »{t}«")
            for i in free:
                # the same trim as for candidates: no trailing sentence period
                s, e = _trim(body, i, i + len(t))
                spans[(s, e)] = apply_overrides(guess_params(body, s, e), over)
    except ValueError as e:
        sys.exit(str(e))
    # a span inside another one (a shorter --text inside a longer one, in
    # whatever order they were given) is dropped, not nested
    inner = [k for k in spans if any(o != k and o[0] <= k[0] and k[1] <= o[1] for o in spans)]
    for k in inner:
        print(f"  [SKIP] »{body[k[0]:k[1]]}« lies inside another wrapped span")
        del spans[k]
    keys = sorted(spans)
    for a, b in zip(keys, keys[1:]):
        if b[0] < a[1]:
            sys.exit(f"overlapping spans: »{body[a[0]:a[1]]}« and »{body[b[0]:b[1]]}«")
    for (s, e), params in sorted(spans.items(), reverse=True):  # back to front
        body = wrap_span(body, s, e, param_string(params))
    new = template_block.rstrip("\n") + "\n\n" + body.strip("\n") + "\n"
    args.article.write_text(new, encoding="utf-8")
    print(f"  [WRAPPED] {len(set(spans))} inscription(s) in {args.article}")
    for t in missed:
        print(f"  [NOT FOUND] --text (or already wrapped, or the text differs): »{t}«")
    if missed:
        sys.exit(2)


if __name__ == "__main__":
    main()
