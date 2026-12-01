#!/usr/bin/env python3
"""Summarise a `_cleaning_report.md` into a statistics block at its bottom.

Reads every `## {Band} / {Lemma}` section and its `- TAG …` entries, counts
the tags, sorts each entry into a kind of error (from its tag, or from
keywords when the tag is the catch-all CHECK or SCAN), and writes a Markdown
block between `<!-- stats:start -->` and `<!-- stats:end -->` at the end of
the report. An earlier block is replaced; article sections appended below an
old block end up above the new one.

    S=.claude/skills/clean-cbd-skill/scripts
    uv run python $S/report_stats.py data/cleaned/_cleaning_report.md          # print
    uv run python $S/report_stats.py data/cleaned/_cleaning_report.md --apply  # write
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

START = "<!-- stats:start -->"
END = "<!-- stats:end -->"

SECTION_RE = re.compile(r"^## (?P<band>Band\S+|Index\S*) / (?P<lemma>.+?)\s*$")
ENTRY_RE = re.compile(r"^- (?P<tag>[A-Z][A-Z-]+)\b:?\s*(?P<text>.*)$")
IMG_RE = re.compile(r"img\d{3}")
IMG_RANGE_RE = re.compile(r"img(\d{3})[–-](?:img)?(\d{3})")

# What each tag means; OPEN tags still need a human.
MEANING = {
    "CAPTION": "caption added or corrected",
    "NOCAPTION": "no caption printed",
    "GALLERY": "series put into a gallery",
    "SCAN": "settled on the page scan",
    "SLIP": "LLM pass-1 slip reverted",
    "OCR": "OCR misreading fixed",
    "LAYOUT": "layout / structure repaired",
    "LEFTOVER": "splitting leftover removed",
    "RESTORED": "text dropped by Surya restored",
    "ENTITY": "entity judgement call",
    "CHECK": "other, see text",
    "ABK": "abbreviation tagging",
    "MISSING": "**needs re-crop**",
    "BADCROP": "**needs re-crop**",
    "LOWMATCH": "**needs re-crop**",
    "UNSURE": "**needs review**",
    "FOREIGN": "**needs review**",
}
OPEN = {"MISSING", "BADCROP", "LOWMATCH", "UNSURE", "FOREIGN"}

TAG_KIND = {
    "CAPTION": "Image captions",
    "NOCAPTION": "Image captions",
    "GALLERY": "Image placement",
    "MISSING": "Image crops",
    "BADCROP": "Image crops",
    "LOWMATCH": "Image crops",
    "LEFTOVER": "Splitting leftovers",
    "FOREIGN": "Splitting leftovers",
    "RESTORED": "Text dropped by OCR",
    "SLIP": "LLM pass-1 slips",
    "OCR": "OCR misreadings",
    "LAYOUT": "Layout / structure",
    "ABK": "Abbreviations",
    "ENTITY": "Entity decisions",
    "UNSURE": "Unresolved",
}
# For CHECK / SCAN: first matching rule wins.
KEYWORD_KIND = [
    (r"pass[ -]?1|invented|inserted|normalis|moderni[sz]", "LLM pass-1 slips"),
    (r"split off into the head|began with the bibliography|neighbou?r|next article",
     "Splitting leftovers"),
    (r"left as printed|left as is|implausible", "Printed oddities (kept)"),
    (r"heading|`==|label|run into|split off|split into|Maße table|Befund",
     "Layout / structure"),
    (r"running header|page-break|rejoin|fragment|duplicat|moved from the middle",
     "Layout / structure"),
    (r"img\d{3}|floor plan|caption", "Image placement"),
    (r"Transkribus|both OCRs|OCR|Surya|→", "OCR misreadings"),
]
FALLBACK_KIND = {"SCAN": "OCR misreadings"}


def kind_of(tag: str, text: str) -> str:
    if tag in TAG_KIND:
        return TAG_KIND[tag]
    for pattern, kind in KEYWORD_KIND:
        if re.search(pattern, text, re.IGNORECASE):
            return kind
    return FALLBACK_KIND.get(tag, "Other")


def count_images(text: str) -> int:
    """Number of images an entry touches (img001–004 counts as four)."""
    n = sum(abs(int(b) - int(a)) + 1 for a, b in IMG_RANGE_RE.findall(text))
    return n + len(set(IMG_RE.findall(IMG_RANGE_RE.sub("", text))))


def parse(report: str) -> dict[str, list[tuple[str, str]]]:
    articles: dict[str, list[tuple[str, str]]] = {}
    current = None
    for line in report.splitlines():
        m = SECTION_RE.match(line)
        if m:
            current = f"{m['band']} / {m['lemma']}"
            articles.setdefault(current, [])
            continue
        m = ENTRY_RE.match(line)
        if m and current:
            articles[current].append((m["tag"], m["text"]))
    return articles


def pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f} %" if total else "–"


def build(articles) -> str:
    n_art = len(articles)
    entries = [(a, t, x) for a, es in articles.items() for t, x in es]
    n_ent = len(entries)
    out = [START, "", "## Statistics", ""]
    if not n_art:
        return "\n".join(out + ["No articles yet.", "", END])

    bands = Counter(a.split(" / ")[0] for a in articles)
    out += [f"**{n_art} articles** "
            f"({', '.join(f'{b}: {c}' for b, c in sorted(bands.items()))}), "
            f"**{n_ent} report entries**, {n_ent / n_art:.1f} per article on average.", ""]

    kinds: dict[str, list[str]] = defaultdict(list)
    for a, t, x in entries:
        kinds[kind_of(t, x)].append(a)
    out += ["### Kinds of error", "",
            "| Kind | Entries | Share | Articles affected |",
            "|---|--:|--:|--:|"]
    for kind, arts in sorted(kinds.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n_a = len(set(arts))
        out.append(f"| {kind} | {len(arts)} | {pct(len(arts), n_ent)} | "
                   f"{n_a} ({pct(n_a, n_art)}) |")
    out.append("")

    tags = Counter(t for _, t, _ in entries)
    tag_arts: dict[str, set[str]] = defaultdict(set)
    for a, t, _ in entries:
        tag_arts[t].add(a)
    out += ["### By tag", "",
            "| Tag | Entries | Share | Articles | Meaning |",
            "|---|--:|--:|--:|---|"]
    for tag, n in tags.most_common():
        out.append(f"| `{tag}` | {n} | {pct(n, n_ent)} | {len(tag_arts[tag])} | "
                   f"{MEANING.get(tag, '')} |")
    out.append("")

    cap_imgs = sum(count_images(x) for _, t, x in entries if t == "CAPTION")
    nocap_imgs = sum(max(1, count_images(x)) for _, t, x in entries if t == "NOCAPTION")
    galleries = sum(x.count("GALLERY") + 1 for _, t, x in entries if t == "GALLERY")
    slip_arts = set(kinds.get("LLM pass-1 slips", []))
    scans = tag_arts["SCAN"]
    restored = tag_arts["RESTORED"]
    open_ = Counter(t for _, t, _ in entries if t in OPEN)
    busiest = max(articles.items(), key=lambda kv: len(kv[1]))
    cap_arts = tag_arts["CAPTION"]
    clean = [a for a, es in articles.items() if not es]

    out += ["### Insights", ""]
    out.append(f"- **Captions**: {cap_imgs} images got a new or corrected caption, in "
               f"{len(cap_arts)} of {n_art} articles ({pct(len(cap_arts), n_art)}); "
               f"{nocap_imgs} images have no caption of their own in the book; "
               f"{galleries} galleries built.")
    out.append(f"- **LLM pass-1 slips** (changed years or names, modernised spelling, "
               f"inserted words, invented headings) in {len(slip_arts)} articles "
               f"({pct(len(slip_arts), n_art)}) — the formatted text is not reliable "
               f"without the OCR cross-check.")
    out.append(f"- **Scan consulted** in {len(scans)} articles ({pct(len(scans), n_art)}); "
               f"**text restored from Transkribus** (dropped by Surya) in "
               f"{len(restored)} ({pct(len(restored), n_art)}).")
    if open_:
        out.append("- **Open for a human**: " + ", ".join(
            f"{n}× `{t}`" for t, n in open_.most_common()) + ".")
    out.append(f"- Most entries: *{busiest[0]}* ({len(busiest[1])}).")
    if clean:
        out.append(f"- No entry at all: {len(clean)} articles ({pct(len(clean), n_art)}).")
    out += ["", END]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", type=Path)
    ap.add_argument("--apply", action="store_true", help="write the block into the report")
    ap.add_argument("--merge-parts", type=Path, metavar="DIR",
                    help="first append the per-article report parts written by parallel "
                         "agents (DIR/*.md, sorted by file name) and delete them "
                         "(only with --apply)")
    args = ap.parse_args()

    text = args.report.read_text(encoding="utf-8") if args.report.exists() else ""
    body = re.sub(re.escape(START) + r".*?" + re.escape(END), "", text, flags=re.S)
    body = re.sub(r"\n{3,}", "\n\n", body).rstrip("\n")
    parts = sorted(args.merge_parts.glob("*.md")) if args.merge_parts else []
    known = set(parse(body))
    merged = []
    for part in parts:
        chunk = part.read_text(encoding="utf-8").strip()
        new = [a for a in parse(chunk) if a not in known]
        if not new:
            print(f"[SKIP] {part.name}: sections already in the report")
            continue
        body += "\n\n" + chunk
        known.update(new)
        merged.append(part)
        print(f"[MERGE] {part.name}")
    block = build(parse(body))
    if not args.apply:
        print(block)
        return
    args.report.write_text(body + "\n\n" + block + "\n", encoding="utf-8")
    for part in merged:  # skipped duplicates stay for a look
        part.unlink()
    print(f"[STATS] {args.report}")


if __name__ == "__main__":
    main()
