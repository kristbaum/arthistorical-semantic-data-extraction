#!/usr/bin/env python3
"""Cut a better image crop from the page scan (BADCROP) or a missing one (MISSING).

Crops land in data/recrops/ and are recorded in data/recrops/recrops.jsonl;
`python -m src.mediawiki.upload_images --recrops` uploads them (a new version
of the same wiki file for --replace, a new file for --new) and marks them
uploaded. page_images.py and check_preservation.py read the ledger, so a
replaced crop is located from the local file and a new one is not reported
as an invented image.

The box comes from a region page_images.py found (green »R3« on the
overview, `--region R3`) or is given by eye in fractions of the spread
(`--frac 0.05,0.15,0.26,0.37`) or pixels (`--box`). It is snapped to the
picture's edge (paper margins trimmed) unless --no-snap.

    S=.claude/skills/clean-cbd-skill/scripts
    # BADCROP img004 -> new version of the same file (article unchanged)
    uv run python $S/recrop.py cut "$TARGET" p008 --region R2 --replace img004
    # MISSING photo -> a new file Band01_chunk009_p008_img101.jpg
    uv run python $S/recrop.py cut "$TARGET" p008 --region R0 --new
    # look at the printed preview path (Read it); not right -> try once more or
    uv run python $S/recrop.py undo Band01_chunk009_p008_img101.jpg
    uv run python $S/recrop.py list [--pending]
"""

from __future__ import annotations

import argparse
import fcntl
import json
from contextlib import contextmanager
import re
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
RECROP_DIR = REPO_ROOT / "data" / "recrops"
LEDGER = RECROP_DIR / "recrops.jsonl"
PREVIEW_EDGE = 900  # px, long edge of the preview the agent reads


@contextmanager
def locked(path: Path):
    """Exclusive lock for a read-modify-write of a ledger (parallel agents)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def load() -> list[dict]:
    if not LEDGER.exists():
        return []
    return [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]


def save(entries: list[dict]) -> None:
    RECROP_DIR.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries),
                      encoding="utf-8")


def local_file(name: str) -> Path | None:
    """The re-cropped file for a wiki file name, if there is one."""
    p = RECROP_DIR / name
    return p if p.exists() else None


def new_files() -> set[str]:
    """Files created by --new (not from Surya)."""
    return {e["file"] for e in load() if e["mode"] == "new"}


def _scan_for(article: Path, page: str):
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from articles.helpers import parse_article_file
    from find_sources import find_pages, source_paths
    _t, f, _b = parse_article_file(article.read_text(encoding="utf-8"))
    for cdir, stem, _p in find_pages(article.parent.name, int(f["Chunk"]),
                                     int(f["Originalseitenvon"]),
                                     int(f.get("Originalseitenbis") or f["Originalseitenvon"])):
        # »p001«, or with its chunk when the article spans two:
        # »Band07_chunk002/p001«, »chunk002_p001«, »Band07_chunk002_p001«
        if page in (stem, f"{cdir.name}/{stem}", f"{cdir.name}_{stem}",
                    f"{cdir.name.split('_', 1)[-1]}_{stem}", f"{cdir.name.split('_', 1)[-1]}/{stem}"):
            return cdir.name, source_paths(cdir, stem)["scan"]
    sys.exit(f"[ERROR] {page} is not one of the article's pages")


def _next_new_name(chunk: str, page: str) -> str:
    """First free img number from 101 up (Surya numbers stay below 100)."""
    taken = {e["file"] for e in load()}
    wiki = REPO_ROOT / "data" / "extracted" / chunk / "wiki" / f"{page}.wiki"
    text = wiki.read_text(encoding="utf-8") if wiki.exists() else ""
    n = 101
    while f"{chunk}_{page}_img{n:03d}.jpg" in taken or f"{chunk}_{page}_img{n:03d}.jpg" in text:
        n += 1
    return f"{chunk}_{page}_img{n:03d}.jpg"


def cmd_cut(a) -> int:
    from pictures import find_regions, gray_of, snap
    chunk, scan_path = _scan_for(a.article, a.page)
    a.page = a.page.rsplit("/", 1)[-1].rsplit("_", 1)[-1]  # the bare »p001« from here on
    scan = Image.open(scan_path)
    W, H = scan.size
    if a.region:
        regions = find_regions(scan)
        i = int(a.region.lstrip("Rr"))
        if i >= len(regions):
            print(f"[ERROR] only R0–R{len(regions) - 1} on {a.page}")
            return 1
        box = regions[i]
    elif a.frac:
        f = [float(v) for v in a.frac.split(",")]
        box = (int(f[0] * W), int(f[1] * H), int(f[2] * W), int(f[3] * H))
    elif a.box:
        box = tuple(int(v) for v in a.box.split(","))
    else:
        print("[ERROR] give --region, --frac or --box")
        return 1
    if not a.no_snap and not a.region:
        snapped = snap(gray_of(scan), box)
        box = snapped or box
    x1, y1, x2, y2 = box
    if x2 - x1 < 100 or y2 - y1 < 100:
        print(f"[ERROR] box {box} is too small for a picture")
        return 1
    with locked(LEDGER):
        return _cut_locked(a, scan, chunk, box)


def _cut_locked(a, scan, chunk: str, box) -> int:
    if a.replace:
        name = f"{chunk}_{a.page}_{a.replace}.jpg"
        mode = "replace"
    else:
        name = _next_new_name(chunk, a.page)
        mode = "new"
    crop = scan.crop(box).convert("RGB")
    RECROP_DIR.mkdir(parents=True, exist_ok=True)
    out = RECROP_DIR / name
    crop.save(out, quality=92)
    prev = crop.copy()
    prev.thumbnail((PREVIEW_EDGE, PREVIEW_EDGE))
    pdir = a.out or (REPO_ROOT / "data" / "cache" / "page_images")
    pdir.mkdir(parents=True, exist_ok=True)
    ppath = pdir / f"{Path(name).stem}_preview.jpg"
    prev.save(ppath, quality=80)
    old = load()
    # re-cutting a crop made with --new keeps it recorded as new (it still
    # has to be inserted/uploaded as an additional file, not as a replacement)
    if any(e["file"] == name and e["mode"] == "new" for e in old):
        mode = "new"
    entries = [e for e in old if e["file"] != name]
    entries.append({"file": name, "mode": mode, "chunk": chunk, "page": a.page,
                    "box": list(box), "article": f"{a.article.parent.name}/{a.article.stem}",
                    "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "uploaded": False})
    save(entries)
    print(f"[{mode.upper()}] {name}  box {box}  {crop.size[0]}×{crop.size[1]} px")
    # an earlier (interrupted) run may already have cut this picture
    for e in old:
        if e["file"] != name and e["chunk"] == chunk and e["page"] == a.page:
            ov = _overlap(box, tuple(e["box"]))
            if ov > 0.8:
                print(f"  [WARN] overlaps {e['file']} ({ov:.0%}, {e['article']}) — "
                      f"reuse it and `recrop.py undo {name}`?")
    print(f"  preview: {ppath}")
    if mode == "new":
        print(f"  insert into the article: [[File:{name}|thumb|<caption from the sheet>]]")
    return 0


def _overlap(a, b) -> float:
    """Intersection over the smaller box."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / small


def cmd_undo(name: str) -> int:
    with locked(LEDGER):
        return _undo_locked(name)


def _undo_locked(name: str) -> int:
    entries = load()
    keep = [e for e in entries if e["file"] != name]
    if len(keep) == len(entries):
        print(f"[ERROR] {name} is not in the ledger")
        return 1
    if any(e["file"] == name and e.get("uploaded") for e in entries):
        print(f"[ERROR] {name} is already uploaded — fix it with a new cut instead")
        return 1
    (RECROP_DIR / name).unlink(missing_ok=True)
    save(keep)
    print(f"[UNDONE] {name}")
    return 0


def cmd_list(pending: bool) -> int:
    entries = [e for e in load() if not pending or not e.get("uploaded")]
    for e in entries:
        print(f"{'up' if e.get('uploaded') else '--'}  {e['mode']:7s} {e['file']}  "
              f"box {tuple(e['box'])}  ({e['article']})")
    print(f"{len(entries)} {'not uploaded' if pending else 'recrops'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("cut")
    p.add_argument("article", type=Path, help="the article (cleaned or formatted)")
    p.add_argument("page", help="PDF page, e.g. p008")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--replace", metavar="imgNNN", help="new version of this crop (BADCROP)")
    g.add_argument("--new", action="store_true", help="a new crop (MISSING)")
    p.add_argument("--region", help="R-number from page_images.py")
    p.add_argument("--frac", help="x1,y1,x2,y2 as fractions of the spread")
    p.add_argument("--box", help="x1,y1,x2,y2 in scan pixels")
    p.add_argument("--no-snap", action="store_true")
    p.add_argument("--out", type=Path, help="directory for the preview (own scratch dir)")
    p = sub.add_parser("undo")
    p.add_argument("file")
    p = sub.add_parser("list")
    p.add_argument("--pending", action="store_true", help="only those not uploaded")
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    if a.cmd == "cut":
        return cmd_cut(a)
    if a.cmd == "undo":
        return cmd_undo(a.file)
    return cmd_list(a.pending)


if __name__ == "__main__":
    sys.exit(main())
