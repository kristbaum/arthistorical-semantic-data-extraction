#!/usr/bin/env python3
"""Write a cleaned article as the formatted original plus a list of edits.

Retyping a whole article costs as many output tokens as the article is long —
the largest part of the cleaning bill. Instead, copy the original and apply
exact replacements. The edits file holds blocks of

    <<<
    old text (exact, may span lines)
    ===
    new text
    >>>

Every `old` must occur exactly once in the current text (edits apply in
order, so a later edit sees the result of earlier ones); otherwise the script
stops and writes nothing. An edit whose `old` is gone but whose `new` text
already stands exactly once is skipped as already applied (printed SKIPPED).
The {{Artikel …}} template cannot be edited. An `old` of just `@@L97-105@@`
stands for lines 97–105 of SRC exactly as prepare.py numbers them (use it
only in the first edits, before earlier edits shift the text it names).

Usage:
    uv run python .claude/skills/clean-cbd-skill/scripts/apply_edits.py \\
        SRC.wiki TARGET.wiki EDITS.txt      # EDITS.txt may be - for stdin
"""

import re
import sys
from pathlib import Path

_BLOCK_RE = re.compile(r"^<<<\n(.*?)\n===\n(.*?)\n?>>>$", re.S | re.M)


def _closest(template: str, body: str, old: str) -> str:
    """Hint for an `old` that is not in the article: the article line most
    like its longest line (the diff shows Surya's reading, the article may
    already read »ZUFLUCHT« where the diff has »ZU - FLUCHT«)."""
    import difflib
    probe = max(old.split("\n"), key=len).strip()
    if not probe:
        return ""
    lines = body.split("\n")
    best, score = None, 0.0
    for no, line in enumerate(lines):
        if not line.strip():
            continue
        sm = difflib.SequenceMatcher(None, probe, line, autojunk=False)
        if sm.real_quick_ratio() < score:
            continue
        blk = sm.find_longest_match(0, len(probe), 0, len(line))
        # score the stretch of the line around the longest common block
        lo = max(0, blk.b - blk.a)
        cand = line[lo:lo + len(probe) + 10]
        r = difflib.SequenceMatcher(None, probe, cand, autojunk=False).ratio()
        if r > score:
            best, score = (no, cand), r
    if not best or score < 0.5:
        return ""
    lineno = template.count("\n") + best[0] + 1
    return f"\n      closest, file line {lineno} ({score:.0%}): {best[1][:110]!r}"


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    src, target, edits_arg = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    edits_text = sys.stdin.read() if edits_arg == "-" else Path(edits_arg).read_text(encoding="utf-8")
    text = src.read_text(encoding="utf-8")
    tpl_end = text.index("\n}}\n") + 4
    template, body = text[:tpl_end], text[tpl_end:]

    # »@@L97-105@@« as the whole old text = those lines of the source file as
    # listed by prepare.py (exact, trailing spaces included)
    src_lines = text.split("\n")

    def expand(old: str) -> str:
        m = re.fullmatch(r"@@L(\d+)(?:-(\d+))?@@", old.strip())
        if not m:
            return old
        a, b = int(m[1]), int(m[2] or m[1])
        return "\n".join(src_lines[a - 1:b])
    raw = _BLOCK_RE.findall(edits_text)
    edits = [(expand(o), n) for o, n in raw]
    # an @@L…@@ range is a position, not just text: when its text occurs more
    # than once (a repeated one-line paragraph), pin it with markers at its
    # own lines so it still matches exactly once
    pins = []
    for i, (o, _n) in enumerate(raw):
        m = re.fullmatch(r"@@L(\d+)(?:-(\d+))?@@", o.strip())
        if not m or body.count(edits[i][0]) <= 1:
            continue
        a = int(m[1])
        start = sum(len(ln) + 1 for ln in src_lines[:a - 1]) - tpl_end
        end = start + len(edits[i][0])
        if start >= 0 and body[start:end] == edits[i][0] and all(
                end <= s or start >= e for s, e, _ in pins):
            pins.append((start, end, i))
    for start, end, i in sorted(pins, reverse=True):
        mark = f"\x00E{i}\x00"
        body = body[:start] + mark + body[start:end] + mark + body[end:]
        edits[i] = (mark + edits[i][0] + mark, edits[i][1])
    if not edits:
        sys.exit("no <<< === >>> blocks found")
    errors, skipped, warnings = [], [], []
    # an overshot @@L…@@ range silently drops a paragraph: warn when a long
    # source line of the range keeps few of its words in the replacement
    for i, (o, n) in enumerate(raw, 1):
        m = re.fullmatch(r"@@L(\d+)(?:-(\d+))?@@", o.strip())
        if not m or not n.strip():
            continue  # an empty new is a deliberate deletion
        new_words = {w.casefold() for w in re.findall(r"\w{4,}", n)}
        for ln in range(int(m[1]), int(m[2] or m[1]) + 1):
            line = src_lines[ln - 1] if ln <= len(src_lines) else ""
            words = re.findall(r"\w{4,}", line)
            if len(line) >= 120 and len(words) >= 10:
                kept = sum(w.casefold() in new_words for w in words) / len(words)
                if kept < 0.3:
                    warnings.append(f"edit {i}: @@L{m[1]}-{m[2] or m[1]}@@ keeps only {kept:.0%} of "
                                    f"source line {ln} — range overshot? {line[:70]!r}")
    for i, (old, new) in enumerate(edits, 1):
        n = body.count(old)
        if n == 0:
            # raw OCR blocks often carry trailing spaces (»Wedel  «) that the
            # old text copied from the listing lacks: match without them
            # (finalize.py strips trailing whitespace anyway)
            trim = lambda s: re.sub(r"[ \t]+(?=\n|$)", "", s)  # noqa: E731
            if trim(body).count(trim(old)) == 1:
                body, old = trim(body), trim(old)
                n = 1
        # only a real replacement counts: new must not be part of old (a
        # deletion edit's remainder is found anywhere) and long enough to be
        # unambiguous
        if (n == 0 and len(new.strip()) >= 20 and body.count(new) == 1
                and new not in old and old not in new):
            # the text already reads as the edit wants it (an edit repeated
            # after a fix, a comma already in place): skip, don't fail
            skipped.append(f"edit {i}: already applied — {new[:60]!r}")
            continue
        if n != 1:
            errors.append(f"edit {i}: old text found {n}× — {old[:70]!r}"
                          + (_closest(template, body, old) if n == 0 else ""))
            continue
        if not new.strip() and re.fullmatch(r"@@L\d+(?:-\d+)?@@", raw[i - 1][0].strip()):
            # a deleted line range takes its blank-line gap with it, so the
            # text around it reads as one gap (later edits spanning it match)
            body = body.replace(old, "\x01")
            body = re.sub(r"(\n*)\x01(\n*)",
                          lambda m: "\n" * min(2, max(len(m[1]), len(m[2]))), body)
            continue
        body = body.replace(old, new)
    if errors:
        sys.exit("nothing written:\n  " + "\n  ".join(errors))
    if "\x00" in body:  # a pinned range whose edit failed to consume its markers
        body = re.sub(r"\x00E\d+\x00", "", body)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(template + body, encoding="utf-8")
    print(f"  [{len(edits) - len(skipped)} edits] {target}")
    for line in skipped:
        print(f"  SKIPPED {line}")
    for line in warnings:
        print(f"  WARN {line}")


if __name__ == "__main__":
    main()
