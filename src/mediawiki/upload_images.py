#!/usr/bin/env python3
"""Upload processed images from every chunk to a MediaWiki instance.

Each image is uploaded with a description containing the {{BildQuelle}} template,
whose parameters are extracted from the filename and the corresponding wiki page:

  {{BildQuelle|Band=Band12-2|Chunk=chunk002|Chunkseite=p018|Originalseiten=384-385}}

Image filenames follow the pattern:
  {Band}_{Chunk}_{Page}_{Img}_p.jpg   →   uploaded as {Band}_{Chunk}_{Page}_{Img}.jpg

The Originalseiten are read from citation-page-top / citation-page-bottom comments
in the corresponding wiki/p*.wiki file.

Setup
-----
Before running, configure pywikibot credentials. Create ``user-config.py`` in the
working directory (or in ~/.pywikibot/) with at least:

    family = 'deckenmalerei'         # or your custom family name
    mylang = 'de'
    usernames['deckenmalerei']['de'] = 'YourBotUser'

And a ``user-password.py`` (kept out of version control):

    ('YourBotUser', BotPassword('YourBotUser', 'your-bot-password'))

Or set the PYWIKIBOT_USERNAME / PYWIKIBOT_PASSWORD environment variables.

Updating
--------
``--update`` uploads a new version of a file that already exists on the wiki
(default: skip existing files). ``--recrops`` takes its images not from the
``processed_images`` folders but from ``data/recrops/recrops.jsonl``, the
ledger of crops the clean-cbd-skill cut from the page scans (recrop.py):
entries with mode ``replace`` become a new version of the existing file,
mode ``new`` a new file; uploaded entries are marked ``"uploaded": true``.

Usage
-----
    python -m src.mediawiki.upload_images [--dry-run] [--band BAND] [--verbose]
    python -m src.mediawiki.upload_images --update [--band BAND]     # re-upload existing
    python -m src.mediawiki.upload_images --recrops [--dry-run]      # skill re-crops
    python -m src.mediawiki.upload_images --wiki-url https://badwcbd-lab.srv.mwn.de/api.php

Configuration
-------------
Change WIKI_URL below to point at your MediaWiki API endpoint.
"""

import argparse
import json
import re
import sys
from pathlib import Path
import pywikibot


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXTRACTED_DIR = REPO_ROOT / "data" / "extracted"
RECROP_DIR = REPO_ROOT / "data" / "recrops"
RECROP_LEDGER = RECROP_DIR / "recrops.jsonl"

# ── Default wiki URL — override with --wiki-url ──────────────────────────────
DEFAULT_WIKI_URL = "https://badwcbd-lab.srv.mwn.de/api.php"

# Allowed upload extensions (MediaWiki default whitelist)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "svg", "pdf"}


# ── Metadata extraction ───────────────────────────────────────────────────────


def parse_image_filename(filename: str) -> dict | None:
    """Parse a processed-image filename into its components.

    Accepts:  Band12-2_chunk002_p018_img001_p.jpg
    Returns:  {band, chunk, page, img, wiki_name}
              wiki_name = filename without the '_p' suffix.
    Returns None if the filename does not match the expected pattern.
    """
    stem = Path(filename).stem  # e.g. Band12-2_chunk002_p018_img001_p
    m = re.match(
        r"(Band\d+(?:-\d+)?)_(chunk\d+)_(p\d+)_(img\d+)(?:_p)?$",
        stem,
    )
    if not m:
        return None
    band, chunk, page, img = m.groups()
    ext = Path(filename).suffix.lstrip(".")
    return {
        "band": band,
        "chunk": chunk,
        "page": page,
        "img": img,
        "wiki_name": f"{band}_{chunk}_{page}_{img}.{ext}",
        "chunk_dir_name": f"{band}_{chunk}",
    }


def get_original_pages(chunk_dir_name: str, page: str) -> tuple[int | None, int | None]:
    """Read citation-page-top and -bottom from the wiki/ sibling.

    Returns (von, bis) as integers, e.g. (384, 385), (266, 266), or (None, None).
    """
    wiki_file = EXTRACTED_DIR / chunk_dir_name / "wiki" / f"{page}.wiki"
    if not wiki_file.is_file():
        return None, None

    text = wiki_file.read_text(encoding="utf-8")

    top_m = re.search(r"<!--\s*citation-page-top:\s*\S+\s+p(\d+)\s*-->", text)
    bot_m = re.search(r"<!--\s*citation-page-bottom:\s*\S+\s+p(\d+)\s*-->", text)

    top = int(top_m.group(1)) if top_m else None
    bot = int(bot_m.group(1)) if bot_m else None

    if top is not None and bot is not None:
        return top, bot
    val = top if top is not None else bot
    return val, val


def build_description(
    band: str, chunk: str, page: str, orig_von: int | None, orig_bis: int | None
) -> str:
    """Return the MediaWiki wikitext description for the image."""
    # "Band12-2" → strip prefix → "12-2" → remove "-" → "122"
    # "Band01"   → strip prefix → "01"   → remove "-" → int → 1
    band_raw = band.removeprefix("Band").replace("-", "")
    band_val = int(band_raw) if band_raw.isdigit() else band_raw

    chunk_val = int(chunk.removeprefix("chunk"))
    page_val = int(page.removeprefix("p"))

    lines = [
        "{{BildQuelle",
        f"|Band={band_val}",
        f"|Chunk={chunk_val}",
        f"|Chunkseite={page_val}",
        f"|Originalseitenvon={orig_von}",
        f"|Originalseitenbis={orig_bis}",
        "}}",
    ]
    return "\n".join(lines)


# ── Iterator over all images ──────────────────────────────────────────────────


def iter_images(band_filter: str | None = None):
    """Yield (image_path, meta, description) tuples for every processed image.

    ``band_filter`` limits output to a single band prefix (e.g. 'Band01').
    """
    for chunk_dir in sorted(EXTRACTED_DIR.iterdir()):
        if not chunk_dir.is_dir() or not chunk_dir.name.startswith("Band"):
            continue
        if band_filter and not chunk_dir.name.startswith(band_filter):
            continue

        proc_dir = chunk_dir / "processed_images"
        if not proc_dir.is_dir():
            continue

        for img_path in sorted(proc_dir.glob("*")):
            ext = img_path.suffix.lstrip(".").lower()
            if ext not in ALLOWED_EXTENSIONS:
                continue

            meta = parse_image_filename(img_path.name)
            if meta is None:
                continue

            orig_von, orig_bis = get_original_pages(meta["chunk_dir_name"], meta["page"])
            description = build_description(
                meta["band"], meta["chunk"], meta["page"], orig_von, orig_bis
            )

            yield img_path, meta, description


def _load_recrops() -> list[dict]:
    if not RECROP_LEDGER.exists():
        return []
    return [json.loads(l) for l in RECROP_LEDGER.read_text(encoding="utf-8").splitlines()
            if l.strip()]


def _mark_uploaded(name: str) -> None:
    entries = _load_recrops()
    for e in entries:
        if e["file"] == name:
            e["uploaded"] = True
    RECROP_LEDGER.write_text(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")


def iter_recrops(band_filter: str | None = None):
    """Yield (image_path, meta, description) for re-crops not yet uploaded."""
    for e in _load_recrops():
        if e.get("uploaded"):
            continue
        meta = parse_image_filename(e["file"])
        if meta is None or (band_filter and not meta["band"].startswith(band_filter)):
            continue
        path = RECROP_DIR / e["file"]
        if not path.exists():
            print(f"  MISSING FILE: {path}", file=sys.stderr)
            continue
        meta["recrop_mode"] = e["mode"]
        orig_von, orig_bis = get_original_pages(meta["chunk_dir_name"], meta["page"])
        description = build_description(meta["band"], meta["chunk"], meta["page"],
                                        orig_von, orig_bis)
        yield path, meta, description


# ── Upload ────────────────────────────────────────────────────────────────────


def upload_all(
    *,
    wiki_url: str,
    dry_run: bool,
    band_filter: str | None,
    verbose: bool,
    one: bool = False,
    update: bool = False,
    recrops: bool = False,
) -> None:
    """Upload all images; if dry_run, only print what would be done.

    update: upload a new version of files that exist (else they are skipped).
    recrops: upload the skill's re-crops (data/recrops) instead; a »replace«
    re-crop always becomes a new version, a »new« one a new file."""
    if not dry_run:
        site = pywikibot.Site(url=wiki_url)
        site.login()

    uploaded = 0
    skipped = 0

    source = iter_recrops(band_filter) if recrops else iter_images(band_filter)
    for img_path, meta, description in source:
        wiki_name = meta["wiki_name"]
        replace = update or meta.get("recrop_mode") == "replace"

        if dry_run:
            how = "NEW VERSION OF" if replace else "UPLOAD"
            print(f"  WOULD {how}: {wiki_name}")
            if verbose:
                print(f"    source : {img_path.relative_to(REPO_ROOT)}")
                print(f"    desc   :\n{description}\n")
            uploaded += 1
            if one:
                break
            continue

        filepage = pywikibot.FilePage(site, f"File:{wiki_name}")
        exists = filepage.exists()

        if exists and not replace:
            if verbose:
                print(f"  SKIP (exists): {wiki_name}")
            skipped += 1
            continue
        if recrops and meta.get("recrop_mode") == "new" and exists:
            print(f"  SKIP (a »new« re-crop exists on the wiki — name clash?): {wiki_name}",
                  file=sys.stderr)
            skipped += 1
            continue

        comment = (f"New crop of {wiki_name} from the page scan (clean-cbd-skill)"
                   if exists else f"Upload {wiki_name}")
        try:
            site.upload(
                filepage,
                source_filename=str(img_path),
                comment=comment,
                text=description,
                # a new version of an existing file warns »exists«; the new
                # crop may also resemble the old one (»duplicate«)
                ignore_warnings=exists,
            )
            print(f"  {'UPDATED' if exists else 'UPLOADED'}: {wiki_name}")
            uploaded += 1
            if recrops:
                _mark_uploaded(wiki_name)
        except Exception as exc:
            print(f"  ERROR: {wiki_name} — {exc}", file=sys.stderr)
            skipped += 1

        if one:
            break

    print(
        f"\nDone: {uploaded} {'would upload' if dry_run else 'uploaded'}, {skipped} skipped"
    )


# ── CLI ───────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--wiki-url", default=DEFAULT_WIKI_URL, help="MediaWiki API endpoint URL."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print plan without uploading."
    )
    parser.add_argument(
        "--band", default=None, help="Limit to one band prefix (e.g. 'Band01')."
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Print description for each file."
    )
    parser.add_argument(
        "--one",
        action="store_true",
        help="Upload only the first file in queue (for testing).",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Upload a new version of files that already exist (default: skip them).",
    )
    parser.add_argument(
        "--recrops",
        action="store_true",
        help="Upload the clean-cbd-skill re-crops from data/recrops/recrops.jsonl.",
    )
    args = parser.parse_args(argv)

    print(f"Target wiki: {args.wiki_url}")
    print(f"Mode: {'DRY RUN' if args.dry_run else 'UPLOAD'}"
          f"{' + update existing' if args.update else ''}"
          f"{' (re-crops)' if args.recrops else ''}")
    if args.band:
        print(f"Band filter: {args.band}")
    print()

    upload_all(
        wiki_url=args.wiki_url,
        dry_run=args.dry_run,
        band_filter=args.band,
        verbose=args.verbose,
        one=args.one,
        update=args.update,
        recrops=args.recrops,
    )


if __name__ == "__main__":
    main()
