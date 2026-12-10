#!/usr/bin/env python3
"""Interactively upload Lua modules, templates and articles to the Deckenmalerei-Lab.

Uses pywikibot: the account comes from ``user-config.py`` and the bot
password from ``user-password.cfg`` (see ``user-password.cfg.example``).

What gets uploaded (in this order, so dependencies exist first):

  templates/Modul-Abk-Daten.lua   -> Modul:Abk/Daten
  templates/Modul-Abk.lua         -> Modul:Abk
  templates/<Name>-styles.css     -> Vorlage:<Name>/styles.css  (TemplateStyles)
  templates/<Name>.template       -> Vorlage:<Name>
  <articles-dir>/*.wiki           -> page title from |Lemma=

Module filenames map ``Modul-A-B.lua`` -> ``Modul:A/B``. Modules live in the
Module namespace (``Modul:``, ns 828), templates in the Template namespace
(``Vorlage:``, ns 10).

Every page is compared with the live version first; unchanged pages are
skipped. The plan is shown and must be confirmed before anything is written.

Usage
-----
    uv run python -m src.mediawiki.upload_pages
    uv run python -m src.mediawiki.upload_pages --articles data/cleaned-with-skill-v2/Band01
    uv run python -m src.mediawiki.upload_pages --no-templates --no-modules
"""

import argparse
import difflib
import re
import sys
from pathlib import Path

import pywikibot

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_ARTICLES = REPO_ROOT / "data" / "cleaned-with-skill-v2" / "Band01"
DEFAULT_API = "https://deckenmalerei-lab.badw.de/api.php"

_LEMMA_RE = re.compile(r"^\s*\|Lemma=(.*)$", re.MULTILINE)


# ---------------------------------------------------------------------------
# Collect local pages
# ---------------------------------------------------------------------------


def module_title(path: Path) -> str:
    # Modul-Abk-Daten.lua -> Modul:Abk/Daten
    parts = path.stem.split("-")
    assert parts[0] == "Modul", path
    return "Modul:" + "/".join(parts[1:])


def collect(args) -> list[tuple[str, str, Path]]:
    pages: list[tuple[str, str, Path]] = []
    if args.modules:
        mods = sorted(TEMPLATES_DIR.glob("Modul-*.lua"))
        # data modules (deeper subpages) first, so the main module can load them
        mods.sort(key=lambda p: -p.stem.count("-"))
        for p in mods:
            pages.append((module_title(p), p.read_text(encoding="utf-8"), p))
    if args.templates:
        for p in sorted(TEMPLATES_DIR.glob("*.css")):
            # Entität-styles.css -> Vorlage:Entität/styles.css
            title = "Vorlage:" + p.stem.replace("-", "/", 1) + ".css"
            pages.append((title, p.read_text(encoding="utf-8"), p))
        for p in sorted(TEMPLATES_DIR.glob("*.template")):
            pages.append((f"Vorlage:{p.stem}", p.read_text(encoding="utf-8"), p))
    if args.articles:
        for p in sorted(Path(args.articles).resolve().glob("*.wiki")):
            text = p.read_text(encoding="utf-8")
            m = _LEMMA_RE.search(text)
            if not m or not m.group(1).strip():
                print(f"  ! no |Lemma= in {p.name}, skipped", file=sys.stderr)
                continue
            pages.append((m.group(1).strip(), text, p))
    return pages


# ---------------------------------------------------------------------------
# Wiki access (pywikibot)
# ---------------------------------------------------------------------------


def fetch_live(site, titles: list[str]) -> dict[str, pywikibot.Page]:
    """Load the live pages in batches; missing pages have ``exists() == False``."""
    pages = [pywikibot.Page(site, t) for t in titles]
    loaded = {p.title(): p for p in site.preloadpages(pages, groupsize=50)}
    # preloadpages yields normalised titles; map them back to ours
    return {t: loaded.get(p.title(), p) for t, p in zip(titles, pages)}


def write_page(page, text: str, summary: str) -> None:
    extra = {"contentmodel": "sanitized-css"} if page.title().endswith(".css") else {}
    page.text = text
    page.save(summary=summary, minor=False, bot=False, **extra)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "q"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--articles", default=str(DEFAULT_ARTICLES),
                    help="Folder with article .wiki files ('' to skip).")
    ap.add_argument("--no-modules", dest="modules", action="store_false")
    ap.add_argument("--no-templates", dest="templates", action="store_false")
    ap.add_argument("--summary", default="Upload from arthistorical-semantic-data-extraction")
    args = ap.parse_args(argv)

    pages = collect(args)
    if not pages:
        raise SystemExit("Nothing to upload.")

    site = pywikibot.Site(url=args.api)
    site.login()
    print(f"Wiki: {args.api}\nLogged in as {site.username()}.\n")

    live = fetch_live(site, [t for t, _, _ in pages])
    todo = []
    for title, text, path in pages:
        page = live[title]
        old = page.text if page.exists() else None
        if old is None:
            state = "NEW"
        elif old.rstrip() == text.rstrip():
            state = "same"
        else:
            state = "CHANGED"
        shown = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
        print(f"  [{state:7}] {title}   <- {shown}")
        if state != "same":
            todo.append((page, text, old))

    if not todo:
        print("\nEverything is up to date.")
        return

    print(f"\n{len(todo)} page(s) to write.")
    mode = ask("Write all [a], confirm each page [e], or quit [q]? ")
    if mode not in ("a", "e"):
        print("Aborted, nothing written.")
        return

    done = failed = 0
    for page, text, old in todo:
        title = page.title()
        if mode == "e":
            while True:
                c = ask(f"\n{title}: write [y], skip [n], show diff [d], quit [q]? ")
                if c == "d":
                    diff = difflib.unified_diff(
                        (old or "").splitlines(), text.splitlines(),
                        "live", "local", lineterm="", n=1)
                    print("\n".join(diff) or "(new page)")
                    continue
                break
            if c == "q":
                break
            if c != "y":
                continue
        verb = "Create" if old is None else "Update"
        try:
            write_page(page, text, f"{verb}: {args.summary}")
            print(f"  {verb}d: {title} (rev {page.latest_revision_id})")
            done += 1
        except Exception as exc:
            print(f"  ERROR: {title} — {exc}", file=sys.stderr)
            failed += 1

    print(f"\nWritten: {done}, errors: {failed}.")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
