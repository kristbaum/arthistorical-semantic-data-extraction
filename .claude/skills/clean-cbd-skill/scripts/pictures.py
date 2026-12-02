#!/usr/bin/env python3
"""Find photo regions on a page scan (numpy only) — for BADCROP / MISSING.

A printed halftone photo is a dense block of mid-tones; text is sparse black
strokes on paper. The scan is cut into 16 px blocks, blocks that look like a
photo are joined, and each joined region is split at white gutters (two
medallions side by side) and trimmed to the picture's edge.

Works on hard-edged photos (most of the corpus). Misses line drawings (floor
plans) and vignetted pictures that fade into the paper, and the shadow in the
binding can glue a page into one region — so its findings are hints for the
cleaning agent, never applied blindly.

Used by page_images.py (hints + green boxes on the overview) and recrop.py.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

B = 16          # block size in scan pixels
PAPER = 215     # grey value above which a pixel counts as paper (set per scan)


def paper_level(gray: np.ndarray) -> int:
    """Paper threshold for this scan: yellowed pages are darker (Hohenpeißenberg
    p006), so take it from the scan — 25 below the brightest common grey."""
    sample = gray[::7, ::7]
    return int(min(225, max(150, np.percentile(sample, 85) - 25)))


def _blocks(gray: np.ndarray) -> np.ndarray:
    h, w = gray.shape
    hb, wb = h // B, w // B
    return gray[:hb * B, :wb * B].reshape(hb, B, wb, B).swapaxes(1, 2).reshape(hb, wb, B * B)


def _mask(gray: np.ndarray) -> np.ndarray:
    global PAPER
    PAPER = paper_level(gray)
    g = _blocks(gray)
    ink = (g < PAPER).mean(axis=2)
    mid = ((g >= 70 * PAPER / 215) & (g < PAPER)).mean(axis=2)
    return ((ink > 0.55) & (mid > 0.30)) | (ink > 0.85)


def _morph(mask: np.ndarray, r: int, op: str) -> np.ndarray:
    pad = np.pad(mask, r, constant_values=(op == "erode"))
    out = np.ones_like(mask) if op == "erode" else np.zeros_like(mask)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            sl = pad[r + dy:r + dy + mask.shape[0], r + dx:r + dx + mask.shape[1]]
            out = (out & sl) if op == "erode" else (out | sl)
    return out


def _components(mask: np.ndarray):
    seen = np.zeros_like(mask)
    h, w = mask.shape
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                stack, ys, xs = [(y, x)], [], []
                seen[y, x] = True
                while stack:
                    cy, cx = stack.pop()
                    ys.append(cy)
                    xs.append(cx)
                    for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
                yield min(xs), min(ys), max(xs) + 1, max(ys) + 1, len(ys)


def trim(gray: np.ndarray, box) -> tuple[int, int, int, int] | None:
    """Shrink a box to the picture: drop edge rows/cols that are nearly all paper."""
    x1, y1, x2, y2 = box
    sub = gray[y1:y2, x1:x2] >= PAPER
    if not sub.size:
        return None
    kc = np.where(sub.mean(axis=0) < 0.9)[0]
    kr = np.where(sub.mean(axis=1) < 0.9)[0]
    if not len(kc) or not len(kr):
        return None
    return x1 + int(kc[0]), y1 + int(kr[0]), x1 + int(kc[-1]) + 1, y1 + int(kr[-1]) + 1


def split(gray: np.ndarray, box, depth: int = 0) -> list[tuple[int, int, int, int]]:
    """Split at white gutters (>= 12 px of paper across the region), trim."""
    t = trim(gray, box)
    if not t:
        return []
    x1, y1, x2, y2 = t
    if depth > 4:
        return [t]
    sub = gray[y1:y2, x1:x2] >= PAPER
    for axis in (0, 1):
        gut = sub.mean(axis=axis) > 0.93
        n = len(gut)
        i = int(n * 0.08)
        while i < n - int(n * 0.08):
            if gut[i]:
                j = i
                while j < n and gut[j]:
                    j += 1
                if j - i >= 12:
                    a, b = (((x1, y1, x1 + i, y2), (x1 + j, y1, x2, y2)) if axis == 0
                            else ((x1, y1, x2, y1 + i), (x1, y1 + j, x2, y2)))
                    return split(gray, a, depth + 1) + split(gray, b, depth + 1)
                i = j
            i += 1
    return [t]


def snap(gray: np.ndarray, box, pad: int = 40) -> tuple[int, int, int, int] | None:
    """A box drawn by eye -> the picture inside it: widen a little, trim paper."""
    h, w = gray.shape
    x1, y1, x2, y2 = box
    return trim(gray, (max(0, x1 - pad), max(0, y1 - pad), min(w, x2 + pad), min(h, y2 + pad)))


def gray_of(scan: Image.Image) -> np.ndarray:
    return np.asarray(scan.convert("L"), dtype=np.uint8)


def find_regions(scan: Image.Image) -> list[tuple[int, int, int, int]]:
    """Photo regions on the scan, in scan pixels, in reading order (deterministic)."""
    gray = gray_of(scan)
    H, W = gray.shape
    m = _morph(_morph(_mask(gray), 1, "dilate"), 1, "erode")   # close small holes
    m = _morph(_morph(m, 2, "erode"), 2, "dilate")              # drop thin text clusters
    out = []
    for x1, y1, x2, y2, n in _components(m):
        bw, bh = x2 - x1, y2 - y1
        if bw < 12 or bh < 12 or n / (bw * bh) < 0.5:
            continue  # too small, or ragged (text)
        box = (x1 * B, y1 * B, min(W, x2 * B), min(H, y2 * B))
        if box[0] <= B or box[1] <= B or box[2] >= W - B or box[3] >= H - B:
            continue  # touches the scan border: the dark scanner bed, or a page
            # glued to it (Grünsink p013) — printed photos keep a page margin
        for r in split(gray, box):
            w_, h_ = r[2] - r[0], r[3] - r[1]
            # real pictures are >= ~250 px on the short side; thin strips are
            # text columns on yellowed paper
            if min(w_, h_) >= 250 and max(w_, h_) / min(w_, h_) <= 4:
                out.append(tuple(int(v) for v in r))
    # reading order: page half, then top to bottom, then left to right
    return sorted(out, key=lambda r: (r[0] >= W / 2 if W > H else 0, r[1] // 200, r[0]))


def overlap(a, b) -> tuple[float, float]:
    """(IoU, share of b inside a)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0, 0.0
    i = w * h
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])  # noqa: E731
    return i / (area(a) + area(b) - i), i / area(b)


def text_like(gray: np.ndarray, box) -> bool:
    """A crop box that holds running text: regular blank gaps between lines
    (floor plans and drawings have long lines crossing most rows)."""
    x1, y1, x2, y2 = box
    sub = gray[y1:y2, x1:x2]
    if sub.size == 0:
        return False
    rows = (sub < PAPER).mean(axis=1) > 0.02          # row holds ink
    blank = 1 - rows.mean()
    flips = int(np.count_nonzero(rows[1:] != rows[:-1]))
    per_1000 = flips * 1000 / max(1, len(rows))
    return 0.2 <= blank <= 0.75 and per_1000 >= 20


def compare(regions, crops: dict[str, tuple], own: set[str] | None = None,
            gray: np.ndarray | None = None) -> list[str]:
    """Hint lines: photos without a crop, crops that miss their photo.

    `crops` are all crops of the page (also those other articles embed);
    CROP lines only for those in `own`. A photo inside a group crop (eight
    emblems in one crop) counts as covered."""
    lines = []
    # a crop that holds part of a photo (10–80 %) cuts across it: it does not
    # count as covering the photos it holds fully
    cuts = {k: [i for i, r in enumerate(regions) if 0.1 < overlap(b, r)[1] < 0.8]
            for k, b in crops.items()}
    clean = {k: b for k, b in crops.items() if not cuts[k]}
    for i, r in enumerate(regions):
        best = max(((overlap(r, b)[0], k) for k, b in crops.items()), default=(0.0, "-"))
        inside = max((overlap(b, r)[1] for b in clean.values()), default=0.0)
        if best[0] > 0.8 or inside > 0.8:
            continue
        if best[0] <= 0.3 and inside < 0.3:
            lines.append(f"  REGION R{i} {r}: photo without a crop — MISSING? (recrop.py --new)")
        else:
            lines.append(f"  REGION R{i} {r}: only partly covered by {best[1]} "
                         f"(IoU {best[0]:.2f}) — BADCROP? (recrop.py --replace)")
    for k, b in crops.items():
        if own is not None and k not in own:
            continue
        iou, inside = max((overlap(r, b) for r in regions), default=(0.0, 0.0))
        if iou > 0.8:
            continue
        if cuts[k]:
            lines.append(f"  CROP {k}: cuts across "
                         + ", ".join(f"R{i}" for i in cuts[k]) + " — BADCROP")
            continue
        covers = sum(overlap(b, r)[1] > 0.8 for r in regions)
        if covers >= 2:
            continue  # a group crop holding several photos — allowed
        if inside > 0.8:
            lines.append(f"  CROP {k}: lies inside a larger photo (IoU {iou:.2f}) — "
                         "sub-crop or duplicate?")
        elif inside < 0.3 and gray is not None and text_like(gray, b):
            lines.append(f"  CROP {k}: holds text, not a picture — BADCROP")
    return lines
