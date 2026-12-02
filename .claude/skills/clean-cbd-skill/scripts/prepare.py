#!/usr/bin/env python3
"""Step 1 of the per-article procedure in one call.

Picks the article(s) and prints, per article: the body with line numbers,
`check_headings.py`, `ocr_diff.py` without the ORDER lines, `check_support.py`
(text in neither OCR: invented or misplaced) and
`page_images.py` (which also writes the captions sheets to read next).

    S=.claude/skills/clean-cbd-skill/scripts
    # next article not finished in the target (no done stamp; skips |Meta=):
    uv run python $S/prepare.py --target data/cleaned --band Band01
    # just list the next five:
    uv run python $S/prepare.py --target data/cleaned --band Band01 --list 5
    # a given article (--target also shows its pending moves, move.py):
    uv run python $S/prepare.py "data/formatted/Band01/Aich, Wallfahrtskirche Maria Aich.wiki" \
        --target data/cleaned
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

from articles.helpers import iter_formatted_articles, parse_article_file  # noqa: E402
from report import is_done, part_path  # noqa: E402


def pending(target: Path, band: str | None):
    for path in iter_formatted_articles(band):
        _, fields, _ = parse_article_file(path.read_text(encoding="utf-8"))
        if fields.get("Meta", "").strip():
            continue
        # finished = report part with a done stamp; a .wiki without one is an
        # interrupted run and is cleaned again
        if is_done(part_path(target, path.parent.name, path.stem)):
            continue
        yield path


def run(script: str, path: Path, drop: str | None = None) -> None:
    res = subprocess.run([sys.executable, str(HERE / script), str(path)],
                         capture_output=True, text=True, cwd=ROOT)
    for line in (res.stdout + res.stderr).splitlines():
        if not line.strip() or (drop and line.lstrip().startswith(drop)):
            continue
        print(line)


def show(path: Path, target: Path | None = None) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "}}"), -1) + 1
    print(f"##### {path.relative_to(ROOT) if path.is_absolute() else path}")
    # blank lines are printed too (as a bare number): edit `old` blocks copied
    # from here must reproduce them exactly
    for i, line in enumerate(lines[start:], start + 1):
        print(f"{i:4d}  {line}".rstrip())
    print("##### headings");  run("check_headings.py", path)
    print("##### ocr_diff");  run("ocr_diff.py", path, drop="ORDER")
    print("##### support (article text in neither OCR)"); run("check_support.py", path)
    print("##### lint"); lint(path, text)
    if target:
        from move import pending_for
        moves = pending_for(target, f"{path.parent.name}/{path.stem}")
        if moves:
            print("##### moves (FOREIGN text/images to remove or insert, §3.8)")
            print("\n".join(moves))
    if "[[File:" in text:
        print("##### page_images"); run("page_images.py", path)


_SECTION_WORDS = ("Beschreibung", "Ikonographie", "Befund", "Literatur",
                  "Quellen und Literatur", "Beschreibung und Ikonographie",
                  "Ergänzungen zur Ikonographie", "Bildabfolge")
_FILE_RE = re.compile(r"(?:\[\[|^)(?:File|Datei):([^|\]\n]+)", re.M)


def lint(path: Path, text: str) -> None:
    """Structural problems the other checks miss."""
    _tpl, fields, body = parse_article_file(text)
    found = False
    for i, line in enumerate(body.splitlines(), 1):
        s = line.strip()
        # an unclosed link swallows the rest of the article into its caption
        if s.startswith("[[") and s.count("[[") > s.count("]]"):
            print(f"  UNCLOSED  body line {i}: {s[:90]}")
            found = True
        # body text that ended up in a caption (Hurlach p005 img002, Arnried)
        m = re.match(r"\[\[(?:File|Datei):[^|\]]*\|thumb\|(.*?)\]*$", s)
        if m and (len(m.group(1)) > 90 or re.search(r"[a-zäöüß]{3}\. [A-ZÄÖÜ]", m.group(1))):
            print(f"  CAPTION-TEXT  body line {i}: caption looks like body text: {m.group(1)[:70]}…")
            found = True
        # a section title that lost its == ==
        if s.rstrip(":") in _SECTION_WORDS:
            print(f"  BARE-HEADING  body line {i}: »{s}« — make it `== {s.rstrip(':')} ==`")
            found = True
    # crops Surya made on the article's pages that no article embeds
    try:
        from find_sources import find_pages
        band, chunk = path.parent.name, int(fields["Chunk"])
        von = int(fields["Originalseitenvon"])
        bis = int(fields.get("Originalseitenbis") or von)
        used = set()
        for p in path.parent.glob("*.wiki"):
            used |= {f.strip() for f in _FILE_RE.findall(p.read_text(encoding="utf-8"))}
        pages = find_pages(band, chunk, von, bis)
        mine = {(cdir.name, stem) for cdir, stem, _p in pages}
        # crops this article embeds from pages outside its printed range
        for f in sorted({f.strip() for f in _FILE_RE.findall(body)}):
            m = re.match(r"(.+_chunk\d+)_(p\d+)_img\d+", f)
            if m and (m[1], m[2]) not in mine:
                print(f"  FOREIGN-CROP  {f} is printed outside this article's pages "
                      f"(S. {von}–{bis}) — does it belong to the neighbour?")
                found = True
        for cdir, stem, _printed in pages:
            page = (cdir / "wiki" / f"{stem}.wiki").read_text(encoding="utf-8")
            for f in sorted({f.strip() for f in _FILE_RE.findall(page)} - used):
                print(f"  UNUSED-CROP  {f} is on {cdir.name}/{stem} but in no article "
                      "of the band — probably dropped by pass 1 (§3.11)")
                found = True
    except (KeyError, ValueError, OSError) as exc:
        print(f"  (crop check skipped: {exc})")
    if not found:
        print("  [OK]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("article", nargs="?", type=Path)
    ap.add_argument("--target", type=Path, help="cleaned tree, to find the next article")
    ap.add_argument("--band")
    ap.add_argument("--list", type=int, metavar="N", help="only list the next N articles")
    args = ap.parse_args()

    if args.article:
        show(args.article, args.target)
        return
    if not args.target:
        ap.error("give an article or --target")
    todo = pending(args.target, args.band)
    if args.list:
        for _, p in zip(range(args.list), todo):
            print(p.relative_to(ROOT))
        return
    nxt = next(todo, None)
    if nxt is None:
        print("nothing left to clean")
        return
    show(nxt, args.target)


if __name__ == "__main__":
    main()
