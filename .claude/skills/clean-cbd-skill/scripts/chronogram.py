#!/usr/bin/env python3
"""Add up a chronogram: the capital Roman-numeral letters of an inscription.

Settles OCR misreadings of single letters (I/l, C/G, V/U) without the scan:
the printed year (»(= 1779)« or »… ergibt die Jahreszahl 1779« after the
inscription, or --year) must equal
the sum. Lists which capitals were counted.

    S=.claude/skills/clean-cbd-skill/scripts
    uv run python $S/chronogram.py "DVLCe MoIsI pIgnVs ChrIstI" --year 1779
    # every chronogram of an article that the book resolves with »(= YYYY)«:
    uv run python $S/chronogram.py --file "data/cleaned/Band01/X.wiki"

Counted: I V X L C D M (also U = V and J = I, which some inscriptions use
for the numeral; pass --strict to count only I V X L C D M). W counts as
two V (10) only with --w; without it a sum that matches only with
W = VV is reported as »OK (W counted as VV = 10)«.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from wikitext import shown_text

VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


# the book's gloss on a letter read as a numeral: »Ü(= II)« counts as II
_GLOSS_RE = re.compile(r"(\w)\s?\(\s*=\s*([IVXLCDM]+)\s*\)")


def _gloss(text: str) -> str:
    return _GLOSS_RE.sub(r"\2", text)


def total(text: str, strict: bool = False, w: bool = False) -> tuple[int, str]:
    text = _gloss(text)
    vals = dict(VALUES)
    if not strict:
        vals |= {"U": 5, "J": 1}
    if w:
        vals["W"] = 10
    text = re.sub(r"<[^>]+>|'{2,}", "", shown_text(text))
    used = [c for c in text if c in vals]
    return sum(vals[c] for c in used), "".join(used)


def _before(text: str) -> str:
    """The chronogram before »(= 1779)«: words back to a dash, a colon, a »
    or a word without a capital numeral (»DVLCe LIgnVM / saLVs orbIs«)."""
    out = []
    for tok in reversed(text.rstrip().split()[-40:]):
        if tok in ("–", "-") or tok.endswith((":", "»")) or tok.startswith("»") and out:
            if tok.startswith("»"):
                out.append(tok.lstrip("»"))
            break
        if tok != "/" and not re.search(r"[IVXLCDM]", re.sub(r"^[A-ZÄÖÜ]", "", tok)) \
                and not re.fullmatch(r"[IVXLCDM][a-zäöüß]*\W*", tok):
            break
        out.append(tok)
    return " ".join(reversed(out)).strip("«» ")


_BOUNDARY_RE = re.compile(r"\(\s*=\s*1[0-8]\d\d\s*[),]|Chronogramm\w*|[:»\n]|'''")
# the same without the colon: colons stand inside chronograms (»Deo:/DeI … VIrgInI:/«)
_BOUNDARY_NOCOLON_RE = re.compile(r"\(\s*=\s*1[0-8]\d\d\s*[),]|Chronogramm\w*|[»\n]|'''")
_FIELD_REF_RE = re.compile(r"\(\s*[A-Z]{1,2}(?:<sub>[^<]*</sub>)?\s*\)")


def _segment(text: str, colons: bool = True) -> str:
    """The whole run before »(= 1779)« back to the previous chronogram's year,
    the word »Chronogramm(e)«, a colon, a », a label or the paragraph start —
    the chronogram can span commas, dashes and words without numerals
    (»seXCentIs, … AnnIs post MILLe, ECCLesIa …«, Bad Kohlgrub). Field
    references between its words are dropped (»OMnes (D<sub>1</sub>) – QVI …«)."""
    tail = text[-600:]
    rx = _BOUNDARY_RE if colons else _BOUNDARY_NOCOLON_RE
    start = max((m.end() for m in rx.finditer(tail)), default=0)
    return _FIELD_REF_RE.sub(" ", tail[start:]).strip(" «»")


def _settle(text: str, year: int, strict: bool, w: bool) -> str | None:
    """Drop ordinary words at the front (»und«, »an der Emporenbrüstung«, »des
    Langhauses«) while that makes the sum match the printed year."""
    toks = text.split()
    while len(toks) > 1 and re.fullmatch(r"[A-ZÄÖÜ]?[a-zäöüß]+\W*|\W+", toks[0]):
        toks = toks[1:]
        if total(" ".join(toks), strict, w)[0] == year:
            return " ".join(toks)
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("text", nargs="?")
    ap.add_argument("--year", type=int)
    ap.add_argument("--file", type=Path, help="check the text before every »(= YYYY)« (stops at a dash, colon or a word without numerals — pass the full text by hand when it is cut short)")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--w", action="store_true")
    a = ap.parse_args()
    items: list[tuple[str, int | None]] = []
    if a.text:
        items.append((a.text, a.year))
    if a.file:
        raw = a.file.read_text(encoding="utf-8")
        body = _gloss(shown_text(raw))
        # inscriptions already marked as chronograms: their whole text is the
        # chronogram (also the line before a » / «)
        marked = [_gloss(shown_text(t)).strip() for t in re.findall(
            r"\{\{Inschrift\|([^|{}]*)\|[^{}]*typ=Chronogramm[^{}]*\}\}", raw)]
        # »… (= 1779)« and the prose form »DeXtra … VInDex IgnaVos ergibt die
        # Jahreszahl 1735« (chronogram right before the verb)
        for m in re.finditer(r"(?:\(|(?<=«) )\s*=\s*(1[0-8]\d\d)\s*[),;]"
                             r"|«?\s+ergibt(?: ebenfalls)? die Jahreszahl (1[0-8]\d\d)\b", body):
            year = int(m[1] or m[2])
            # the short run (back to a dash or a word without numerals) or the
            # whole run since the last boundary — whichever adds up, else the
            # short one is reported
            short, whole = _before(body[:m.start()]), _segment(body[:m.start()])
            pick = short
            before = body[:m.start()].rstrip(" «»")
            own = [t for t in marked if t and before.endswith(t)]
            for cand in (*own, short, whole, _segment(body[:m.start()], colons=False)):
                if total(cand, a.strict, a.w)[0] == year:
                    pick = cand
                    break
                settled = _settle(cand, year, a.strict, a.w)
                if settled:
                    pick = settled
                    break
            items.append((pick, year))
    if not a.text and not a.file:
        ap.error("give a text or --file")
    if not items:
        print("  no »(= YYYY)« chronograms found")
    for text, year in items:
        s, used = total(text, a.strict, a.w)
        if year is not None and s != year:
            # an ordinary capitalised word before the chronogram (»des
            # Langhauses tVo VIrgo …«) is caught by _before(): drop leading
            # words with only an initial capital while that settles the sum
            toks = text.split()
            while toks and re.fullmatch(r"[IVXLCDMUJ][a-zäöüß]+\W*", toks[0]):
                toks = toks[1:]
                s2, used2 = total(" ".join(toks), a.strict, a.w)
                if s2 == year:
                    text, s, used = " ".join(toks), s2, used2
                    break
        verdict = "" if year is None else (
            "  OK" if s == year else
            "  OK (millennium left out — no M in the chronogram)" if s - year == -1000 else
            "  OK (W counted as VV = 10)" if not a.w and "W" in text
            and total(text, a.strict, True)[0] == year else
            f"  MISMATCH: printed {year}, diff {s - year:+d}")
        print(f"{s:5d}{verdict}  [{used}]  {text[:80]}")
        letters = re.sub(r"[^A-Za-zÄÖÜäöü]", "", text)
        if len(letters) >= 8 and letters.isupper() and year and s != year:
            print("       ALL CAPS: pass 1 may have flattened the printed mixed case "
                  "(chronogram letters are the capitals) — restore it from the scan")


if __name__ == "__main__":
    main()
