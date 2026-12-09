#!/usr/bin/env python3
"""Locate an article's images on the page scans and cut out their captions.

Surya cropped every Picture/Figure region out of the rendered page and the
crops were uploaded to the wiki as `Band01_chunk001_p011_img001.jpg`, but the
crop positions were not stored. This script downloads each crop the article
references (cached under data/cache/wiki_images/), finds it on the page scan
by normalised cross-correlation, and writes two small images per page into
data/cache/page_images/:

  {chunk}_{pNNN}_overview.jpg   the spread, downscaled, every image boxed and
                                labelled img001, img002 … — shows where each
                                image sits relative to the text columns; when
                                there are crop hints, the detected photo
                                regions are drawn in green (R0, R1 …) for
                                recrop.py
  {chunk}_{pNNN}_captions.png   one strip per image: the printed line(s)
                                directly below it at full resolution, i.e. the
                                caption as printed (»A1 Himmel«)

and prints, per image: printed page (left/right half), box, match score and
the caption the article currently has. Read the two PNG/JPGs with the Read
tool — together they cost far fewer tokens than the full scan.

Usage:
    uv run python .claude/skills/clean-cbd-skill/scripts/page_images.py \\
        "data/formatted/Band01/Lemma.wiki" [--refresh]
"""

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from find_sources import REPO_ROOT, find_pages, source_paths  # noqa: E402
from pictures import compare, find_regions, gray_of  # noqa: E402

sys.path.insert(0, str(REPO_ROOT / "src"))
from articles.helpers import parse_article_file  # noqa: E402

WIKI_API = "https://badwcbd-lab.srv.mwn.de/api.php"
USER_AGENT = "cbdd-clean-skill/1.0 (CbDD digitisation)"
IMG_CACHE = REPO_ROOT / "data" / "cache" / "wiki_images"
OUT_DIR = REPO_ROOT / "data" / "cache" / "page_images"

_FILE_LINE_RE = re.compile(r"\[\[(?:File|Datei):([^|\]]+)((?:\|[^\]]*)?)\]\]")
_IMG_NAME_RE = re.compile(r"^(?P<chunk>.+_chunk\d+)_(?P<page>p\d+)_img\d+")

COARSE = 8          # downscale factor for the coarse search
SCALES = (1.0, 0.97, 1.03, 0.94, 1.06, 0.9, 1.1, 0.8, 1.25, 0.67, 1.5, 0.5, 2.0)
OVERVIEW_EDGE = 1600
CAPTION_FRAC = 0.045  # caption strip height as fraction of the page height


# ── wiki download ─────────────────────────────────────────────────────────────

def fetch_images(names: list[str], refresh: bool = False) -> dict[str, Path | None]:
    IMG_CACHE.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path | None] = {}
    todo = []
    from recrop import local_file
    for n in names:
        p = IMG_CACHE / n
        if local_file(n):  # re-cropped by recrop.py: the new version counts
            result[n] = local_file(n)
        elif p.exists() and not refresh:
            result[n] = p
        else:
            todo.append(n)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        r = session.get(WIKI_API, timeout=30, params={
            "action": "query", "format": "json", "prop": "imageinfo",
            "iiprop": "url", "titles": "|".join(f"File:{n}" for n in batch),
        })
        r.raise_for_status()
        data = r.json()["query"]
        # map normalised titles back to our names
        norm = {d["to"]: d["from"] for d in data.get("normalized", [])}
        for page in data["pages"].values():
            title = norm.get(page["title"], page["title"])
            name = title.split(":", 1)[1].replace(" ", "_")
            info = page.get("imageinfo")
            if not info:
                result[name] = None
                continue
            img = session.get(info[0]["url"], timeout=60)
            img.raise_for_status()
            (IMG_CACHE / name).write_bytes(img.content)
            result[name] = IMG_CACHE / name
    for n in names:
        result.setdefault(n, None)
    return result


# ── template matching (numpy only) ────────────────────────────────────────────

def _gray(img: Image.Image, factor: float) -> np.ndarray:
    w, h = img.size
    small = img.convert("L").resize(
        (max(1, round(w / factor)), max(1, round(h / factor))), Image.BILINEAR)
    return np.asarray(small, dtype=np.float64)


def _ncc(image: np.ndarray, tpl: np.ndarray) -> tuple[float, int, int]:
    """Best normalised cross-correlation of tpl inside image -> (score, y, x)."""
    H, W = image.shape
    h, w = tpl.shape
    if h > H or w > W or h < 4 or w < 4:
        return -1.0, 0, 0
    t = tpl - tpl.mean()
    t_norm = np.sqrt((t ** 2).sum())
    if t_norm == 0:
        return -1.0, 0, 0
    shape = (H + h, W + w)
    corr = np.fft.irfft2(np.fft.rfft2(image, shape) * np.fft.rfft2(t[::-1, ::-1], shape), shape)
    corr = corr[h - 1:H, w - 1:W]
    # local sums via integral images
    ii = np.pad(image, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ii2 = np.pad(image ** 2, ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    def box(a):
        return a[h:, w:] - a[:-h, w:] - a[h:, :-w] + a[:-h, :-w]

    s, s2 = box(ii), box(ii2)
    var = s2 - s ** 2 / (h * w)
    denom = np.sqrt(np.clip(var, 1e-9, None)) * t_norm
    score = corr / denom
    y, x = np.unravel_index(np.argmax(score), score.shape)
    return float(score[y, x]), int(y), int(x)


def locate(scan: Image.Image, crop: Image.Image) -> tuple[float, tuple[int, int, int, int]]:
    """(score, (x1, y1, x2, y2)) of crop on scan, in scan pixels."""
    big = _gray(scan, COARSE)
    best = (-1.0, 1.0, 0, 0)
    for s in SCALES:
        score, y, x = _ncc(big, _gray(crop, COARSE / s))
        if score > best[0]:
            best = (score, s, y, x)
        if score > 0.9:
            break
    score, s, y, x = best
    cw, ch = crop.size
    w, h = round(cw * s), round(ch * s)
    x1, y1 = x * COARSE, y * COARSE
    # refine at full resolution in a small window
    pad = COARSE * 2
    win = scan.crop((max(0, x1 - pad), max(0, y1 - pad),
                     min(scan.width, x1 + w + pad), min(scan.height, y1 + h + pad)))
    fine, fy, fx = _ncc(_gray(win, 2), _gray(crop, 2 / s))
    if fine > 0:
        x1, y1 = max(0, x1 - pad) + fx * 2, max(0, y1 - pad) + fy * 2
        score = max(score, fine)
    return score, (x1, y1, x1 + w, y1 + h)


# ── output images ─────────────────────────────────────────────────────────────

def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def write_overview(scan: Image.Image, boxes: dict[str, tuple], path: Path,
                   regions: list | None = None) -> None:
    f = OVERVIEW_EDGE / max(scan.size)
    ov = scan.convert("RGB").resize((round(scan.width * f), round(scan.height * f)))
    d = ImageDraw.Draw(ov)
    font = _font(28)
    # detected photo regions (pictures.py), green, labelled R0 … at the bottom right
    for i, (x1, y1, x2, y2) in enumerate(regions or []):
        b = [round(v * f) for v in (x1, y1, x2, y2)]
        d.rectangle(b, outline=(0, 150, 0), width=2)
        d.rectangle([b[2] - 52, b[3] - 32, b[2], b[3]], fill=(0, 150, 0))
        d.text((b[2] - 48, b[3] - 30), f"R{i}", fill="white", font=font)
    for label, (x1, y1, x2, y2) in boxes.items():
        b = [round(v * f) for v in (x1, y1, x2, y2)]
        d.rectangle(b, outline=(220, 0, 0), width=4)
        d.rectangle([b[0], b[1], b[0] + 110, b[1] + 34], fill=(220, 0, 0))
        d.text((b[0] + 6, b[1] + 2), label, fill="white", font=font)
    ov.save(path, quality=80)


def write_captions(scan: Image.Image, boxes: dict[str, tuple], path: Path) -> None:
    strip_h = round(scan.height * CAPTION_FRAC)
    strips = []
    for label, (x1, y1, x2, y2) in boxes.items():
        # a little wider than the image: captions may start left of it
        sx1 = max(0, x1 - (x2 - x1) // 10)
        sx2 = min(scan.width, x2 + (x2 - x1) // 10)
        # start a little above the box: some crops reach past the picture
        # and would cut the caption's top off
        top = max(0, y2 - strip_h // 3)
        strip = scan.crop((sx1, top, sx2, min(scan.height, y2 + strip_h))).convert("RGB")
        if strip.width > 1400:
            strip = strip.resize((1400, round(strip.height * 1400 / strip.width)))
        strips.append((label, strip))
    if not strips:
        return
    label_w = 130
    W = label_w + max(s.width for _, s in strips)
    H = sum(s.height + 6 for _, s in strips)
    sheet = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(sheet)
    font = _font(26)
    y = 0
    for label, s in strips:
        d.text((6, y + s.height // 2 - 13), label, fill=(220, 0, 0), font=font)
        sheet.paste(s, (label_w, y))
        y += s.height + 6
        d.line([(0, y - 3), (W, y - 3)], fill=(200, 200, 200), width=1)
    sheet.save(path)


def side_by_side(boxes: dict[str, tuple], mid: float | None) -> list[list[str]]:
    """Groups of images on the same printed page whose vertical extents overlap
    by more than half: the book prints them in a row (series → gallery)."""
    items = sorted(boxes.items(), key=lambda kv: (kv[1][1], kv[1][0]))
    rows: list[list[str]] = []
    used: set[str] = set()
    for i, (a, (ax1, ay1, ax2, ay2)) in enumerate(items):
        if a in used:
            continue
        row = [a]
        for b, (bx1, by1, bx2, by2) in items[i + 1:]:
            if b in used or (mid and ((ax1 + ax2) / 2 < mid) != ((bx1 + bx2) / 2 < mid)):
                continue
            ov = min(ay2, by2) - max(ay1, by1)
            if ov > 0.5 * min(ay2 - ay1, by2 - by1) and (bx1 >= ax2 - 20 or bx2 <= ax1 + 20):
                row.append(b)
        if len(row) > 1:
            used |= set(row)
            rows.append(sorted(row))
    return rows


def overview_reasons(lines: list[str]) -> list[str]:
    """Why the page's overview must be looked at; empty = the text output and
    the captions sheet settle everything (saves ~1.5k tokens per page)."""
    why = []
    text = "\n".join(lines)
    for key, label in (("LOW MATCH", "low match"), ("OVERLAP", "overlapping crops"),
                       ("EMPTY-ZONE", "EMPTY-ZONE"),
                       ("REGION R", "photo region hint"), ("CROP img", "crop hint"),
                       ("UNUSED-CROP", "UNUSED-CROP"), ("not on the wiki", "image not on wiki")):
        if key in text and "not this article's to-do" not in text.split(key, 1)[1].split("\n", 1)[0]:
            why.append(label)
    return why


# ── main ──────────────────────────────────────────────────────────────────────

OVERLAP_MIN = 0.5  # share of the smaller box covered by the other


def overlaps(boxes: dict[str, tuple]) -> list[str]:
    """Pairs of crops that cover the same picture: a near-duplicate (Inning
    p015 img003/004/005) or a sub-crop of a larger crop (SKILL §2.2)."""
    out, labels = [], sorted(boxes)
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            (ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2) = boxes[a], boxes[b]
            w = min(ax2, bx2) - max(ax1, bx1)
            h = min(ay2, by2) - max(ay1, by1)
            if w <= 0 or h <= 0:
                continue
            area_a = (ax2 - ax1) * (ay2 - ay1)
            area_b = (bx2 - bx1) * (by2 - by1)
            share = w * h / max(1, min(area_a, area_b))
            if share >= OVERLAP_MIN:
                small, big = (a, b) if area_a <= area_b else (b, a)
                kind = ("near-duplicate" if min(area_a, area_b) / max(area_a, area_b) > 0.7
                        else f"sub-crop of {big}")
                out.append(f"  OVERLAP  {small} lies {share:.0%} inside {big} — {kind}")
    return out


# ── caption checks (shifted / misplaced captions, SKILL §3.11) ─────────────────

# Transkribus' letters for subscript digits: Ai/Al = A1, Az = A2, As = A3 or A5
_TRKB_DIGIT = {"i": "1", "l": "1", "I": "1", "z": "2", "s": "[35]"}
_TRKB_CAPTION_RE = re.compile(
    r"^(?P<id>[A-Z]{1,2}(?:[0-9ilIzs]{1,2}(?:[-–][0-9]{1,2})?)?|[a-h])\s+"
    r"(?P<text>[A-ZÄÖÜ][^,:;]{1,45})$")


def _ident_key(ident: str) -> str:
    """»A<sub>1–4</sub>« / »A1-4« -> »A1-4« for comparing identifiers."""
    return re.sub(r"</?sub>", "", ident).replace("–", "-")


def printed_captions(trkb: Path | None) -> list[tuple[str, str]]:
    """(identifier pattern, line) for the caption-like lines of a Transkribus page:
    a short line opening with an identifier (»Ai Petrus«, »B3 Markus«)."""
    if not trkb or not trkb.exists():
        return []
    out = []
    for line in trkb.read_text(encoding="utf-8").splitlines()[1:]:
        line = line.strip()
        m = _TRKB_CAPTION_RE.match(line)
        if (not m or len(line.split()) > 7 or line.endswith(("-", "¬"))
                or re.search(r"[A-ZÄÖÜ]{3,}\.?\s+[A-ZÄÖÜ]{2,}", m["text"])  # caps entry title
                or re.search(r"\w{3}\.\s", m["text"])):  # a sentence: body text
            continue
        ident = m["id"]
        pat = ident[:2] if ident[:2].isupper() and len(ident) > 1 and ident[1].isupper() else ident[:1]
        pat = re.escape(pat) + "".join(_TRKB_DIGIT.get(c, re.escape(c)) for c in ident[len(pat):])
        out.append((pat.replace("–", "-"), line))
    return out


def caption_hints(scan: Image.Image, boxes: dict[str, tuple], caps: dict[str, str],
                  printed: list[tuple[str, str]], body: str, all_caps: list[str],
                  recut: frozenset = frozenset()) -> list[str]:
    """Hints for captions on the wrong image:
    - a caption line the page prints (Transkribus) whose identifier no image of
      the article carries, though the article talks about it — the article's
      captions are probably shifted by one, or the caption is missing;
    - an image with a caption although nothing is printed under it (a floor
      plan or a neighbour's caption)."""
    out = []
    # every identifier a caption of the article names (»B …; B<sub>1–2</sub> …« too)
    # (a list caption »D<sub>1</sub>; D<sub>2</sub>« names both)
    have = [_ident_key(i) for c in all_caps for i in re.findall(
        r"(?:^|;\s*|\s(?:und|mit)\s+)([A-Z]{1,2}(?:<sub>[^<]*</sub>)?|[a-m])(?=[\s;,]|$)", c)]
    text = re.sub(r"\[\[[^\]]*\]\]", " ", body)
    words = {w.casefold() for w in re.findall(r"\w{4,}", text)}
    # the body as plain words, to drop Transkribus lines that are body text
    # (an entry's first line »A DREIFALTIGKEITSGLORIE In der Mitte tragen«,
    # a Befund line »AR Flachtonne«) rather than a printed caption
    plain = re.sub(r"\{\{[^{}|]*\|(?:1=)?([^{}|]*)[^{}]*\}\}", r"\1", text)
    plain = re.sub(r"\{\{[^{}|]*\|(?:1=)?([^{}|]*)[^{}]*\}\}", r"\1", plain)
    norm = lambda s: " ".join(re.findall(r"\w+", re.sub(r"</?sub>|'''", "", s))).casefold()  # noqa: E731
    plain_norm = norm(plain)
    fields = {f for f in re.findall(r"(?<![\w'])([A-Z]{1,2})<sub>", body)} | set(
        re.findall(r"(?m)^(?:\{\{Entität\|)?([A-Z]{1,2})(?:\||\s+''')", body))
    for pat, line in printed:
        if any(re.fullmatch(pat, h) for h in have):
            continue
        ident = line.split(None, 1)[0]
        # exactly two capitals (»AR«, »KL«, »ET«) — not »AI-4« (A1–4) or »BBI«
        letters = re.fullmatch(r"([A-Z]{2})\.?", ident)
        # body text: a line that stops mid-sentence (last word lower case,
        # »… in kleinen seitlichen«, »… befinden sich«) or names »(keine
        # Abbildung)«; or a two-letter head that is no field of the article
        # (»AR Flachtonne«, Latin »ET MEMOR«). A real caption ends in a noun
        # (»B<sub>4</sub> Der hl. Leonhard befreit einen Gefangenen«) and stays.
        last = re.sub(r"\W+$", "", line.split()[-1])
        if ((norm(line) in plain_norm and (last[:1].islower() or "keine Abbildung" in line))
                or (letters and letters.group(1) not in fields)):
            continue
        r = re.fullmatch(r"(.+?)(\d+)-(\d+)", pat.replace("\\", ""))
        if r and all(any(re.fullmatch(re.escape(r[1]) + str(i), h) for h in have)
                     for i in range(int(r[2]), int(r[3]) + 1)):
            continue  # »B1-2 AT-SYMBOLE …«: every member field has its image
        text_words = [w for w in re.findall(r"\w{4,}", line.split(None, 1)[1])]
        if text_words and any(w.casefold() in words for w in text_words):
            out.append(f"  UNPLACED »{line}« (Transkribus) is on no image of the article — "
                       "captions shifted, or caption missing?")
    strip_h = round(scan.height * CAPTION_FRAC)
    gray = np.asarray(scan.convert("L"))
    for label, (x1, y1, x2, y2) in boxes.items():
        if not caps.get(label) or label in recut:
            continue  # a recrop.py crop usually takes its caption line with it
        zone = gray[min(gray.shape[0] - 1, y2 + 4):min(gray.shape[0], y2 + strip_h), x1:x2]
        if zone.size == 0:
            continue
        # a row is inked from a few dark pixels on: a single small printed
        # letter (»b«, »c«) counts as printed text
        inked = int(((zone < 110).sum(axis=1) >= 4).sum())
        if inked < 4:
            out.append(f"  EMPTY-ZONE {label}: carries »{caps[label]}«, nothing printed right "
                       "under it — caption beside it, or a neighbour's? (check the overview)")
    return out


def _recut_labels(chunk: str, stem: str) -> frozenset:
    """img labels of the page that recrop.py cut or replaced."""
    try:
        from recrop import load
        return frozenset(e["file"].rsplit("_", 1)[-1].split(".")[0] for e in load()
                         if e["chunk"] == chunk and e["page"] == stem)
    except Exception:  # noqa: BLE001 - a hint only
        return frozenset()


def _page_crops(chunk: str, stem: str, have: set[str]) -> list[str]:
    """Crops of the page that this article does not list (embedded elsewhere)
    — they count as covering their picture for the MISSING hints."""
    wiki = REPO_ROOT / "data" / "extracted" / chunk / "wiki" / f"{stem}.wiki"
    names = set(re.findall(rf"({re.escape(chunk)}_{stem}_img\d+\.jpg)",
                           wiki.read_text(encoding="utf-8") if wiki.exists() else ""))
    from recrop import load
    names |= {e["file"] for e in load() if e["chunk"] == chunk and e["page"] == stem}
    return sorted(names - have)


def _shown(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("article", type=Path)
    parser.add_argument("--refresh", action="store_true", help="re-download images")
    parser.add_argument("--target", type=Path, help="cleaned tree: crops its articles "
                        "embed (restored by another cleaner) are not UNUSED-CROP")
    parser.add_argument("--out", type=Path, help="write the captions sheets and overviews here "
                        "(parallel runs: the shared cache dir is overwritten by other agents)")
    args = parser.parse_args()
    global OUT_DIR
    if args.out:
        OUT_DIR = args.out.resolve()

    _tpl, fields, body = parse_article_file(args.article.read_text(encoding="utf-8"))
    captions = {m.group(1).strip(): m.group(2).split("|")[-1].strip()
                if m.group(2).count("|") > 1 else ""
                for m in _FILE_LINE_RE.finditer(body)}
    # gallery lines »File:…jpg|caption« inside <gallery> … </gallery>
    for g in re.findall(r"<gallery[^>]*>(.*?)</gallery>", body, flags=re.S):
        for line in g.splitlines():
            m = re.match(r"\s*(?:File|Datei):([^|]+)(?:\|(.*))?$", line)
            if m:
                captions[m.group(1).strip()] = (m.group(2) or "").strip()
    # crops of the article's pages that no article of the band embeds (dropped
    # by pass 1): locate them too, so they can be restored (SKILL §2.2)
    try:
        file_re = re.compile(r"(?:\[\[|^)(?:File|Datei):([^|\]\n]+)", re.M)
        used = set()
        roots = [args.article.parent] + (
            [args.target / args.article.parent.name] if args.target else [])
        for other in (q for r in roots for q in r.glob("*.wiki")):
            used |= {f.strip() for f in file_re.findall(other.read_text(encoding="utf-8"))}
        for cdir, stem, _p in find_pages(args.article.parent.name, int(fields["Chunk"]),
                                         int(fields["Originalseitenvon"]),
                                         int(fields.get("Originalseitenbis")
                                             or fields["Originalseitenvon"])):
            page = (cdir / "wiki" / f"{stem}.wiki").read_text(encoding="utf-8")
            for f in {f.strip() for f in file_re.findall(page)} - used - set(captions):
                captions[f] = "UNUSED-CROP (in no article — dropped by pass 1?)"
    except (KeyError, ValueError, OSError):
        pass
    if not captions:
        print("no [[File:…]] in this article")
        return

    band = args.article.parent.name
    chunk = int(fields["Chunk"])
    von = int(fields["Originalseitenvon"])
    bis = int(fields.get("Originalseitenbis") or von)
    pages_found = find_pages(band, chunk, von, bis)
    scans = {(c.name, stem): source_paths(c, stem)["scan"] for c, stem, _ in pages_found}
    printed_of = {(c.name, stem): pr for c, stem, pr in pages_found}

    # every page of the article, also those without an image in it: a photo
    # with no crop at all (MISSING) can sit on any of them
    by_page: dict[tuple[str, str], list[str]] = {k: [] for k in scans}
    for name in captions:
        m = _IMG_NAME_RE.match(name)
        if m:
            by_page.setdefault((m["chunk"], m["page"]), []).append(name)
        else:
            print(f"?? {name}: name does not tell its page")

    files = fetch_images(list(captions), refresh=args.refresh)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for (chunk_name, stem), names in sorted(by_page.items()):
        scan_path = scans.get((chunk_name, stem)) or source_paths(
            REPO_ROOT / "data" / "extracted" / chunk_name, stem)["scan"]
        if not scan_path:
            if names:
                print(f"\n{chunk_name}/{stem}  scan: —")
                for n in names:
                    print(f"  {n}: no scan")
            continue
        scan = Image.open(scan_path)
        spread = scan.width > scan.height
        out: list[str] = []
        boxes = {}
        for n in sorted(names):
            label = n.rsplit("_", 1)[-1].split(".")[0]  # img001
            if files.get(n) is None:
                out.append(f"  {label}  not on the wiki — cannot locate")
                continue
            score, box = locate(scan, Image.open(files[n]))
            boxes[label] = box
            side = ("L" if (box[0] + box[2]) / 2 < scan.width / 2 else "R") if spread else "-"
            flag = "" if score >= 0.6 else "  LOW MATCH — check the overview"
            cap = captions[n] or "(no caption)"
            pr = printed_of.get((chunk_name, stem))
            if cap.startswith("UNUSED-CROP") and spread and pr:
                # the other half of the spread may be the neighbour article's
                # (Vilgertshofen Wirtshaus p007, Weil p013)
                pg = min(pr) if side == "L" else max(pr)
                if not von <= pg <= bis:
                    cap += (f" — on S. {pg}, outside this article's S. {von}–{bis}: "
                            "probably the neighbour's, restore it only if its entry is here")
            out.append(f"  {label}  page {side}  box {box}  score {score:.2f}{flag}\n"
                       f"          article caption: {cap}")
        out += overlaps(boxes)
        page_caps = {n.rsplit("_", 1)[-1].split(".")[0]: captions[n] for n in names
                     if not captions[n].startswith("UNUSED-CROP")}
        printed = printed_captions(source_paths(REPO_ROOT / "data" / "extracted"
                                                / chunk_name, stem)["trkb"])
        if printed and boxes:
            # the caption lines as text: match them to the strips on the
            # captions sheet instead of transcribing the strips
            out.append("  printed captions (Transkribus, page order; check against the sheet): "
                       + " | ".join(line for _p, line in printed))
        out += caption_hints(scan, boxes, page_caps, printed, body,
                             [c for c in captions.values() if not c.startswith("UNUSED-CROP")],
                             _recut_labels(chunk_name, stem))
        # photos without a crop, crops that miss their photo (hints, §2.2);
        # crops of the page embedded in other articles count as covering
        regions = find_regions(scan)
        page_crops = dict(boxes)
        others = _page_crops(chunk_name, stem, set(names))
        got = fetch_images(others) if others else {}
        for other, path in got.items():
            if path:
                page_crops[other.rsplit("_", 1)[-1].split(".")[0]] = locate(scan, Image.open(path))[1]
        hints = compare(regions, page_crops, own=set(boxes), gray=gray_of(scan))
        pr = printed_of.get((chunk_name, stem))
        if spread and pr:
            # a photo on the half of the spread outside the article's pages is
            # the neighbour's (Aufhofen p011 R6: Bad Heilbrunn's Konventswappen)
            for k, h in enumerate(hints):
                r = re.match(r"\s*REGION R(\d+) .*MISSING\?", h)
                if r and int(r[1]) < len(regions):
                    x1, _y1, x2, _y2 = regions[int(r[1])]
                    pg = min(pr) if (x1 + x2) / 2 < scan.width / 2 else max(pr)
                    if not von <= pg <= bis:
                        hints[k] = h + (f" — on S. {pg}, outside this article's S. {von}–{bis}: "
                                        "the neighbour's, not this article's to-do")
        out += hints
        rows = side_by_side(boxes, scan.width / 2 if spread else None)
        out += [f"  ROW {' '.join(r)}  printed side by side (gallery candidates, §3.11)" for r in rows]
        need = overview_reasons(out)
        if not names and not hints:
            continue  # a page without images of this article and nothing missing
        print(f"\n{chunk_name}/{stem}  scan: {scan_path.relative_to(REPO_ROOT)}")
        print("\n".join(out))
        base = OUT_DIR / f"{chunk_name}_{stem}"
        write_overview(scan, boxes, base.with_name(base.name + "_overview.jpg"),
                       regions if hints else None)
        if need:
            verdict = "READ — " + "; ".join(need)
        elif any("UNPLACED" in o for o in out):
            verdict = "only if the captions sheet does not show the UNPLACED caption(s)"
        else:
            verdict = "skip unless a caption strip is empty or a position is in doubt"
        print(f"  overview: {_shown(base)}_overview.jpg  [{verdict}]")
        if boxes:
            write_captions(scan, boxes, base.with_name(base.name + "_captions.png"))
            print(f"  captions: {_shown(base)}_captions.png")


if __name__ == "__main__":
    main()
