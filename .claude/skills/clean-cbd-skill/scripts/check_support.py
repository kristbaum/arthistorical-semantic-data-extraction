#!/usr/bin/env python3
"""Find article text that neither OCR source contains — invented or misplaced text.

Pass 1 (the LLM merge) sometimes writes text that is not in the book: a whole
invented paragraph (Band01 Törringkapelle: »… die vier Evangelisten
darstellen …« for a hunting scene), an inserted connector word, or text pulled
from a neighbouring page. `ocr_diff.py` compares the two OCRs with each other
and can miss this. This script checks the *article* against the *union* of
both OCRs on the article's pages: every stretch of at least `--min` words in
which no word 4-gram occurs in either OCR is printed. (Trigrams were too
lenient: an invented clause built from common phrases — »… als Patronin der
Stadt und der hl. Veit …«, Landsberg Stadtpfarrkirche — found its trigrams
scattered over the pages.)

    uv run python .claude/skills/clean-cbd-skill/scripts/check_support.py \
        "data/formatted/Band01/{Lemma}.wiki"            # before cleaning
    uv run python .claude/skills/clean-cbd-skill/scripts/check_support.py \
        "data/cleaned/Band01/{Lemma}.wiki"              # after: should be quiet

It also lists Bible references (»Lk 3,16«) whose chapter and verse stand
together in neither OCR — pass 1 sometimes invented or »corrected« them.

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
from wikitext import shown_text  # noqa: E402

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
    # wikitables: drop the markup and header row, keep the cell contents
    body = re.sub(r"^(?:\{\|.*|\|-.*|\|\}.*|!.*)$", " ", body, flags=re.M)
    body = re.sub(r"^\|\s?|\s?\|\|\s?", " ", body, flags=re.M)
    return shown_text(body)


N = 4  # n-gram length for the support check


def unsupported(art: list[str], grams: set[tuple[str, ...]], minimum: int):
    """Yield (start, end) word spans of length >= minimum not covered by any
    N-gram of the sources."""
    covered = [False] * len(art)
    for i in range(len(art) - N + 1):
        if tuple(art[i:i + N]) in grams:
            for k in range(N):
                covered[i + k] = True
    i = 0
    while i < len(art):
        if covered[i]:
            i += 1
            continue
        j = i
        while j < len(art) and not covered[j]:
            j += 1
        # a stretch of measurements (a Maße table reorders the OCR's numbers)
        # is no invented text
        wordy = sum(w.isalpha() and len(w) >= 3 for w in art[i:j])
        if j - i >= minimum and wordy >= (j - i) / 2:
            yield i, j
        i = j


_CAPTION_RE = re.compile(r"^(?:\[\[(?:File|Datei):[^|\]]*(?:\|thumb)?\|([^\]]*)\]\]|(?:File|Datei):[^|\n]*\|(.*))$", re.M)


def _raw(texts: list[str], spans: list[tuple[int, int, int]], i: int, j: int) -> str:
    """The readable OCR text of words i … j-1 (across a page break joined by a space)."""
    if j <= i:
        return ""
    parts, k = [], i
    while k < j:
        pg = spans[k][0]
        e = k
        while e + 1 < j and spans[e + 1][0] == pg:
            e += 1
        parts.append(texts[pg][spans[k][1]:spans[e][2]])
        k = e + 1
    return " ".join(parts)


ISLAND = 5   # a covered run this short between two long gaps is a stock phrase
GAP = 15     # (»in der lauretanischen litanei«), not the article's text


def _bridge_islands(cov: list[bool], first: int, last: int) -> None:
    """Uncover short covered runs that sit between two long uncovered runs, so
    a dropped passage is reported as one stretch instead of pieces that each
    fall below the length threshold."""
    runs, i = [], first
    while i <= last:
        j = i
        while j <= last and cov[j] == cov[i]:
            j += 1
        runs.append((cov[i], i, j))
        i = j
    for k in range(1, len(runs) - 1):
        c, a, b = runs[k]
        if (c and b - a <= ISLAND and not runs[k - 1][0] and not runs[k + 1][0]
                and runs[k - 1][2] - runs[k - 1][1] >= GAP
                and runs[k + 1][2] - runs[k + 1][1] >= GAP):
            for x in range(a, b):
                cov[x] = False


def missing(path: Path, fields: dict, body: str, minimum: int) -> list[tuple[str, str, str, str]]:
    """Stretches of >= minimum words that the OCR has but the article lacks.

    Walks each OCR stream (Surya, Transkribus) page by page, marks the words
    whose trigram occurs in the article (body + captions), and reports the
    uncovered stretches between the first and the last covered word — the
    article's own part of the pages, not the neighbours'. A Surya stretch
    must be confirmed by Transkribus (half its trigrams), so OCR garbage and
    page furniture drop out; a Transkribus-only stretch is reported when it is
    longer (Surya often drops lines, and the article inherits the gap)."""
    art = words(strip_markup(body)) + [w for m in _CAPTION_RE.finditer(body)
                                       for w in words(m.group(1) or m.group(2) or "")]
    agrams = {tuple(art[k:k + 3]) for k in range(len(art) - 2)}
    band, chunk = path.parent.name, int(fields["Chunk"])
    von = int(fields["Originalseitenvon"])
    bis = int(fields.get("Originalseitenbis") or von)
    streams: dict[str, list[str]] = {"surya": [], "trkb": []}
    # the readable text of each word (case, punctuation, hyphens rejoined), to
    # print a stretch ready to paste: per stream the normalised pages and the
    # (page, start, end) span of each word
    texts: dict[str, list[str]] = {"surya": [], "trkb": []}
    spans: dict[str, list[tuple[int, int, int]]] = {"surya": [], "trkb": []}
    for cdir, stem, _p in find_pages(band, chunk, von, bis):
        for key in streams:
            src = source_paths(cdir, stem)[key]
            if src and src.exists():
                norm = normalise(re.sub(r"(?m)^\s*<!--.*?-->\s*$", "", src.read_text(encoding="utf-8")))
                pg = len(texts[key])
                texts[key].append(norm)
                for m in _WORD_RE.finditer(norm):
                    streams[key].append(fold(m.group(0)))
                    spans[key].append((pg, m.start(), m.end()))
    # text of the neighbouring articles (template davor/danach), formatted or cleaned
    ngrams: set[tuple[str, ...]] = set()
    for key in ("davor", "danach"):
        name = (fields.get(key) or "").strip()
        for root in (path.parent, REPO_ROOT / "data" / "formatted" / band):
            nb = root / f"{name}.wiki"
            if name and nb.exists():
                _t, _f, nbody = parse_article_file(nb.read_text(encoding="utf-8"))
                nw = words(strip_markup(nbody))
                ngrams |= {tuple(nw[k:k + 3]) for k in range(len(nw) - 2)}
    tgrams = {tuple(streams["trkb"][k:k + 3]) for k in range(len(streams["trkb"]) - 2)}
    sgrams = {tuple(streams["surya"][k:k + 3]) for k in range(len(streams["surya"]) - 2)}
    out = []
    for key, other, need in (("surya", tgrams, minimum), ("trkb", sgrams, minimum + 4)):
        w = streams[key]
        cov = [False] * len(w)
        for i in range(len(w) - 2):
            if tuple(w[i:i + 3]) in agrams:
                cov[i] = cov[i + 1] = cov[i + 2] = True
        if not any(cov):
            continue
        first, last = cov.index(True), len(cov) - 1 - cov[::-1].index(True)
        if key == "trkb":
            _bridge_islands(cov, first, last)
        i = first
        while i <= last:
            if cov[i]:
                i += 1
                continue
            j = i
            while j <= last and not cov[j]:
                j += 1
            seg = w[i:j]
            if len(seg) >= need:
                g = [tuple(seg[k:k + 3]) for k in range(len(seg) - 2)]
                conf = sum(x in other for x in g) / max(1, len(g))
                if sum(x in ngrams for x in g) >= 0.4 * len(g):
                    i = j
                    continue  # the neighbour's text
                wordy = sum(x.isalpha() and len(x) >= 4 for x in seg) / len(seg)
                # a long stretch is running text even with many short words
                # (Latin inscriptions, Bible sigla, »die der ist«); garbage
                # (captions, page furniture) comes in short pieces
                noisy = sum(bool(re.search(r"\d", x)) and bool(re.search(r"[a-z]", x))
                            for x in seg) / len(seg)
                long_text = len(seg) >= 40 and noisy < 0.03
                if key == "trkb" and wordy < (0.45 if long_text else 0.6):
                    i = j
                    continue  # Transkribus garbage (captions, page furniture)
                if key == "surya" and conf >= 0.5 or key == "trkb" and conf < 0.5:
                    out.append((key, " ".join(seg), _raw(texts[key], spans[key], i, j),
                                _raw(texts[key], spans[key], max(first, i - 6), i)))
            i = j
    return out


# a Bible reference: »Lk 3,16–17«, »Mt 1,19«, »1 Kor 13,4«, »Ps. 51, 10«, »Apoc 4,1«
_BOOKS = ("Gen|Ex|Exod|Lev|Num|Dtn|Deut|Jos|Ri|Judc|Rut|Ruth|Sam|Kön|Reg|Chr|Par|Esr|Neh|Tob|Jdt|Judith|"
          "Est|Makk|Mach|Job|Ijob|Hi|Ps|Psal|Psalm|Spr|Prov|Koh|Eccl|Eccli|Sir|Hld|Cant|Weish|Sap|Jes|Is|Isa|"
          "Jer|Klgl|Thr|Bar|Ez|Ezech|Dan|Hos|Os|Joel|Am|Obd|Jon|Mi|Mich|Nah|Hab|Zef|Soph|Hag|Sach|Zach|Mal|"
          "Mt|Matth|Mk|Mc|Marc|Lk|Lc|Luc|Joh|Jo|Io|Ioh|Joa|Apg|Act|Röm|Rom|Kor|Cor|Gal|Eph|Phil|Kol|Col|"
          "Thess|Tim|Tit|Phlm|Hebr|Jak|Jac|Petr|Jud|Offb|Apoc|Apk")
_REF_RE = re.compile(rf"(?<![\w,])((?:[1-4]\.?\s?)?(?:{_BOOKS}))\.?\s?(\d{{1,3}})\s?[,:]\s?(\d{{1,3}})(?!\d)")


def unsupported_refs(body: str, ocr_words: list[str]) -> list[str]:
    """Bible references of the article whose chapter and verse stand together
    in neither OCR (pass 1 invented »Lk 3,16–17« for the printed »10 1,32–33«,
    Taufkirchen). The words are compared, so »Lc. 1, 26« matches »Lc 1,26«."""
    pairs = {(ocr_words[k], ocr_words[k + 1]) for k in range(len(ocr_words) - 1)}
    out = []
    for m in _REF_RE.finditer(normalise(strip_markup(body))):
        if (m.group(2), m.group(3)) not in pairs:
            out.append(m.group(0))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("article", type=Path, nargs="+")
    ap.add_argument("--min", type=int, default=8, help="shortest stretch to report (words)")
    ap.add_argument("--missing", action="store_true",
                    help="reverse check: OCR text inside the article's part of the pages "
                         "that the article lacks (dropped passages)")
    ap.add_argument("--text", action="store_true",
                    help="with --missing: print each stretch in full as readable OCR text "
                         "(hyphens rejoined), with the words before it — ready to paste")
    args = ap.parse_args()

    found = False
    for path in args.article:
        _tpl, fields, body = parse_article_file(path.read_text(encoding="utf-8"))
        if args.missing:
            hits = missing(path, fields, body, args.min)
            if not hits:
                print(f"[OK] {path}")
                continue
            found = True
            print(f"[MISSING] {path}: {len(hits)} OCR stretch(es) not in the article")
            for key, text, raw, before in hits:
                if args.text:
                    print(f"  {key:5s} {len(text.split()):4d} w  after »…{before}«:\n    {raw}")
                else:
                    print(f"  {key:5s} {len(text.split()):4d} w  »{text[:200]}{' …' if len(text) > 200 else ''}«")
            continue
        band = path.parent.name
        chunk = int(fields["Chunk"])
        von = int(fields["Originalseitenvon"])
        bis = int(fields.get("Originalseitenbis") or von)
        grams: set[tuple[str, ...]] = set()
        ocr_words: list[str] = []
        # one spread of slack: the printed range is sometimes a page short
        pages = find_pages(band, chunk, von - 2, bis + 2)
        for cdir, stem, _printed in pages:
            for key in ("surya", "trkb"):
                p = source_paths(cdir, stem)[key]
                if p and p.exists():
                    w = words(p.read_text(encoding="utf-8"))
                    grams |= {tuple(w[k:k + N]) for k in range(len(w) - N + 1)}
                    ocr_words += w + [""]
        if not grams:
            print(f"[SKIP] {path}: no OCR pages found")
            continue
        raw = _WORD_RE.findall(normalise(strip_markup(body)))
        art = [fold(w) for w in raw]
        spans = list(unsupported(art, grams, args.min))
        refs = unsupported_refs(body, ocr_words)
        if refs:
            found = True
            print(f"[REF] {path}: {len(refs)} Bible reference(s) whose chapter,verse is in neither OCR "
                  f"(invented by pass 1?): {'; '.join(refs)}")
        if not spans:
            if not refs:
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
