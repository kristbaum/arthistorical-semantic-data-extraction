#!/usr/bin/env python3
"""Step 1 of the per-article procedure in one call.

Picks the article(s) and prints, per article: the body with line numbers,
`check_headings.py`, `ocr_diff.py` without the ORDER lines, `check_support.py`
(text in neither OCR: invented or misplaced) and
`page_images.py` (which also writes the captions sheets to read next).

    S=.claude/skills/clean-cbd-skill/scripts
    # next article not yet in the target (skips |Meta= articles):
    uv run python $S/prepare.py --target data/cleaned --band Band01
    # just list the next five:
    uv run python $S/prepare.py --target data/cleaned --band Band01 --list 5
    # a given article:
    uv run python $S/prepare.py "data/formatted/Band01/Aich, Wallfahrtskirche Maria Aich.wiki"
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))

from articles.helpers import iter_formatted_articles, parse_article_file  # noqa: E402


def pending(target: Path, band: str | None):
    for path in iter_formatted_articles(band):
        _, fields, _ = parse_article_file(path.read_text(encoding="utf-8"))
        if fields.get("Meta", "").strip():
            continue
        if (target / path.parent.name / path.name).exists():
            continue
        yield path


def run(script: str, path: Path, drop: str | None = None) -> None:
    res = subprocess.run([sys.executable, str(HERE / script), str(path)],
                         capture_output=True, text=True, cwd=ROOT)
    for line in (res.stdout + res.stderr).splitlines():
        if not line.strip() or (drop and line.lstrip().startswith(drop)):
            continue
        print(line)


def show(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "}}"), -1) + 1
    print(f"##### {path.relative_to(ROOT) if path.is_absolute() else path}")
    for i, line in enumerate(lines[start:], start + 1):
        if line.strip():
            print(f"{i:4d}  {line}")
    print("##### headings");  run("check_headings.py", path)
    print("##### ocr_diff");  run("ocr_diff.py", path, drop="ORDER")
    print("##### support (article text in neither OCR)"); run("check_support.py", path)
    if "[[File:" in text:
        print("##### page_images"); run("page_images.py", path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("article", nargs="?", type=Path)
    ap.add_argument("--target", type=Path, help="cleaned tree, to find the next article")
    ap.add_argument("--band")
    ap.add_argument("--list", type=int, metavar="N", help="only list the next N articles")
    args = ap.parse_args()

    if args.article:
        show(args.article)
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
    show(nxt)


if __name__ == "__main__":
    main()
