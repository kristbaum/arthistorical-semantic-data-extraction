"""Flag possible content changes made by the LLM merge (pass 1).

    uv run python evaluation/flags.py                 # reference bands only
    uv run python evaluation/flags.py --band Band01   # any band (no reference check)
    uv run python evaluation/flags.py --all

Per scan (PDF page), at the layout normalisation level (line-end hyphens
joined, case and punctuation ignored):

insertion (word)
    a run of merged words of which none occurs in either OCR output on that
    page (concatenations of two adjacent OCR words count as present, so a
    rejoined "Altar raum" → "Altarraum" is not flagged).
insertion (passage)
    a run of >= MIN_RUN merged words whose word 4-grams occur in neither OCR
    output – catches invented sentences built from ordinary words.
omission (both / Transkribus only / Surya only)
    a run of >= MIN_RUN consecutive OCR words whose word 4-grams are all
    missing from the merge. "both" is the criterion of the paper draft (text
    present in both recognisers); single-source runs catch the case where one
    recogniser dropped a passage and the merge followed it.

Where the reference covers the flagged spot (the words around it occur in the
reference text of that scan), the flag is classified automatically:

* insertion  – ``corroborated`` if the inserted words occur in the reference
  there (a correction), else ``unsupported`` (needs review).
* omission   – ``confirmed`` if the passage occurs in the reference (text was
  really lost), else ``not in reference`` (running header, page number,
  caption fragment … – a legitimate removal).

Writes ``results/flags.csv`` and ``results/flags.md``.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sources import (
    EXTRACTED,
    REFERENCE_DIR,
    REPO,
    iter_band_pages,
    load_reference,
    parse_article_file,
)
from textnorm import key, normalize, tokens

RESULTS = Path(__file__).resolve().parent / "results"
MIN_RUN = 5
CTX = 3
_FILE_CAPTION = re.compile(r"\[\[(?:File|Datei):[^\]|]*(?:\|[^\]|]*)*?\|([^\]|]*)\]\]")
_DROPBOX = re.compile(r"<!-- dropbox: (\S+) -->")


def page_tokens(raw: str) -> list[str]:
    # keep captions: the OCR outputs contain them as running text
    raw = _FILE_CAPTION.sub(
        lambda m: "\n" + (m.group(1) if m.group(1) != "thumb" else "") + "\n", raw
    )
    return [t for t in tokens(normalize(raw, "layout")) if key(t)]


_FUNCTION_WORDS = frozenset(
    [
        "der",
        "die",
        "das",
        "den",
        "dem",
        "des",
        "und",
        "ist",
        "sind",
        "wird",
        "werden",
        "mit",
        "in",
        "im",
        "von",
        "zu",
        "auf",
        "als",
        "sich",
        "ein",
        "eine",
        "einer",
        "eines",
        "nicht",
        "auch",
        "durch",
        "wie",
        "bei",
        "für",
        "über",
        "aus",
        "an",
        "am",
    ]
)


def category(text: str) -> str:
    """Prose (candidate invention) vs list/table material (registers, maps, Maße)."""
    ks = [key(t) for t in text.split()]
    share = sum(k in _FUNCTION_WORDS for k in ks) / max(len(ks), 1)
    return (
        "prose"
        if share >= 0.15 and len(set(ks)) / max(len(ks), 1) > 0.6
        else "list/table"
    )


def grams(keys: list[str], n: int = 4) -> set[tuple[str, ...]]:
    return {tuple(keys[i : i + n]) for i in range(len(keys) - n + 1)}


def runs(flags: list[bool], min_len: int) -> list[tuple[int, int]]:
    out, start = [], None
    for i, f in enumerate([*flags, False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    return out


def missing_runs(src: list[str], present: set, merged: set) -> list[tuple[int, int]]:
    """Runs of src tokens covered only by 4-grams that are in ``present`` but not ``merged``."""
    k = src
    cover = [False] * len(k)
    for i in range(len(k) - 3):
        g = tuple(k[i : i + 4])
        if g in present and g not in merged:
            for j in range(i, i + 4):
                cover[j] = True
    # a token is only "lost" if no merged 4-gram covers it
    for i in range(len(k) - 3):
        if tuple(k[i : i + 4]) in merged:
            for j in range(i, i + 4):
                cover[j] = False
    return runs(cover, MIN_RUN)


DEFAULT_TRACK = {
    "Article split": "data/formatted",
    "Pass 2": "data/pass2",
    "Skill cleaning": "data/cleaned-with-skill-v2",
}


class Tracker:
    """Follows passage flags through later, article-level stages.

    The article holding a flag is found by 4-gram votes in the split tree
    (complete for every band); a later stage is checked only if it has that
    article. Insertions are "kept" if >= 50 % of their 4-grams are still
    there; omissions "restored" if >= 50 % of theirs reappear.
    """

    def __init__(self, stages: dict[str, Path], band: str):
        self.files: dict[str, dict[str, set]] = {}
        self.index: dict[tuple, str] = {}
        for name, root in stages.items():
            arts: dict[str, set] = {}
            for path in (
                sorted((root / band).glob("*.wiki")) if (root / band).is_dir() else []
            ):
                _t, _f, body = parse_article_file(path.read_text(encoding="utf-8"))
                arts[path.stem] = grams([key(t) for t in page_tokens(body)])
            self.files[name] = arts
        split = next(iter(stages))
        for lemma, gs in self.files[split].items():
            for g in gs:
                self.index.setdefault(g, lemma)

    def lemma(self, gs: set) -> str:
        votes = Counter(self.index[g] for g in gs if g in self.index)
        return votes.most_common(1)[0][0] if votes else ""

    def follow(self, span: list[str], ctx: list[str]) -> dict[str, str]:
        span_g, lemma = grams(span), self.lemma(grams(ctx) | grams(span))
        out = {"lemma": lemma}
        for name, arts in self.files.items():
            if lemma in arts and span_g:
                out[name] = (
                    "present"
                    if len(span_g & arts[lemma]) / len(span_g) >= 0.5
                    else "absent"
                )
            else:
                out[name] = ""
        return out


def load_reference_pages() -> dict[str, list[str]]:
    """Reference keys per scan, from evaluate.py's page attribution."""
    seg_csv = RESULTS / "segments.csv"
    if not seg_csv.exists():
        return {}
    text = {s.id: s.text for s in load_reference(REFERENCE_DIR / "segments.jsonl")}
    pages: dict[str, list[str]] = defaultdict(list)
    with seg_csv.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pages[row["page"]].extend(
                key(t) for t in tokens(text[row["segment"]]) if key(t)
            )
    return pages


def neighbours(label: str) -> list[str]:
    chunk, _, p = label.rpartition("_p")
    n = int(p)
    return [f"{chunk}_p{n + d:03d}" for d in (-1, 0, 1)]


def contains(hay: list[str], needle: list[str]) -> bool:
    if not needle:
        return False
    m = len(needle)
    first = needle[0]
    return any(hay[i : i + m] == needle for i, h in enumerate(hay) if h == first)


def passage(
    base: dict[str, Any],
    tracker: Tracker,
    src: list[str],
    toks: list[str],
    a: int,
    b: int,
) -> dict[str, Any]:
    """Row for a passage flag, followed into the later stages."""
    return {
        **base,
        "text": " ".join(toks[a:b]),
        "context": " ".join(toks[max(0, a - 6) : b + 6]),
        "words": b - a,
        **tracker.follow(src[a:b], src[max(0, a - 8) : b + 8]),
    }


class RefCheck:
    """Classifies a flag against the reference text of its scan (and neighbours)."""

    def __init__(self, ref: list[str], on_page: bool):
        self.ref, self.ref_set, self.on_page = ref, set(ref), on_page
        self._grams: set | None = None

    @property
    def ref_grams(self) -> set:
        if self._grams is None:
            self._grams = grams(self.ref)
        return self._grams

    def word_insertion(self, seq: list[str], a: int, b: int) -> str:
        if not self.on_page:
            return "no reference"
        ctx = seq[max(0, a - CTX) : a] + seq[b : b + CTX]
        if not ctx or not all(c in self.ref_set for c in ctx):
            return "outside reference"
        span = seq[a:b]
        ok = contains(self.ref, span) if len(span) > 1 else span[0] in self.ref_set
        return "corroborated" if ok else "unsupported"

    def passage(self, seq: list[str], a: int, b: int, yes: str, no: str) -> str:
        """``yes`` if >= 50 % of the span's 4-grams occur in the reference."""
        if not self.on_page:
            return "no reference"
        before, after = seq[max(0, a - CTX) : a], seq[b : b + CTX]
        if not (contains(self.ref, before) or contains(self.ref, after)):
            return "outside reference"
        span = grams(seq[a:b])
        return yes if len(span & self.ref_grams) / max(len(span), 1) >= 0.5 else no


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--band", action="append", help="band(s) to check")
    g.add_argument("--all", action="store_true", help="all bands in data/extracted")
    ap.add_argument(
        "--track",
        action="append",
        metavar="NAME=DIR",
        help="article-level stage to follow flags into (default: split, pass 2, "
        "skill cleaning); the first one must be the complete split tree",
    )
    args = ap.parse_args()
    track_specs = (
        dict(t.partition("=")[::2] for t in args.track) if args.track else DEFAULT_TRACK
    )
    track = {n: REPO / d for n, d in track_specs.items()}

    refs = load_reference_pages()
    if args.all:
        bands = sorted(
            {d.name.split("_chunk")[0] for d in EXTRACTED.glob("*_chunk*")} - {"Index"}
        )
    elif args.band:
        bands = args.band
    else:
        bands = sorted(
            {s.band for s in load_reference(REFERENCE_DIR / "segments.jsonl")}
        )

    rows: list[dict[str, Any]] = []
    for band in bands:
        surya = dict(iter_band_pages(band, "wiki", "p*.wiki"))
        trans = dict(iter_band_pages(band, "add_txt", "*.txt"))
        tracker = Tracker(track, band)
        for label, mpath in iter_band_pages(band, "pass1", "p*.wiki"):
            raw = mpath.read_text(encoding="utf-8")
            link = (_DROPBOX.search(raw) or [None, ""])[1]
            mt = page_tokens(raw)
            st = (
                page_tokens(surya[label].read_text(encoding="utf-8"))
                if label in surya
                else []
            )
            tt = (
                page_tokens(trans[label].read_text(encoding="utf-8"))
                if label in trans
                else []
            )
            mk, sk, tk = (
                [key(t) for t in mt],
                [key(t) for t in st],
                [key(t) for t in tt],
            )
            chk = RefCheck(
                [k for nb in neighbours(label) for k in refs.get(nb, [])], label in refs
            )
            base: dict[str, Any] = {"band": band, "scan": label, "link": link}

            # insertions (word)
            ocr = set(sk) | set(tk)
            for seq in (sk, tk):
                ocr |= {seq[i] + seq[i + 1] for i in range(len(seq) - 1)}
            for a, b in runs([k not in ocr for k in mk], 1):
                rows.append(
                    {
                        **base,
                        "type": "insertion (word)",
                        "text": " ".join(mt[a:b]),
                        "context": " ".join(mt[max(0, a - 6) : b + 6]),
                        "words": b - a,
                        "status": chk.word_insertion(mk, a, b),
                    }
                )
            # insertions (passage): merged runs not backed by any OCR 4-gram
            mg, sg, tg = grams(mk), grams(sk), grams(tk)
            for a, b in missing_runs(mk, mg - sg - tg, sg | tg):
                row = passage(base, tracker, mk, mt, a, b)
                row["type"] = "insertion (passage)"
                row["category"] = category(row["text"])
                row["status"] = chk.passage(mk, a, b, "corroborated", "unsupported")
                rows.append(row)
            # omissions
            for typ, src, toks, present in (
                ("omission (both)", tk, tt, sg & tg),
                ("omission (Transkribus only)", tk, tt, tg - sg),
                ("omission (Surya only)", sk, st, sg - tg),
            ):
                for a, b in missing_runs(src, present, mg):
                    row = passage(base, tracker, src, toks, a, b)
                    row["type"] = typ
                    row["status"] = chk.passage(
                        src, a, b, "confirmed", "not in reference"
                    )
                    rows.append(row)
        print(f"{band}: {sum(r['band'] == band for r in rows)} flags")

    RESULTS.mkdir(exist_ok=True)
    fields = [
        "band",
        "scan",
        "type",
        "status",
        "category",
        "words",
        "lemma",
        *track,
        "text",
        "context",
        "link",
    ]
    with (RESULTS / "flags.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    write_summary(rows, refs, list(track))


def write_summary(rows: list[dict[str, Any]], refs: dict, track: list[str]) -> None:
    ref_scans = {r["scan"] for r in rows if r["scan"] in refs}
    c = Counter((r["type"], r["status"]) for r in rows)
    types = [
        "insertion (word)",
        "insertion (passage)",
        "omission (both)",
        "omission (Transkribus only)",
        "omission (Surya only)",
    ]
    statuses = [
        "corroborated",
        "unsupported",
        "confirmed",
        "not in reference",
        "outside reference",
        "no reference",
    ]
    scans = len({r["scan"] for r in rows}) if rows else 0
    lines = [
        "# Content-change flags of the LLM merge\n",
        (
            f"{len(rows):,} flags on {scans} scans with flags; "
            f"{len(ref_scans)} of them have reference text.\n"
        ),
        "| Flag | total | " + " | ".join(statuses) + " | words |",
        "|---|---:|" + "---:|" * (len(statuses) + 1),
    ]
    for t in types:
        tot = sum(v for (tt, _), v in c.items() if tt == t)
        words = sum(int(r.get("words", 0)) for r in rows if r["type"] == t)
        lines.append(
            f"| {t} | {tot} | "
            + " | ".join(str(c[(t, s)]) for s in statuses)
            + f" | {words} |"
        )
    ins = [r for r in rows if r["type"] == "insertion (passage)"]
    lines += [
        "",
        "## Passage insertions by category",
        "",
        "| category | flags | words | >= 20 words |",
        "|---|---:|---:|---:|",
    ]
    for cat in ("prose", "list/table"):
        sel = [r for r in ins if r.get("category") == cat]
        lines.append(
            f"| {cat} | {len(sel)} | {sum(int(r['words']) for r in sel)} | "
            f"{sum(int(r['words']) >= 20 for r in sel)} |"
        )
    lines += [
        "",
        "## Flags followed into later stages",
        "",
        (
            "Cells: still present / checked (articles that exist in that stage). "
            'For omissions "present" means the lost passage was restored.'
        ),
        "",
        "| Flag | " + " | ".join(track) + " |",
        "|---|" + "---:|" * len(track),
    ]
    for t in types[1:]:
        cells = []
        for name in track:
            chk = [r for r in rows if r["type"] == t and r.get(name)]
            cells.append(f"{sum(r[name] == 'present' for r in chk)} / {len(chk)}")
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    # Matched: each later stage against the split, on the same flags only.
    split, later = track[0], track[1:]
    lines += [
        "",
        (
            f"Matched comparison (same flags): still present in *{split}* → in the later stage. "
            f"The {split} figure for omissions is the tracker's false-restoration baseline "
            "(the split cannot restore text)."
        ),
        "",
        "| Flag | " + " | ".join(f"{split} → {n}" for n in later) + " |",
        "|---|" + "---:|" * len(later),
    ]
    variants = [(t, None) for t in types[1:]] + [("insertion (passage)", "prose")]
    for t, cat in variants:
        cells = []
        for name in later:
            chk = [
                r
                for r in rows
                if r["type"] == t
                and r.get(name)
                and (cat is None or r.get("category") == cat)
            ]
            a = sum(r.get(split) == "present" for r in chk)
            b = sum(r[name] == "present" for r in chk)
            cells.append(f"{a} → {b} / {len(chk)}")
        label = f"{t}, {cat} only" if cat else t
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    (RESULTS / "flags.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    with (RESULTS / "flags_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(
            {f"{t} | {s}": v for (t, s), v in c.items()},
            fh,
            ensure_ascii=False,
            indent=1,
        )


if __name__ == "__main__":
    main()
