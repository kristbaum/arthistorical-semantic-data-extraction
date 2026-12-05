"""Character and word error rates of every pipeline stage against the reference.

    uv run python evaluation/evaluate.py
    uv run python evaluation/evaluate.py --stage "Skill cleaning=data/cleaned-with-skill-v2"
    uv run python evaluation/evaluate.py --refresh-reference --gt-dir ../DeckenmalereiWiki/output

Writes to ``evaluation/results/``:

* ``table.md``                – the paper table(s)
* ``summary.csv``             – CER/WER (+95 % CI) per stage and level
* ``by_article.csv``          – the same per reference article
* ``segments.csv``            – per-segment scores and page attribution
* ``excluded_segments.csv``   – reference paragraphs with no counterpart in any stage
* ``reference_deviations.csv``– words where all recognisers agree but the reference differs
"""

from __future__ import annotations

import argparse
import csv
import random
import re
from collections import defaultdict
from pathlib import Path

from align import Locator, Match, word_alignment
from rapidfuzz.distance import Levenshtein
from sources import (
    DEFAULT_GT_DIR,
    EXTRACTED,
    PAGE_STAGES,
    REFERENCE_ARTICLES,
    REFERENCE_DIR,
    REPO,
    Segment,
    article_haystack,
    extract_reference,
    load_reference,
    page_haystack,
    save_reference,
)

RESULTS = Path(__file__).resolve().parent / "results"
LEVELS = ("strict", "layout")
CORRECTED = "strict, corrected reference"
SPLIT_STAGE = "Article split (formatted)"
DEFAULT_ARTICLE_STAGES = {SPLIT_STAGE: REPO / "data" / "formatted"}


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--gt-dir", type=Path, default=DEFAULT_GT_DIR)
    ap.add_argument(
        "--refresh-reference",
        action="store_true",
        help="re-extract reference/segments.jsonl from --gt-dir",
    )
    ap.add_argument(
        "--stage",
        action="append",
        default=[],
        metavar="NAME=DIR",
        help="extra article-level stage ({Band}/{Lemma}.wiki tree); repeatable",
    )
    ap.add_argument(
        "--threshold",
        type=float,
        default=0.25,
        help="exclude reference segments whose best stage CER exceeds this",
    )
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    return ap.parse_args()


def micro(matches: list[Match]) -> tuple[float, float]:
    c = sum(m.char_dist for m in matches) / max(sum(m.ref_chars for m in matches), 1)
    w = sum(m.word_dist for m in matches) / max(sum(m.ref_words for m in matches), 1)
    return c, w


def bootstrap(matches: list[Match], clusters: list[str], n: int, rng: random.Random):
    """95 % CI of CER and WER, resampling pages (segments on a page are correlated)."""
    by: dict[str, list[Match]] = defaultdict(list)
    for m, c in zip(matches, clusters, strict=True):
        by[c].append(m)
    groups = list(by.values())
    cers, wers = [], []
    for _ in range(n):
        sample = [m for g in rng.choices(groups, k=len(groups)) for m in g]
        c, w = micro(sample)
        cers.append(c)
        wers.append(w)
    cers.sort()
    wers.sort()
    lo, hi = int(0.025 * n), int(0.975 * n) - 1
    return (cers[lo], cers[hi]), (wers[lo], wers[hi])


def rescore(m: Match, ref: str) -> Match:
    """Same stage window, scored against a corrected reference text."""
    if m.tok_start < 0:
        return Match(len(ref), len(ref), len(ref.split()), len(ref.split()), "", -1, -1)
    return Match(
        Levenshtein.distance(ref, m.hyp),
        len(ref),
        Levenshtein.distance(ref.split(), m.hyp.split()),
        len(ref.split()),
        m.hyp,
        m.tok_start,
        m.tok_end,
    )


def page_stats(matches: list[Match], clusters: list[str]) -> tuple[float, int]:
    """Median CER per scan and number of scans above 10 % CER (layout failures)."""
    by: dict[str, list[Match]] = defaultdict(list)
    for m, c in zip(matches, clusters, strict=True):
        by[c].append(m)
    cers = sorted(micro(g)[0] for g in by.values())
    return cers[len(cers) // 2], sum(c > 0.10 for c in cers)


def printed_pages(scan_labels: set[str]) -> int:
    """Printed book pages on the given scans (each scan is a two-page spread)."""
    nums: set[tuple[str, int]] = set()
    for label in scan_labels:
        chunk, _, page = label.rpartition("_p")
        path = EXTRACTED / chunk / "pass1" / f"p{page}.wiki"
        if path.exists():
            for band, num in re.findall(
                r"citation-page-(?:top|bottom): (\S+) p(\d+)",
                path.read_text(encoding="utf-8"),
            ):
                nums.add((band, int(num)))
    return len(nums)


def pct(x: float) -> str:
    return f"{100 * x:.2f}"


def main() -> None:
    args = parse_args()
    rng = random.Random(args.seed)
    ref_path = REFERENCE_DIR / "segments.jsonl"
    if args.refresh_reference or not ref_path.exists():
        segments = extract_reference(args.gt_dir)
        save_reference(segments, ref_path)
        print(f"reference: extracted {len(segments)} segments → {ref_path}")
    else:
        segments = load_reference(ref_path)
    seg_by_id = {s.id: s for s in segments}

    article_stages: dict[str, Path] = dict(DEFAULT_ARTICLE_STAGES)
    for spec in args.stage:
        name, _, path = spec.partition("=")
        article_stages[name] = (
            (REPO / path) if not Path(path).is_absolute() else Path(path)
        )
    stages = list(PAGE_STAGES) + list(article_stages)

    bands = sorted({s.band for s in segments})
    # results[stage][level][seg_id] = Match ; unit[stage][seg_id] = page/article label
    results: dict[str, dict[str, dict[str, Match]]] = {
        st: {lv: {} for lv in LEVELS} for st in stages
    }
    unit: dict[str, dict[str, str]] = {st: {} for st in stages}
    coverage: dict[str, set[str]] = {st: set() for st in stages}

    for band in bands:
        band_segs = [s for s in segments if s.band == band]
        for st in stages:
            for lv in LEVELS:
                if st in PAGE_STAGES:
                    hs = page_haystack(st, band, lv)
                else:
                    if not (article_stages[st] / band).is_dir():
                        continue
                    hs = article_haystack(st, article_stages[st], band, lv)
                loc = Locator(hs)
                for s in band_segs:
                    m = loc.match(s.text)
                    results[st][lv][s.id] = m
                    if lv == "strict":
                        unit[st][s.id] = (
                            hs.unit_at(m.tok_start) if m.tok_start >= 0 else ""
                        )
            print(f"{band:9s} {st:28s} {len(band_segs)} segments")

    # Article stages may cover only some articles (e.g. cleaning run on a
    # sample). A segment is covered if the article that holds it after the
    # split exists in that stage's tree.
    for st in stages:
        for s in segments:
            if st in PAGE_STAGES or st == SPLIT_STAGE:
                coverage[st].add(s.id)
            elif s.id in results[st]["strict"]:
                lemma = unit[SPLIT_STAGE].get(s.id, "")
                if lemma and (article_stages[st] / s.band / f"{lemma}.wiki").exists():
                    coverage[st].add(s.id)

    # Validity: the reference paragraph must exist in the printed text, i.e.
    # at least one machine stage reproduces it closely.
    valid, excluded = [], []
    for s in segments:
        best = min(results[st]["strict"][s.id].cer for st in PAGE_STAGES)
        (valid if best <= args.threshold else excluded).append((s, best))
    valid_ids = [s.id for s, _ in valid]

    # Page of each segment: from the page stage that matched it best.
    page_of: dict[str, str] = {}
    for sid in valid_ids:
        st = min(PAGE_STAGES, key=lambda x: results[x]["strict"][sid].cer)
        page_of[sid] = unit[st][sid]

    RESULTS.mkdir(parents=True, exist_ok=True)
    write_segments(valid_ids, seg_by_id, stages, results, page_of, coverage)
    with (RESULTS / "excluded_segments.csv").open(
        "w", newline="", encoding="utf-8"
    ) as fh:
        w = csv.writer(fh)
        w.writerow(["segment", "best_page_stage_cer", "text"])
        for s, best in excluded:
            w.writerow([s.id, f"{best:.3f}", s.text])

    corrected: dict[str, str] = {}
    deviations = write_reference_deviations(
        valid_ids, seg_by_id, results, page_of, corrected
    )

    # ---- summary -----------------------------------------------------------
    summary_rows = []
    main_stages = [st for st in stages if coverage[st] >= set(valid_ids)]
    partial = [
        st for st in stages if st not in main_stages and coverage[st] & set(valid_ids)
    ]
    blocks = [("all", main_stages, valid_ids)]
    for st in partial:
        ids = [i for i in valid_ids if i in coverage[st]]
        blocks.append((f"subset covered by {st}", main_stages + [st], ids))

    for block, block_stages, ids in blocks:
        clusters = [page_of[i] for i in ids]
        for st in block_stages:
            for lv in LEVELS:
                ms = [results[st][lv][i] for i in ids]
                c, wr = micro(ms)
                (clo, chi), (wlo, whi) = bootstrap(ms, clusters, args.bootstrap, rng)
                med, bad = page_stats(ms, clusters)
                summary_rows.append(
                    {
                        "block": block,
                        "stage": st,
                        "level": lv,
                        "segments": len(ids),
                        "pages": len(set(clusters)),
                        "ref_chars": sum(m.ref_chars for m in ms),
                        "ref_words": sum(m.ref_words for m in ms),
                        "cer": c,
                        "cer_lo": clo,
                        "cer_hi": chi,
                        "wer": wr,
                        "wer_lo": wlo,
                        "wer_hi": whi,
                        "median_page_cer": med,
                        "pages_cer_gt_10": bad,
                    }
                )
            ms = [rescore(results[st]["strict"][i], corrected[i]) for i in ids]
            c, wr = micro(ms)
            (clo, chi), (wlo, whi) = bootstrap(ms, clusters, args.bootstrap, rng)
            med, bad = page_stats(ms, clusters)
            summary_rows.append(
                {
                    "block": block,
                    "stage": st,
                    "level": CORRECTED,
                    "segments": len(ids),
                    "pages": len(set(clusters)),
                    "ref_chars": sum(m.ref_chars for m in ms),
                    "ref_words": sum(m.ref_words for m in ms),
                    "cer": c,
                    "cer_lo": clo,
                    "cer_hi": chi,
                    "wer": wr,
                    "wer_lo": wlo,
                    "wer_hi": whi,
                    "median_page_cer": med,
                    "pages_cer_gt_10": bad,
                }
            )
    with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0]))
        w.writeheader()
        w.writerows(summary_rows)

    by_article = write_by_article(
        valid_ids, seg_by_id, main_stages, results, partial, coverage
    )
    strata = layout_strata(valid_ids, main_stages, results, page_of)
    write_table(
        blocks, summary_rows, by_article, deviations, valid, excluded, page_of, strata
    )
    print((RESULTS / "table.md").read_text(encoding="utf-8"))


def write_segments(valid_ids, seg_by_id, stages, results, page_of, coverage) -> None:
    with (RESULTS / "segments.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        head = ["segment", "article", "band", "page", "ref_chars", "ref_words"]
        for st in stages:
            head += [f"{st} | CER strict", f"{st} | WER strict", f"{st} | CER layout"]
        w.writerow(head)
        for sid in valid_ids:
            s: Segment = seg_by_id[sid]
            m0 = results[stages[0]]["strict"][sid]
            row = [sid, s.article, s.band, page_of[sid], m0.ref_chars, m0.ref_words]
            for st in stages:
                if sid in coverage[st]:
                    a, b = results[st]["strict"][sid], results[st]["layout"][sid]
                    row += [
                        f"{a.cer:.4f}",
                        f"{a.word_dist / max(a.ref_words, 1):.4f}",
                        f"{b.cer:.4f}",
                    ]
                else:
                    row += ["", "", ""]
            w.writerow(row)


def write_by_article(
    valid_ids, seg_by_id, stages, results, partial=(), coverage=None
) -> list[dict]:
    """CER/WER per reference article.

    A partial stage (one that covers only some of an article's paragraphs) gets
    three columns: the characters it covers, the article split's CER on just
    those paragraphs, and its own CER there – so the two are comparable.
    """
    rows = []
    by: dict[str, list[str]] = defaultdict(list)
    for sid in valid_ids:
        by[seg_by_id[sid].article].append(sid)
    for article, ids in by.items():
        row = {
            "article": article,
            "band": seg_by_id[ids[0]].band,
            "segments": len(ids),
            "ref_chars": sum(results[stages[0]]["strict"][i].ref_chars for i in ids),
        }
        for st in stages:
            c, wr = micro([results[st]["strict"][i] for i in ids])
            row[f"{st} CER"] = c
            row[f"{st} WER"] = wr
        for st in partial:
            sub = [i for i in ids if i in coverage[st]]
            row[f"{st} chars"] = sum(results[st]["strict"][i].ref_chars for i in sub)
            if sub:
                base = micro([results[SPLIT_STAGE]["strict"][i] for i in sub])[0]
                c, wr = micro([results[st]["strict"][i] for i in sub])
            else:
                base = c = wr = None
            row[f"{SPLIT_STAGE} on {st} subset CER"] = base
            row[f"{st} CER"] = c
            row[f"{st} WER"] = wr
        rows.append(row)
    with (RESULTS / "by_article.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def write_reference_deviations(
    valid_ids, seg_by_id, results, page_of, corrected: dict[str, str]
) -> dict[str, int]:
    """Reference words that all three page stages render identically – and differently.

    Independent recognisers rarely make the same error, so these mark places
    where the online edition deviates from the print (editorial correction or
    error in the reference). They bound how much of the measured error is
    reference noise.
    """
    total = consensus = all_wrong = 0
    with (RESULTS / "reference_deviations.csv").open(
        "w", newline="", encoding="utf-8"
    ) as fh:
        w = csv.writer(fh)
        w.writerow(["segment", "page", "reference", *PAGE_STAGES, "context"])
        for sid in valid_ids:
            ref = seg_by_id[sid].text
            rw = ref.split()
            aligned = {
                st: word_alignment(ref, results[st]["strict"][sid].hyp)
                for st in PAGE_STAGES
            }
            total += len(rw)
            fixed = list(rw)
            for k, word in enumerate(rw):
                pairs = [aligned[st][k] for st in PAGE_STAGES]
                hyps = [h for h, _clean in pairs]
                if all(h != word for h in hyps):
                    all_wrong += 1
                    clean = all(c for _h, c in pairs)
                    if clean and hyps[0] is not None and len(set(hyps)) == 1:
                        consensus += 1
                        fixed[k] = hyps[0]
                        ctx = " ".join(rw[max(0, k - 5) : k + 6])
                        w.writerow([sid, page_of[sid], word, *hyps, ctx])
            corrected[sid] = " ".join(fixed)
    return {"words": total, "consensus": consensus, "all_wrong": all_wrong}


def layout_strata(valid_ids, stages, results, page_of) -> list[dict]:
    """Scores split by whether Transkribus read the scan's layout (scan CER < 10 %).

    Transkribus has the best letter accuracy but occasionally interleaves two
    columns; this separates recognition quality from rescue of such failures.
    """
    by: dict[str, list[str]] = defaultdict(list)
    for sid in valid_ids:
        by[page_of[sid]].append(sid)
    ok, fail = [], []
    for ids in by.values():
        c, _ = micro([results["Transkribus"]["strict"][i] for i in ids])
        (ok if c < 0.10 else fail).extend(ids)
    out = []
    for name, ids in (
        ("Transkribus layout correct", ok),
        ("Transkribus layout failure", fail),
    ):
        row: dict = {
            "stratum": name,
            "scans": len({page_of[i] for i in ids}),
            "ref_chars": sum(
                results["Transkribus"]["strict"][i].ref_chars for i in ids
            ),
        }
        for st in stages:
            row[st] = micro([results[st]["strict"][i] for i in ids])[0]
            row[f"{st} layout"] = micro([results[st]["layout"][i] for i in ids])[0]
        out.append(row)
    return out


def write_table(
    blocks, rows, by_article, dev, valid, excluded, page_of, strata
) -> None:
    lines = []
    n_pages = len(set(page_of.values()))
    n_printed = printed_pages(set(page_of.values()))
    n_chars = sum(len(s.text) for s, _ in valid)
    n_words = sum(len(s.text.split()) for s, _ in valid)
    lines.append("# Error rates against the hand-checked reference\n")
    n_manual = len({s.article for s, _ in valid if s.article.startswith("manual: ")})
    manual = f" plus {n_manual} hand-transcribed scans" if n_manual else ""
    lines.append(
        f"Reference: {len(REFERENCE_ARTICLES)} articles of CBD Bd. 3/1, 3/2 and 4 re-published as "
        f"checked full text in the online CbDD (Modul 0){manual}; {len(valid)} paragraphs, "
        f"{n_words:,} words, {n_chars:,} characters on {n_pages} scans "
        f"(two-page spreads; {n_printed} printed pages). "
        f"{len(excluded)} reference paragraphs ({sum(len(s.text) for s, _ in excluded):,} characters) "
        "had no counterpart in any recogniser output and were excluded "
        "(editorial additions of the online edition).\n"
    )
    for block, block_stages, ids in blocks:
        lines.append(f"\n## Segments: {block} (n = {len(ids)})\n")
        lines.append(
            "| Text | CER (%) | WER (%) | CER, hyphenation joined (%) "
            "| WER, hyphenation joined (%) | CER, corrected ref. (%) | WER, corrected ref. (%) "
            "| median scan CER (%) | scans > 10 % CER |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for st in block_stages:
            r = {
                lv: next(
                    x
                    for x in rows
                    if x["block"] == block and x["stage"] == st and x["level"] == lv
                )
                for lv in (*LEVELS, CORRECTED)
            }
            cells = []
            for lv in (*LEVELS, CORRECTED):
                x = r[lv]
                cells.append(f"{pct(x['cer'])} [{pct(x['cer_lo'])}–{pct(x['cer_hi'])}]")
                cells.append(f"{pct(x['wer'])} [{pct(x['wer_lo'])}–{pct(x['wer_hi'])}]")
            cells += [
                pct(r["strict"]["median_page_cer"]),
                str(r["strict"]["pages_cer_gt_10"]),
            ]
            lines.append(f"| {st} | " + " | ".join(cells) + " |")
    lines.append(
        "\n95 % bootstrap intervals in brackets (pages resampled). *Corrected ref.*: "
        "reference words on which Transkribus, Surya and the merge all agree on the same "
        "other reading are replaced by that reading (residual OCR errors in the online "
        "edition, e.g. »HI.« for »Hl.«, »0« for »O«).\n"
    )

    lines.append(
        "\n## By layout status of the scan (CER %, strict / hyphenation joined)\n"
    )
    st_names = [
        k
        for k in strata[0]
        if k not in ("stratum", "scans", "ref_chars") and not k.endswith(" layout")
    ]
    lines.append("| Scans | n | chars | " + " | ".join(st_names) + " |")
    lines.append("|---|---:|---:|" + "---:|" * len(st_names))
    for r in strata:
        lines.append(
            f"| {r['stratum']} | {r['scans']} | {r['ref_chars']:,} | "
            + " | ".join(f"{pct(r[n])} / {pct(r[n + ' layout'])}" for n in st_names)
            + " |"
        )

    lines.append("\n## Per article (strict CER %)\n")
    # main stages, then per partial stage: covered chars, split on that subset, stage
    cols: list[tuple[str, str]] = []  # (header, row key)
    for k in by_article[0]:
        if k.endswith(" chars") and k != "ref_chars":
            st = k.removesuffix(" chars")
            cols.append((f"{st}: chars covered", k))
        elif k.endswith(" CER"):
            cols.append((k.removesuffix(" CER"), k))

    def cell(r: dict, key: str) -> str:
        v = r[key]
        if v is None:
            return "–"
        return f"{v:,}" if key.endswith(" chars") else pct(v)

    lines.append("| Article | Bd. | chars | " + " | ".join(h for h, _ in cols) + " |")
    lines.append("|---|---|---:|" + "---:|" * len(cols))
    for r in sorted(by_article, key=lambda r: -r["ref_chars"]):
        lines.append(
            f"| {r['article']} | {r['band']} | {r['ref_chars']:,} | "
            + " | ".join(cell(r, k) for _, k in cols)
            + " |"
        )
    if any(k.endswith(" chars") and k != "ref_chars" for k in by_article[0]):
        lines.append(
            "\nStages that cover only some paragraphs are scored on those paragraphs "
            "only; the column before each such stage gives the article split on the "
            "same paragraphs for comparison (– = no paragraph of the article covered).\n"
        )

    lines.append("\n## Reference noise\n")
    lines.append(
        f"Of {dev['words']:,} reference words, {dev['all_wrong']:,} "
        f"({pct(dev['all_wrong'] / dev['words'])} %) are missed by all three page-level texts; "
        f"at {dev['consensus']:,} ({pct(dev['consensus'] / dev['words'])} %) Transkribus, Surya and "
        "the merge agree on the same different reading – most likely a deviation of the "
        "reference from the print (see reference_deviations.csv).\n"
    )
    (RESULTS / "table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
