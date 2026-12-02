#!/usr/bin/env python3
"""Add up a chronogram: the capital Roman-numeral letters of an inscription.

Settles OCR misreadings of single letters (I/l, C/G, V/U) without the scan:
the printed year (»(= 1779)« after the inscription, or --year) must equal
the sum. Lists which capitals were counted.

    S=.claude/skills/clean-cbd-skill/scripts
    uv run python $S/chronogram.py "DVLCe MoIsI pIgnVs ChrIstI" --year 1779
    # every chronogram of an article that the book resolves with »(= YYYY)«:
    uv run python $S/chronogram.py --file "data/cleaned/Band01/X.wiki"

Counted: I V X L C D M (also U = V and J = I, which some inscriptions use
for the numeral; pass --strict to count only I V X L C D M). W counts as
two V (10) only with --w.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def total(text: str, strict: bool = False, w: bool = False) -> tuple[int, str]:
    vals = dict(VALUES)
    if not strict:
        vals |= {"U": 5, "J": 1}
    if w:
        vals["W"] = 10
    text = re.sub(r"\{\{[^{}|]*\|([^{}|]*)[^{}]*\}\}|<[^>]+>|'{2,}", r"\1", text)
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
                and not re.fullmatch(r"[IVXLCDM][a-z]*\W*", tok):
            break
        out.append(tok)
    return " ".join(reversed(out)).strip("«» ")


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
        body = a.file.read_text(encoding="utf-8")
        for m in re.finditer(r"\(\s*=\s*(1[0-8]\d\d)\s*\)", body):
            items.append((_before(body[:m.start()]), int(m[1])))
    if not a.text and not a.file:
        ap.error("give a text or --file")
    if not items:
        print("  no »(= YYYY)« chronograms found")
    for text, year in items:
        s, used = total(text, a.strict, a.w)
        verdict = "" if year is None else ("  OK" if s == year else f"  MISMATCH: printed {year}, diff {s - year:+d}")
        print(f"{s:5d}{verdict}  [{used}]  {text[:80]}")
        letters = re.sub(r"[^A-Za-zÄÖÜäöü]", "", text)
        if len(letters) >= 8 and letters.isupper() and year and s != year:
            print("       ALL CAPS: pass 1 may have flattened the printed mixed case "
                  "(chronogram letters are the capitals) — restore it from the scan")


if __name__ == "__main__":
    main()
