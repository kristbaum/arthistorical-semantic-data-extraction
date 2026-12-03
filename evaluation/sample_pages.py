"""Draw a stratified sample of scans for hand transcription.

    uv run python evaluation/sample_pages.py --per-band 3 --seed 1

The online-CbDD reference covers only Bd. 3/1, 3/2 and 4. To extend the
evaluation to every volume, transcribe the sampled scans by hand from the
page images (not from any OCR output, which would bias the reference towards
that system) and save each as ``evaluation/reference/manual/{scan}.txt``:
plain text, one paragraph per block separated by a blank line, no running
headers, page numbers or captions. ``evaluate.py --refresh-reference`` then
adds them to the reference.

Only body-text scans are eligible: pages of the merged text with at least
``--min-chars`` characters, outside the register volume and outside the
first scans of each volume (front matter).
"""

from __future__ import annotations

import argparse
import csv
import random
import re

from sources import EXTRACTED, REFERENCE_DIR, iter_band_pages
from textnorm import normalize

_DROPBOX = re.compile(r"<!-- dropbox: (\S+) -->")
_CITE = re.compile(r"citation-page-(?:top|bottom): \S+ p(\d+)")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--per-band", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--min-chars", type=int, default=2500)
    ap.add_argument(
        "--skip-front",
        type=int,
        default=12,
        help="scans skipped at the start of a volume",
    )
    args = ap.parse_args()

    rng = random.Random(args.seed)
    bands = sorted(
        {d.name.split("_chunk")[0] for d in EXTRACTED.glob("*_chunk*")} - {"Index"}
    )
    manual = REFERENCE_DIR / "manual"
    manual.mkdir(parents=True, exist_ok=True)
    rows = []
    for band in bands:
        pages = list(iter_band_pages(band, "pass1", "p*.wiki"))[args.skip_front :]
        eligible = []
        for label, path in pages:
            raw = path.read_text(encoding="utf-8")
            if len(normalize(raw)) >= args.min_chars:
                eligible.append((label, raw))
        for label, raw in sorted(
            rng.sample(eligible, min(args.per_band, len(eligible)))
        ):
            m = _DROPBOX.search(raw)
            rows.append(
                {
                    "band": band,
                    "scan": label,
                    "printed_pages": "/".join(_CITE.findall(raw)),
                    "link": m.group(1) if m else "",
                    "file": f"evaluation/reference/manual/{label}.txt",
                }
            )
    out = REFERENCE_DIR / "manual_sample.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} scans from {len(bands)} volumes → {out}")


if __name__ == "__main__":
    main()
