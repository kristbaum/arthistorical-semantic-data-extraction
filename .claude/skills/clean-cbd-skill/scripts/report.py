#!/usr/bin/env python3
"""Per-article cleaning reports and the global summary built from them.

Every cleaned article has its own report part
`{target}/_report_parts/{Band}/{Lemma}.md`:

    ## Band01 / Kienberg, Kapelle St. Michael
    <!-- started: 2026-12-02T10:04:11+01:00 -->
    - LAYOUT p014: …
    - SCAN p014: …
    <!-- done: 2026-12-02T10:17:52+01:00 -->

`start` writes the heading and the start stamp before the article is touched,
the agent appends its `- TAG …` entries, and `done` adds the closing stamp once
every check has passed. An article whose `.wiki` exists in the target without
a `done` stamp was interrupted (agent crash, session limit) and is cleaned
again from the source; `status` lists these.

`build` writes `{target}/_cleaning_report.md`: run status, the entries a human
must act on (re-crops, unresolved readings, template/lemma fixes) with links
to their parts, and the statistics over all parts. It is generated — never
edit it by hand.

    S=.claude/skills/clean-cbd-skill/scripts
    uv run python $S/report.py start  data/cleaned "data/formatted/Band01/Aich, ….wiki"
    uv run python $S/report.py done   data/cleaned "data/formatted/Band01/Aich, ….wiki"
    uv run python $S/report.py status data/cleaned [--band Band01]
    uv run python $S/report.py build  data/cleaned            # print
    uv run python $S/report.py build  data/cleaned --apply    # write
    # one-time: cut an old single-file report into parts
    uv run python $S/report.py split  data/cleaned --apply
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

PARTS = "_report_parts"
REPORT = "_cleaning_report.md"

SECTION_RE = re.compile(r"^## (?P<band>Band\S+|Index\S*) / (?P<lemma>.+?)\s*$")
ENTRY_RE = re.compile(r"^- (?P<tag>[A-Z][A-Z-]+)\b:?\s*(?P<text>.*)$")
STARTED_RE = re.compile(r"<!-- started: (\S+?) -->")
DONE_RE = re.compile(r"<!-- done: (\S+?)(?: \(([^)]*)\))? -->")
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
    "TODO": "**needs a fix outside the text**",
    "MOVED": "text/images moved to or from a neighbour",
    "RECROPPED": "bad crop re-cut from the scan (BADCROP fixed)",
    "ADDED": "missing image cut from the scan (MISSING fixed)",
}
OPEN_GROUPS = [
    ("Images to re-crop", ("MISSING", "BADCROP", "LOWMATCH")),
    ("Readings to review", ("UNSURE", "FOREIGN")),
    ("Template, lemma or source data to fix", ("TODO",)),
]
OPEN = {t for _, tags in OPEN_GROUPS for t in tags}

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
    "INSCRIPTION": "Inscriptions",
    "ENTITY": "Entity decisions",
    "UNSURE": "Unresolved",
    "TODO": "Template / source data",
    "MOVED": "Splitting leftovers",
    "RECROPPED": "Image crops fixed",
    "ADDED": "Image crops fixed",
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


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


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


def part_path(target: Path, band: str, lemma: str) -> Path:
    return target / PARTS / band / f"{lemma}.md"


def band_lemma(src: Path) -> tuple[str, str]:
    return src.parent.name, src.stem


def is_done(part: Path) -> bool:
    return part.exists() and bool(DONE_RE.search(part.read_text(encoding="utf-8")))


def iter_parts(target: Path, band: str | None = None):
    root = target / PARTS
    for d in sorted(p for p in root.iterdir() if p.is_dir()) if root.exists() else []:
        if band and d.name != band:
            continue
        yield from sorted(d.glob("*.md"))


# --------------------------------------------------------------------- start/done

def cmd_start(target: Path, src: Path, redo: bool) -> int:
    band, lemma = band_lemma(src)
    part = part_path(target, band, lemma)
    if is_done(part) and not redo:
        print(f"[DONE] {band} / {lemma} is already finished — pass --redo to clean it again")
        return 1
    # MOVED entries are written by move.py from the neighbour's run (a move
    # into this article before it was cleaned) — they survive a (re)start
    moved = []
    if part.exists():
        moved = [ln for ln in part.read_text(encoding="utf-8").splitlines()
                 if ln.startswith("- MOVED")]
        print(f"[RESTART] {part.relative_to(target)}: unfinished part from an earlier "
              f"run discarded" + (f" ({len(moved)} MOVED entries kept)" if moved else ""))
    # and moves recorded before this part existed (move.py skips a missing part)
    try:
        from move import entry_lines
        moved += [ln for ln in entry_lines(target, f"{band}/{lemma}") if ln not in moved]
    except Exception as e:  # noqa: BLE001 — a broken ledger must not block a start
        print(f"[WARN] MOVED entries from the ledger not restored: {e}")
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_text(f"## {band} / {lemma}\n<!-- started: {now()} -->\n"
                    + "".join(ln + "\n" for ln in moved), encoding="utf-8")
    print(f"[STARTED] {part}")
    return 0


def cmd_done(target: Path, src: Path) -> int:
    band, lemma = band_lemma(src)
    part = part_path(target, band, lemma)
    wiki = target / band / f"{lemma}.wiki"
    if not wiki.exists():
        print(f"[ERROR] {wiki} does not exist — nothing to mark done")
        return 1
    if not part.exists():
        print(f"[ERROR] {part} does not exist — run `report.py start` first")
        return 1
    text = DONE_RE.sub("", part.read_text(encoding="utf-8")).rstrip("\n")
    entries = parse(text).get(f"{band} / {lemma}", [])
    part.write_text(f"{text}\n<!-- done: {now()} -->\n", encoding="utf-8")
    print(f"[DONE] {band} / {lemma} — {len(entries)} report entries")
    return 0


def cmd_add(target: Path, src: Path, entries: list[str]) -> int:
    """Append report entries to a part — before the done stamp if the article
    is already done (a late fix, a hint from another agent), so the stamp
    stays the last line."""
    band, lemma = band_lemma(src)
    part = part_path(target, band, lemma)
    if not part.exists():
        print(f"[ERROR] {part} does not exist — run `report.py start` first")
        return 1
    text = part.read_text(encoding="utf-8")
    lines = [e if e.startswith("- ") else f"- {e}" for e in entries if e.strip()]
    m = DONE_RE.search(text)
    if m:
        head = text[:m.start()].rstrip("\n")
        text = head + "\n" + "\n".join(lines) + "\n" + text[m.start():]
    else:
        text = text.rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    part.write_text(text, encoding="utf-8")
    print(f"[ADDED] {len(lines)} entr{'y' if len(lines) == 1 else 'ies'} to {band} / {lemma}")
    return 0


# ------------------------------------------------------------------------- status

def article_status(target: Path, band: str | None = None):
    """Yield (state, band, lemma, detail) for every article that is not cleanly done.

    States: INCOMPLETE (wiki written, no done stamp), STARTED (part only, no wiki),
    ORPHAN (done stamp but the wiki is gone).
    """
    seen = set()
    for part in iter_parts(target, band):
        b, lemma = part.parent.name, part.stem
        seen.add((b, lemma))
        text = part.read_text(encoding="utf-8")
        wiki = (target / b / f"{lemma}.wiki").exists()
        started = STARTED_RE.search(text)
        since = f"started {started[1]}" if started else "no start stamp"
        if DONE_RE.search(text):
            if not wiki:
                yield "ORPHAN", b, lemma, "done stamp but no .wiki in the target"
        elif wiki:
            yield "INCOMPLETE", b, lemma, f"{since}, never marked done"
        else:
            yield "STARTED", b, lemma, f"{since}, no .wiki written"
    bands = [band] if band else sorted(
        d.name for d in target.iterdir()
        if d.is_dir() and not d.name.startswith(("_", ".")))
    for b in bands:
        for wiki in sorted((target / b).glob("*.wiki")):
            if (b, wiki.stem) not in seen:
                yield "INCOMPLETE", b, wiki.stem, "no report part at all"


def pending_moves(target: Path, band: str | None = None):
    """(state, band, lemma, detail) for moves (move.py) not finished."""
    from move import load, update
    for m in update(target, load(target)):
        for key, half, todo in ((m["from"], "removed", "remove the block moved to "),
                                (m["to"], "placed", "insert the block moved from ")):
            b, lemma = key.split("/", 1)
            other = m["to"] if half == "removed" else m["from"]
            if not m[half] and (not band or b == band):
                yield "MOVE", b, lemma, todo + other.split("/", 1)[1] + " (move.py list)"


def cmd_status(target: Path, band: str | None) -> int:
    problems = list(article_status(target, band)) + list(pending_moves(target, band))
    done = sum(1 for p in iter_parts(target, band) if is_done(p))
    for state, b, lemma, detail in problems:
        print(f"[{state}] {b} / {lemma}: {detail}")
    print(f"{done} done, {len(problems)} not finished")
    return 1 if problems else 0


# -------------------------------------------------------------------------- build

def pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f} %" if total else "–"


def stats(articles) -> list[str]:
    n_art = len(articles)
    entries = [(a, t, x) for a, es in articles.items() for t, x in es]
    n_ent = len(entries)
    out = ["## Statistics", ""]
    if not n_art:
        return out + ["No articles yet."]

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
    fixed = tags["RECROPPED"] + tags["ADDED"]
    still = tags["BADCROP"] + tags["MISSING"]
    if fixed or still:
        out.append(f"- **Crops**: {tags['RECROPPED']} bad crops re-cut and {tags['ADDED']} missing "
                   f"images added from the scan; {still} still open "
                   f"({pct(fixed, fixed + still)} fixed).")
    out.append(f"- Most entries: *{busiest[0]}* ({len(busiest[1])}).")
    if clean:
        out.append(f"- No entry at all: {len(clean)} articles ({pct(len(clean), n_art)}).")
    return out


def link(target: Path, part: Path, label: str) -> str:
    return f"[{label}](<{part.relative_to(target).as_posix()}>)"


def build(target: Path) -> str:
    articles: dict[str, list[tuple[str, str]]] = {}
    paths: dict[str, Path] = {}
    for part in iter_parts(target):
        if not is_done(part):  # unfinished runs do not count yet
            continue
        for key, entries in parse(part.read_text(encoding="utf-8")).items():
            articles[key] = entries
            paths[key] = part

    problems = list(article_status(target)) + list(pending_moves(target))
    out = [f"# Cleaning report — {target.resolve().name}", "",
           f"Generated by `report.py build` from the per-article reports in "
           f"`{PARTS}/{{Band}}/{{Lemma}}.md` — do not edit by hand. "
           f"Every finding is in the article's part; this page repeats only "
           f"what a human must act on.", "",
           "## Status", "",
           f"**{len(articles)} articles done**, **{len(problems)} not finished**.", ""]
    for state, b, lemma, detail in problems:
        out.append(f"- `{state}` {b} / {lemma}: {detail}")
    if problems:
        out += ["", "Not finished articles are cleaned again from the source on the next run.", ""]

    out += ["## Open for a human", ""]
    any_open = False
    for title, tags in OPEN_GROUPS:
        rows = [(a, t, x) for a, es in articles.items() for t, x in es if t in tags]
        if not rows:
            continue
        any_open = True
        out += [f"### {title} ({len(rows)})", ""]
        by_article: dict[str, list[str]] = defaultdict(list)
        for a, t, x in rows:
            by_article[a].append(f"  - `{t}` {x}")
        for a, items in by_article.items():
            out += [f"- {link(target, paths[a], a)}", *items]
        out.append("")
    # crops cut by recrop.py that still have to go to the wiki
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from recrop import load as load_recrops
    todo = [e for e in load_recrops() if not e.get("uploaded")]
    if todo:
        any_open = True
        out += [f"### Re-cut images to upload ({len(todo)})", "",
                "`python -m src.mediawiki.upload_images --recrops` "
                "(dry run first with `--dry-run`).", ""]
        for e in todo:
            what = "new version of" if e["mode"] == "replace" else "new file"
            out.append(f"- {what} `{e['file']}` ({e['article']})")
        out.append("")
    if not any_open:
        out += ["Nothing open.", ""]

    out += stats(articles)
    return "\n".join(out).rstrip("\n") + "\n"


def cmd_build(target: Path, apply: bool) -> int:
    text = build(target)
    if not apply:
        print(text)
        return 0
    (target / REPORT).write_text(text, encoding="utf-8")
    print(f"[REPORT] {target / REPORT}")
    return 0


# -------------------------------------------------------------------------- split

def cmd_split(target: Path, apply: bool) -> int:
    """Cut the old single-file report (and flat parts) into band/lemma parts.

    Articles that already have a .wiki get a done stamp from the file's mtime,
    marked `(migrated)`.
    """
    sources = [target / REPORT] + sorted((target / PARTS).glob("*.md"))
    sections: dict[tuple[str, str], list[str]] = {}
    for src in sources:
        if not src.exists():
            continue
        text = re.sub(r"<!-- stats:start -->.*?<!-- stats:end -->", "",
                      src.read_text(encoding="utf-8"), flags=re.S)
        current = None
        for line in text.splitlines():
            m = SECTION_RE.match(line)
            if m:
                current = (m["band"], m["lemma"])
                if current in sections:
                    print(f"[WARN] duplicate section {current[0]} / {current[1]} in {src.name}")
                sections.setdefault(current, [line])
                continue
            if line.startswith("# ") or not current:
                continue
            sections[current].append(line)
    for (band, lemma), lines in sections.items():
        part = part_path(target, band, lemma)
        wiki = target / band / f"{lemma}.wiki"
        body = "\n".join(lines).strip("\n")
        if wiki.exists():
            stamp = datetime.fromtimestamp(wiki.stat().st_mtime).astimezone()
            body += f"\n<!-- done: {stamp.isoformat(timespec='seconds')} (migrated) -->"
        else:
            print(f"[WARN] {band} / {lemma}: no .wiki in the target, left without done stamp")
        state = "EXISTS" if part.exists() else "WRITE"
        print(f"[{state}] {part.relative_to(target)} ({len(parse(body).get(f'{band} / {lemma}', []))} entries)")
        if apply and not part.exists():
            part.parent.mkdir(parents=True, exist_ok=True)
            part.write_text(body + "\n", encoding="utf-8")
    if apply:
        for flat in sorted((target / PARTS).glob("*.md")):
            band_parts = list((target / PARTS).glob(f"*/{flat.name}"))
            if band_parts:
                flat.unlink()
        cmd_build(target, apply=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("start", "done"):
        p = sub.add_parser(name)
        p.add_argument("target", type=Path)
        p.add_argument("src", type=Path, help="data/formatted/{Band}/{Lemma}.wiki")
        if name == "start":
            p.add_argument("--redo", action="store_true")
    p = sub.add_parser("add", help="append entries (before the done stamp, if any)")
    p.add_argument("target", type=Path)
    p.add_argument("src", type=Path, help="data/formatted/{Band}/{Lemma}.wiki")
    p.add_argument("entries", nargs="+", help="»TAG pNNN: …« — one argument per entry")
    p = sub.add_parser("status")
    p.add_argument("target", type=Path)
    p.add_argument("--band")
    for name in ("build", "split"):
        p = sub.add_parser(name)
        p.add_argument("target", type=Path)
        p.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if args.cmd == "start":
        return cmd_start(args.target, args.src, args.redo)
    if args.cmd == "done":
        return cmd_done(args.target, args.src)
    if args.cmd == "add":
        return cmd_add(args.target, args.src, args.entries)
    if args.cmd == "status":
        return cmd_status(args.target, args.band)
    if args.cmd == "build":
        return cmd_build(args.target, args.apply)
    return cmd_split(args.target, args.apply)


if __name__ == "__main__":
    sys.exit(main())
