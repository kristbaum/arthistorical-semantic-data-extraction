#!/usr/bin/env python3
"""Find article text that neither OCR source contains — invented or misplaced text.

Pass 1 (the LLM merge) sometimes writes text that is not in the book: a whole
invented paragraph (Band01 Törringkapelle: »… die vier Evangelisten
darstellen …« for a hunting scene), an inserted connector word, or text pulled
from a neighbouring page. `ocr_diff.py` compares the two OCRs with each other
and can miss this. This script checks the *article* against the *union* of
both OCRs on the article's pages: every stretch of at least `--min` words in
which no word trigram occurs in either OCR is printed.

    uv run python .claude/skills/clean-cbd-skill/scripts/check_support.py \
        "data/formatted/Band01/{Lemma}.wiki"            # before cleaning
    uv run python .claude/skills/clean-cbd-skill/scripts/check_support.py \
        "data/cleaned/Band01/{Lemma}.wiki"              # after: should be quiet

Captions, templates and markup are ignored; letters are compared
case-insensitively with umlauts folded, so OCR letter noise rarely triggers it.
Exit code 1 when something is reported.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from find_sources import REPO_ROOT, find_pages, source_paths  # noqa: E402
from ocr_diff import normalise  # noqa: E402

sys.path.insert(0, str(REPO_ROOT / "src"))
from articles.helpers import parse_article_file  # noqa: E402

_WORD_RE = re.compile(r"\w+")


def fold(w: str) -> str:
    w = unicodedata.normalize("NFKD", w.casefold())
    return "".join(c for c in w if not unicodedata.combining(c)).replace("ß", "ss")


def words(text: str) -> list[str]:
    return [fold(w) for w in _WORD_RE.findall(normalise(text))]


def strip_markup(body: str) -> str:
    """Body as plain running text: templates unwrapped to their shown text,
    image lines and galleries dropped."""
    body = re.sub(r"<gallery.*?</gallery>", " ", body, flags=re.S)
    body = re.sub(r"^\[\[(?:File|Datei):.*$", " ", body, flags=re.M)
    for _ in range(3):  # {{Entität|{{Abk|LHs}}|…}} – innermost first
        body = re.sub(r"\{\{Abk\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", body)
        body = re.sub(r"\{\{Entität\|(?:1=)?([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", body)
    return body


def unsupported(art: list[str], grams: set[tuple[str, ...]], minimum: int):
    """Yield (start, end) word spans of length >= minimum not covered by any
    trigram of the sources."""
    covered = [False] * len(art)
    for i in range(len(art) - 2):
        if tuple(art[i:i + 3]) in grams:
            covered[i] = covered[i + 1] = covered[i + 2] = True
    i = 0
    while i < len(art):
        if covered[i]:
            i += 1
            continue
        j = i
        while j < len(art) and not covered[j]:
            j += 1
        if j - i >= minimum:
            yield i, j
        i = j


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("article", type=Path, nargs="+")
    ap.add_argument("--min", type=int, default=8, help="shortest stretch to report (words)")
    args = ap.parse_args()

    found = False
    for path in args.article:
        _tpl, fields, body = parse_article_file(path.read_text(encoding="utf-8"))
        band = path.parent.name
        chunk = int(fields["Chunk"])
        von = int(fields["Originalseitenvon"])
        bis = int(fields.get("Originalseitenbis") or von)
        grams: set[tuple[str, ...]] = set()
        # one spread of slack: the printed range is sometimes a page short
        pages = find_pages(band, chunk, von - 2, bis + 2)
        for cdir, stem, _printed in pages:
            for key in ("surya", "trkb"):
                p = source_paths(cdir, stem)[key]
                if p and p.exists():
                    w = words(p.read_text(encoding="utf-8"))
                    grams |= {tuple(w[k:k + 3]) for k in range(len(w) - 2)}
        if not grams:
            print(f"[SKIP] {path}: no OCR pages found")
            continue
        raw = _WORD_RE.findall(normalise(strip_markup(body)))
        art = [fold(w) for w in raw]
        spans = list(unsupported(art, grams, args.min))
        if not spans:
            print(f"[OK] {path}")
            continue
        found = True
        n = sum(j - i for i, j in spans)
        print(f"[UNSUPPORTED] {path}: {len(spans)} stretch(es), {n} words in neither OCR")
        for i, j in spans:
            text = " ".join(raw[i:j])
            print(f"  {j - i:4d} w  »{text[:220]}{' …' if len(text) > 220 else ''}«")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
