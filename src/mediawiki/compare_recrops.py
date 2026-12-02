#!/usr/bin/env python3
"""Compare the skill's re-crops with the images currently on the wiki.

For every entry of ``data/recrops/recrops.jsonl`` not yet uploaded, the live
file is downloaded to ``data/cache/recrop-compare/live/`` and the pair is
opened in VS Code's side-by-side image diff (``code --diff live new``).
Entries with mode ``new`` have no live version; they are opened on their own.

Read-only: nothing is uploaded and the ledger is not changed. Upload the
re-crops afterwards with ``python -m src.mediawiki.upload_images --recrops``.

Usage
-----
    uv run python -m src.mediawiki.compare_recrops                 # all pending
    uv run python -m src.mediawiki.compare_recrops --band Band01
    uv run python -m src.mediawiki.compare_recrops --file Band01_chunk005_p020_img001.jpg
    uv run python -m src.mediawiki.compare_recrops --no-open       # download + list only
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RECROP_DIR = REPO_ROOT / "data" / "recrops"
RECROP_LEDGER = RECROP_DIR / "recrops.jsonl"
LIVE_DIR = REPO_ROOT / "data" / "cache" / "recrop-compare" / "live"
DEFAULT_API = "https://deckenmalerei-lab.badw.de/api.php"


def pending(band: str | None, only: str | None, include_uploaded: bool) -> list[dict]:
    entries = [json.loads(l) for l in RECROP_LEDGER.read_text(encoding="utf-8").splitlines()
               if l.strip()]
    out = []
    for e in entries:
        if e.get("uploaded") and not include_uploaded:
            continue
        if band and not e["file"].startswith(band):
            continue
        if only and e["file"] != only:
            continue
        out.append(e)
    return out


def live_urls(api: str, names: list[str]) -> dict[str, str | None]:
    s = requests.Session()
    s.headers["User-Agent"] = "cbdd-compare-recrops/1.0"
    urls: dict[str, str | None] = {}
    for i in range(0, len(names), 50):
        batch = names[i:i + 50]
        r = s.get(api, params={
            "action": "query", "prop": "imageinfo", "iiprop": "url",
            "titles": "|".join(f"File:{n}" for n in batch),
            "format": "json", "formatversion": "2"}, timeout=60)
        r.raise_for_status()
        for pg in r.json()["query"]["pages"]:
            # "Datei:Band01 chunk005 p020 img001.jpg" -> underscore file name
            name = pg["title"].split(":", 1)[1].replace(" ", "_")
            info = pg.get("imageinfo")
            urls[name] = info[0]["url"] if info else None
    return {n: urls.get(n) for n in names}


def download(url: str, dest: Path) -> None:
    r = requests.get(url, headers={"User-Agent": "cbdd-compare-recrops/1.0"}, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--band", help="Only re-crops of this band, e.g. Band01.")
    ap.add_argument("--file", help="Only this image file name.")
    ap.add_argument("--all", action="store_true",
                    help="Include entries already marked uploaded.")
    ap.add_argument("--no-open", dest="open", action="store_false",
                    help="Download and list only, do not open VS Code.")
    args = ap.parse_args(argv)

    entries = pending(args.band, args.file, args.all)
    if not entries:
        raise SystemExit("No pending re-crops.")

    code = shutil.which("code")
    if args.open and not code:
        print("! 'code' not on PATH; listing only.", file=sys.stderr)
        args.open = False

    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    urls = live_urls(args.api, [e["file"] for e in entries])

    for e in entries:
        new = RECROP_DIR / e["file"]
        if not new.exists():
            print(f"  MISSING  {e['file']} (no local re-crop)")
            continue
        url = urls[e["file"]]
        label = f"{e['mode']:7} {e['file']}   ({e.get('article', '')})"
        if url is None:
            note = "" if e["mode"] == "new" else "  ! mode replace, but not on wiki"
            print(f"  {label}{note}")
            if args.open:
                subprocess.run([code, str(new)])
            continue
        live = LIVE_DIR / e["file"]
        if not live.exists():
            download(url, live)
        note = "  ! mode new, but already on wiki" if e["mode"] == "new" else ""
        print(f"  {label}{note}")
        if args.open:
            subprocess.run([code, "--diff", str(live), str(new)])

    print(f"\n{len(entries)} re-crop(s). Upload with: "
          "uv run python -m src.mediawiki.upload_images --recrops")


if __name__ == "__main__":
    main()
