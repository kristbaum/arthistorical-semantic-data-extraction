#!/usr/bin/env python3
"""Move text or images between neighbouring articles (FOREIGN content).

Splitting the book into articles sometimes put a paragraph, a bibliography or
photos into the neighbour article (Hohenfurch starts with the Literatur of
Haunshofen; the photos B₁/B₂ of Hohenpeißenberg sit in Iffeldorf). A move is
recorded in `{target}/_moves.jsonl`, so that

  - check_preservation.py expects the block to be missing from the article it
    left and present in the article it went to (no false »words lost« /
    »images lost« / »images added«),
  - prepare.py shows an article its pending moves,
  - report.py status / build list moves that are not finished.

A move has two halves, each done when the files say so:
  removed  the block is no longer in the cleaned FROM article
  placed   the block (its images, most of its words) is in the cleaned TO article

    S=.claude/skills/clean-cbd-skill/scripts
    # BLOCK = the exact lines as they stand in the FROM article (cleaned file if
    # it exists, else data/formatted); a block file holds them verbatim
    uv run python $S/move.py add  data/cleaned "$SRC_FROM" "$SRC_TO" block.txt \\
        --note "Literatur of Haunshofen (its section is empty)"
    #  -> removes the block from the cleaned FROM file if that exists (exactly
    #     once), else the removal is pending until FROM is cleaned
    # then insert the block into TO by an ordinary edit (apply_edits.py on the
    # cleaned TO file, or as part of cleaning TO), and
    uv run python $S/move.py check data/cleaned          # updates both halves
    uv run python $S/move.py list  data/cleaned [--article "$SRC"]
    uv run python $S/move.py remove data/cleaned N   # undo a wrong move [N]

`add` writes a `MOVED` entry into the report part of both articles.
"""

from __future__ import annotations

import argparse
import fcntl
import json
from contextlib import contextmanager
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

LEDGER = "_moves.jsonl"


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
_FILE_RE = re.compile(r"(?:\[\[|^[ \t]*)(?:File|Datei):([^|\]\n]+)", re.M)
_WORD_RE = re.compile(r"[^\W\d_]{3,}")
_WORD_DIGIT_RE = re.compile(r"[^\W\d_]{3,}|\d+")


def key_of(src: Path) -> str:
    """data/formatted/Band01/Lemma.wiki -> »Band01/Lemma«."""
    return f"{src.parent.name}/{src.stem}"


def load(target: Path) -> list[dict]:
    path = target / LEDGER
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def save(target: Path, moves: list[dict]) -> None:
    (target / LEDGER).write_text(
        "".join(json.dumps(m, ensure_ascii=False) + "\n" for m in moves), encoding="utf-8")


def files_of(text: str) -> list[str]:
    return [f.strip() for f in _FILE_RE.findall(text)]


def _plain(text: str) -> str:
    # import lazily: check_preservation imports this module too
    from check_preservation import _strip_markup
    return _strip_markup(text)


def words_of(text: str, digits: bool = False) -> list[str]:
    rx = _WORD_DIGIT_RE if digits else _WORD_RE
    return [w.lower() for w in rx.findall(_plain(text))]


def _grams(words: list[str], n: int = 4) -> set[tuple]:
    return {tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def _image_only(block: str) -> bool:
    """A block of only [[File:…]] lines: placed once its images are there —
    their captions are corrected on placing (Thalham → Tegernsee)."""
    return bool(files_of(block)) and not re.sub(
        r"(?m)^\s*\[\[(?:File|Datei):[^\n]*\]\]\s*$", "", block).strip()


def contains(body: str, block: str, digits: bool = False) -> float:
    """Share of the block found in body: images all present, and the share of
    the block's word 4-grams that occur in the body (1.0 for an image-only block).
    `digits` counts numbers as words too: the removal check, so an article that
    cites the same book itself (München-Lehel St. Anna: Bushart/Rupprecht 1986,
    S. 295–98 beside the moved 1987, S. 299) does not keep the move pending."""
    if any(f not in files_of(body) for f in files_of(block)):
        return 0.0
    if _image_only(block):
        return 1.0
    bw = words_of(block, digits)
    if len(bw) < 4:
        return 1.0 if not bw or all(w in words_of(body, digits) for w in bw) else 0.0
    g = _grams(bw)
    return len(g & _grams(words_of(body, digits))) / len(g)



def bag_contains(body: str, block: str) -> float:
    """Share of the block's words (with counts) found in body — tolerant of a
    block that was re-formatted when placed (bibliography split into bullets).
    Only used for »placed«; images must all be present."""
    if any(f not in files_of(body) for f in files_of(block)):
        return 0.0
    if _image_only(block):
        return 1.0
    bw = Counter(words_of(block))
    if not bw:
        return 1.0
    return sum((bw & Counter(words_of(body))).values()) / sum(bw.values())


def cleaned(target: Path, key: str) -> Path:
    return target / f"{key}.wiki"


def update(target: Path, moves: list[dict]) -> list[dict]:
    """Recompute both halves of every move from the files."""
    for m in moves:
        src, dst = cleaned(target, m["from"]), cleaned(target, m["to"])
        if src.exists():
            m["removed"] = contains(src.read_text(encoding="utf-8"), m["block"], digits=True) < 0.8
        if dst.exists():
            body = dst.read_text(encoding="utf-8")
            m["placed"] = (contains(body, m["block"]) >= 0.8
                           or bag_contains(body, m["block"]) >= 0.9)
    return moves


def adjustments(target: Path, key: str) -> tuple[str, str]:
    """(text that left the article, text that came in) — for check_preservation.

    The halves are recomputed from the files (not saved), so a move counts as
    soon as it happened, without a `move.py check` run first."""
    out, inc = [], []
    for m in update(target, load(target)):
        if m["from"] == key and m.get("removed"):
            out.append(m["block"])
        if m["to"] == key and m.get("placed"):
            inc.append(m["block"])
    return "\n".join(out), "\n".join(inc)


def _report_entry(target: Path, key: str, line: str) -> None:
    band, lemma = key.split("/", 1)
    part = target / "_report_parts" / band / f"{lemma}.md"
    if not part.exists():
        return  # the article's own run will report it (prepare shows the move)
    text = part.read_text(encoding="utf-8")
    done = re.search(r"\n<!-- done: [^>]*-->\s*$", text)
    if done:  # keep the done stamp last
        text = text[:done.start()] + "\n" + line + text[done.start():]
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    part.write_text(text, encoding="utf-8")


def cmd_add(target: Path, src_from: Path, src_to: Path, block_file: Path, note: str) -> int:
    block = block_file.read_text(encoding="utf-8").strip("\n")
    k_from, k_to = key_of(src_from), key_of(src_to)
    moves = load(target)
    if any(m["from"] == k_from and m["to"] == k_to and m["block"] == block for m in moves):
        print("[EXISTS] this move is already recorded")
        return 0
    dst_from = cleaned(target, k_from)
    where = dst_from if dst_from.exists() else src_from
    if where.read_text(encoding="utf-8").count(block) != 1:
        print(f"[ERROR] the block must occur exactly once in {where} "
              f"(found {where.read_text(encoding='utf-8').count(block)}×) — copy it verbatim")
        return 1
    if dst_from.exists():
        text = dst_from.read_text(encoding="utf-8")
        text = re.sub(r"\n{3,}", "\n\n", text.replace(block, "", 1))
        dst_from.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
        print(f"[REMOVED] from {dst_from}")
    else:
        print(f"[PENDING] {k_from} is not cleaned yet — remove the block while cleaning it")
    m = {"from": k_from, "to": k_to, "block": block, "files": files_of(block),
         "note": note, "time": datetime.now().astimezone().isoformat(timespec="seconds"),
         "removed": False, "placed": False}
    moves.append(m)
    save(target, update(target, moves))
    _report_entry(target, k_from, entry_line(m, k_from))
    _report_entry(target, k_to, entry_line(m, k_to))
    print(f"[MOVE] {k_from} → {k_to}: {_what(m)}; now insert it into the TO article, "
          f"then run `move.py check`")
    return 0


def _what(m: dict) -> str:
    words = words_of(m["block"])
    return (f"{len(m['files'])} image(s)" if m["files"] else "") + \
           (" + " if m["files"] and words else "") + \
           (f"{len(words)} words" if words else "")


def entry_line(m: dict, key: str) -> str:
    """The MOVED report line of move `m` as seen from article `key`."""
    first = re.sub(r"\s+", " ", _plain(m["block"])).strip()[:60]
    arrow, other = ("→", m["to"]) if key == m["from"] else ("←", m["from"])
    return f"- MOVED {arrow} {other.split('/', 1)[1]}: {_what(m)} »{first}…« — {m['note']}"


def entry_lines(target: Path, key: str) -> list[str]:
    """MOVED lines for every recorded move into or out of article `key`
    (report.py start re-adds them: a move recorded before the article's
    report part existed would otherwise have no entry)."""
    return [entry_line(m, key) for m in load(target) if key in (m["from"], m["to"])]


def cmd_remove(target: Path, idx: int) -> int:
    """Drop a wrongly recorded move from the ledger and its MOVED lines from
    both report parts. Text already taken out of a cleaned FROM file is not
    put back — restore it by hand (the block is printed)."""
    moves = load(target)
    if not 0 <= idx < len(moves):
        print(f"[ERROR] no move [{idx}] (0–{len(moves) - 1}; see `move.py list`)")
        return 1
    m = moves.pop(idx)
    for key in (m["from"], m["to"]):
        band, lemma = key.split("/", 1)
        part = target / "_report_parts" / band / f"{lemma}.md"
        if part.exists():
            line = entry_line(m, key)
            text = part.read_text(encoding="utf-8")
            if line + "\n" in text:
                part.write_text(text.replace(line + "\n", "", 1), encoding="utf-8")
    save(target, moves)
    print(f"[REMOVED MOVE] [{idx}] {m['from']} → {m['to']}  (later moves are renumbered)")
    if m["removed"]:
        print(f"  the block is gone from the cleaned {m['from']} — put it back by hand:\n    "
              + m["block"].replace("\n", "\n    "))
    if m["placed"]:
        print(f"  the block stands in the cleaned {m['to']} — remove it there if it does not belong")
    return 0


def cmd_check(target: Path) -> int:
    moves = update(target, load(target))
    save(target, moves)
    return cmd_list(target, None, moves)


def pending_for(target: Path, key: str) -> list[str]:
    """Lines prepare.py prints for an article."""
    lines = []
    for m in update(target, load(target)):
        first = re.sub(r"\s+", " ", m["block"])[:120]
        if m["from"] == key and not m["removed"]:
            lines.append(f"  MOVE-OUT  remove (→ {m['to']}): {first} …  [{m['note']}]")
        if m["to"] == key and not m["placed"]:
            lines.append(f"  MOVE-IN   insert (← {m['from']}): {first} …  [{m['note']}]"
                         f"\n            full block: `move.py list {target} --article …`")
    return lines


def cmd_list(target: Path, article: Path | None, moves: list[dict] | None = None) -> int:
    moves = moves if moves is not None else update(target, load(target))
    key = key_of(article) if article else None
    open_ = 0
    for i, m in enumerate(moves):
        if key and key not in (m["from"], m["to"]):
            continue
        state = ("done" if m["removed"] and m["placed"] else
                 "remove pending" if not m["removed"] and m["placed"] else
                 "place pending" if m["removed"] else "remove + place pending")
        open_ += state != "done"
        print(f"[{i}] {m['from']} → {m['to']}  ({state})  {m['note']}")
        if key or state != "done":
            print("    " + m["block"].replace("\n", "\n    "))
    if key:
        n = sum(key in (m["from"], m["to"]) for m in moves)
        print(f"{n} move(s) for {key}" + ("" if n else " — nothing to insert or remove"))
    print(f"{len(moves)} moves, {open_} not finished")
    return 1 if open_ else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("target", type=Path)
    p.add_argument("src_from", type=Path)
    p.add_argument("src_to", type=Path)
    p.add_argument("block", type=Path, help="file with the block, verbatim")
    p.add_argument("--note", default="")
    p = sub.add_parser("check")
    p.add_argument("target", type=Path)
    p = sub.add_parser("remove", help="undo a wrongly recorded move (its number in `list`)")
    p.add_argument("target", type=Path)
    p.add_argument("index", type=int)
    p = sub.add_parser("list")
    p.add_argument("target", type=Path)
    p.add_argument("--article", type=Path)
    args = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if args.cmd == "add":
        with locked(args.target / LEDGER):
            return cmd_add(args.target, args.src_from, args.src_to, args.block, args.note)
    if args.cmd == "remove":
        with locked(args.target / LEDGER):
            return cmd_remove(args.target, args.index)
    if args.cmd == "check":
        with locked(args.target / LEDGER):
            return cmd_check(args.target)
    return cmd_list(args.target, args.article)


if __name__ == "__main__":
    sys.exit(main())
