#!/usr/bin/env python3
"""Compare an original CbDD article with its cleaned version.

Cleaning may reformat, rejoin and correct OCR, but it must not drop or invent
content. This script reports what a reviewer should look at:

  - the {{Artikel …}} template block differs (must be byte-identical)
  - [[File:…]] / <gallery> File: targets that are missing, added or reordered
  - numbers (years, measurements, page numbers) lost or added
  - words lost or added, ignoring markup, punctuation, hyphenation and case
    (identifier links [[:File:…|A<sub>2</sub>]] count as their label only,
    {{Abk|…}} as the abbreviation it wraps, {{Entität|…}} as its
    shown text)
  - the body shrinking or growing by more than --max-ratio

Blocks moved to or from a neighbour article with move.py ({clean-root}/
_moves.jsonl) are taken into account: they are expected to be missing from
the article they left and present in the one they went to.

Usage:
    python .claude/skills/clean-cbd-skill/scripts/check_preservation.py \\
        data/formatted/Band01/Lemma.wiki out/Band01/Lemma.wiki

    # every article of a cleaned folder against data/formatted
    python .claude/skills/clean-cbd-skill/scripts/check_preservation.py \\
        --orig-root data/formatted --clean-root out [--band Band01]

Exit code 1 if any article has a blocking problem (template changed, images
lost, length out of bounds); word/number differences are only reported.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "src"))

from articles.helpers import parse_article_file  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from move import adjustments  # noqa: E402  (text moved between neighbours)
from recrop import new_files  # noqa: E402  (crops cut from the scan)


_CROP_RE = re.compile(r"^(?P<chunk>.+_chunk\d+)_(?P<page>p\d+)_img\d+\.\w+$")


def _on_surya_page(fname: str) -> bool:
    """True if the crop is embedded on its own Surya page
    (data/extracted/{chunk}/wiki/{pNNN}.wiki)."""
    m = _CROP_RE.match(fname)
    if not m:
        return False
    page = REPO_ROOT / "data" / "extracted" / m["chunk"] / "wiki" / f"{m['page']}.wiki"
    return page.exists() and fname in page.read_text(encoding="utf-8")

# [[File:X.jpg|thumb|…]] and, inside <gallery>, lines "File:X.jpg|caption"
_FILE_RE = re.compile(r"(?:\[\[|^[ \t]*)(?:File|Datei):([^|\]\n]+)", re.M)
# the |thumb / |mini option disappears when an image moves into a gallery
_THUMB_RE = re.compile(r"\|(?:thumb|mini)\b")
_NUMBER_RE = re.compile(r"\d+(?:[,.]\d+)?")
# only real tags, never across a line: a stray »Hochzeit< bedeutet« (an OCR'd ›) must
# not swallow the text up to the next »>« (Alter Festsaal)
_TAG_RE = re.compile(r"</?(?:sub|sup|br|gallery|i|b|u|s|small|big|ref|blockquote|math|center|span|div|nowiki|poem)\b[^<>\n]*/?>", re.I)
_WORD_RE = re.compile(r"[^\W\d_]+")
# Joins hyphenated line-end remnants: "Chrono- gramm", "Moos¬ müller"
_HYPHEN_GAP_RE = re.compile(r"(\w)[-¬]\s+(\w)")


# [[:File:X.jpg|A<sub>2</sub>]] identifier links -> their label
_FILE_LINK_RE = re.compile(r"\[\[:(?:File|Datei):[^|\]]*\|([^\]]*)\]\]")


# {{Abk|key}} / {{Abk|key|shown}} -> the text as printed
_ABK_RE = re.compile(r"\{\{Abk\|([^|}]*)(?:\|([^|}]*))?[^}]*\}\}")


# {{Entität|text|rolle=…|bild=…|qid=…}} -> text (after {{Abk}} is gone)
_POPOVER_RE = re.compile(
    r"\{\{Entität\|(?:1=)?([^{}]*?)(?:\|(?:rolle|titel|bild|qid|id)=[^|{}]*)*\}\}")


def _unlink(body: str) -> str:
    body = _ABK_RE.sub(lambda m: m.group(2) or m.group(1), body)
    body = _POPOVER_RE.sub(r"\1", body)
    return _THUMB_RE.sub("", _FILE_LINK_RE.sub(r"\1", body))


def _strip_markup(body: str) -> str:
    text = _FILE_RE.sub(" ", _unlink(body))
    text = re.sub(r"\[\[(?:File|Datei):[^\]]*\]\]", " ", text)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = _TAG_RE.sub(" ", text)
    text = re.sub(r"^\{\|.*$", " ", text, flags=re.M)  # table start + attributes
    text = re.sub(r"'{2,}|={2,}|\{\||\|\}|\|-|!!|\|\||^[*!|]", " ", text, flags=re.M)
    return _HYPHEN_GAP_RE.sub(r"\1\2", text)


def _words(body: str) -> Counter:
    return Counter(w.lower() for w in _WORD_RE.findall(_strip_markup(body)))


def _numbers(body: str) -> Counter:
    text = _FILE_RE.sub(" ", _unlink(body))
    text = re.sub(r"</?gallery\b[^>]*>", " ", text)  # heights="160" is markup
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    return Counter(_NUMBER_RE.findall(text))


def _files(body: str) -> list[str]:
    return [m.strip() for m in _FILE_RE.findall(body)]


def _fmt(counter: Counter, limit: int = 25) -> str:
    items = [f"{k}×{v}" if v > 1 else k for k, v in counter.most_common(limit)]
    more = len(counter) - limit
    return ", ".join(items) + (f" … (+{more})" if more > 0 else "")


def compare(orig_text: str, clean_text: str, max_ratio: float,
            moved_out: str = "", moved_in: str = "") -> tuple[list[str], bool]:
    """Return (report lines, blocking) for one article pair.

    moved_out / moved_in: blocks recorded in the move ledger (move.py) that
    left this article for a neighbour or came in from one — they are expected
    to be missing / present."""
    o_tpl, _, o_body = parse_article_file(orig_text)
    c_tpl, _, c_body = parse_article_file(clean_text)
    report: list[str] = []
    blocking = False
    if moved_out or moved_in:
        report.append(f"INFO  move ledger: {len(_files(moved_out))} image(s) and "
                      f"{len(_strip_markup(moved_out))} chars moved out, "
                      f"{len(_files(moved_in))} image(s) and {len(_strip_markup(moved_in))} chars moved in")

    if o_tpl.strip() != c_tpl.strip():
        report.append("BLOCK template block differs")
        blocking = True

    o_files = [f for f in _files(o_body) if f not in _files(moved_out)] + _files(moved_in)
    c_files = _files(c_body)
    if Counter(o_files) != Counter(c_files):
        lost = Counter(o_files) - Counter(c_files)
        added = Counter(c_files) - Counter(o_files)
        if lost:
            report.append(f"BLOCK images lost: {_fmt(lost)}")
            blocking = True
        # a crop that exists on its Surya page was dropped by pass 1 and restored
        # (log it as RESTORED); anything else is a typo or an invented file name
        restored = Counter({f: n for f, n in added.items() if _on_surya_page(f)})
        # crops cut from the scan by recrop.py --new (MISSING fixed, log ADDED)
        recropped = Counter({f: n for f, n in added.items() if f in new_files()})
        unknown = added - restored - recropped
        if restored:
            report.append(f"WARN  images restored from the Surya page: {_fmt(restored)}")
        if recropped:
            report.append(f"WARN  images newly cut from the scan (recrop.py): {_fmt(recropped)}")
        if unknown:
            report.append(f"BLOCK images added: {_fmt(unknown)}")
            blocking = True
    elif o_files != c_files:
        report.append("WARN  images reordered")

    o_len = (len(_strip_markup(o_body)) - len(_strip_markup(moved_out))
             + len(_strip_markup(moved_in)))
    c_len = len(_strip_markup(c_body))
    if o_len and not (1 / max_ratio <= c_len / o_len <= max_ratio):
        report.append(f"BLOCK text length {o_len} → {c_len} chars")
        blocking = True

    o_nums = _numbers(o_body) - _numbers(moved_out) + _numbers(moved_in)
    c_nums = _numbers(c_body)
    if o_nums - c_nums:
        report.append(f"CHECK numbers lost: {_fmt(o_nums - c_nums)}")
    if c_nums - o_nums:
        report.append(f"CHECK numbers added: {_fmt(c_nums - o_nums)}")

    o_words = _words(o_body) - _words(moved_out) + _words(moved_in)
    c_words = _words(c_body)
    if o_words - c_words:
        report.append(f"CHECK words lost: {_fmt(o_words - c_words)}")
    if c_words - o_words:
        report.append(f"CHECK words added: {_fmt(c_words - o_words)}")

    return report, blocking


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("orig", nargs="?", type=Path, help="Original article")
    parser.add_argument("clean", nargs="?", type=Path, help="Cleaned article")
    parser.add_argument("--orig-root", type=Path, help="Root of original articles")
    parser.add_argument("--clean-root", type=Path, help="Root of cleaned articles")
    parser.add_argument("--band", help="Restrict root comparison to one band")
    parser.add_argument("--max-ratio", type=float, default=1.25,
                        help="Allowed length change factor (default 1.25)")
    args = parser.parse_args()

    if args.orig and args.clean:
        pairs = [(args.orig, args.clean)]
    elif args.orig_root and args.clean_root:
        pattern = f"{args.band}/*.wiki" if args.band else "*/*.wiki"
        pairs = [
            (args.orig_root / p.relative_to(args.clean_root), p)
            for p in sorted(args.clean_root.glob(pattern))
        ]
    else:
        parser.error("give ORIG CLEAN or --orig-root/--clean-root")

    any_blocking = False
    for orig, clean in pairs:
        if not orig.exists():
            print(f"[MISSING ORIGINAL] {orig}")
            continue
        moved_out, moved_in = adjustments(clean.parent.parent,
                                          f"{clean.parent.name}/{clean.stem}")
        report, blocking = compare(
            orig.read_text(encoding="utf-8"), clean.read_text(encoding="utf-8"),
            args.max_ratio, moved_out, moved_in,
        )
        any_blocking |= blocking
        status = "FAIL" if blocking else ("REVIEW" if report else "OK")
        print(f"[{status}] {clean}")
        for line in report:
            print(f"    {line}")

    sys.exit(1 if any_blocking else 0)


if __name__ == "__main__":
    main()
