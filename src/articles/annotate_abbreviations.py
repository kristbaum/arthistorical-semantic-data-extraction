"""Wrap handbook abbreviations in formatted articles with the {{abbr}} template.

The "Zur Benutzung" handbook (``data/meta/Zur_Benutzung.wiki``) defines four
tables of abbreviations used throughout the corpus:

    general        "Allgemeine Abkürzungen"            Abb., Anm., Jh., BHStA …
    bibliographic  "Bibliographische Abkürzungen"      CBD, LCI, PL, PG, RDK …
    biblical       "Abkürzungen der biblischen Schriften"  Gen, Ex, Mt, Io …
    image          "Editions- und Zitierungsweise"     EB, ED, K, M, S, W, Z …

This script scans every formatted article and wraps each occurrence of a listed
abbreviation with the MediaWiki template ``{{abbr|CODE|Expansion}}``, which
renders to ``<abbr title="Expansion">CODE</abbr>`` on-wiki. MediaWiki markup is
used (rather than raw HTML) to stay consistent with the rest of the pipeline.

Safety:
  * Default mode is a dry-run; pass --apply to write changes to disk.
  * The {{Artikel}} infobox, HTML comments, headings, [[links]]/[[File:…]] and
    existing templates (incl. already-inserted {{abbr}}) are never touched, so
    the pass is idempotent.
  * Matching is case-sensitive and token-bounded ("S." ≠ "St.", "Bd" ≠ "Bde").
  * The end-of-run summary lists per-abbreviation hit counts so over-eager
    single/two-letter codes can be pruned with --exclude or --groups.

Usage:
    python -m src.articles.annotate_abbreviations [--apply] [--band Band01]
        [--groups general,bibliographic,biblical,image]
        [--exclude S,W,Io] [--first-only] [--verbose]
"""

import argparse
import re
from collections import Counter

from .helpers import REPO_ROOT, iter_formatted_articles, parse_article_file

ABBR_SOURCE = REPO_ROOT / "data" / "meta" / "Zur_Benutzung.wiki"

ALL_GROUPS = ("general", "bibliographic", "biblical", "image")

# Heading substring → group. A section's group stays in effect (through any
# === subheadings ===) until the next matching heading.
_SECTION_GROUPS = (
    ("Editions- und Zitierungsweise", "image"),
    ("Allgemeine Abkürzungen", "general"),
    ("Abkürzungen der biblischen Schriften", "biblical"),
    ("Bibliographische Abkürzungen", "bibliographic"),
)

# When the same code appears in several tables (e.g. "S" = Süden in general and
# = Seitenschiff in image), the earlier group in this order wins.
_GROUP_PRIORITY = ("general", "bibliographic", "biblical", "image")

_HEADING_RE = re.compile(r"^\s*=+\s*(.*?)\s*=+\s*$")

# Regions inside the article body that must never be annotated.
_PROTECTED_RES = (
    re.compile(r"<!--.*?-->", re.DOTALL),        # HTML comments
    re.compile(r"\{\{.*?\}\}", re.DOTALL),       # templates (incl. {{abbr}}, {{ZITAT}})
    re.compile(r"\[\[.*?\]\]", re.DOTALL),       # wikilinks and [[File:…]]
    re.compile(r"^=+.*$", re.MULTILINE),         # heading lines
)

_pattern_cache: dict[str, re.Pattern] = {}


# ---------------------------------------------------------------------------
# Loading the abbreviation table
# ---------------------------------------------------------------------------


def _sanitize_expansion(text: str) -> str:
    """Collapse whitespace and neutralise characters that break {{ }} params."""
    text = re.sub(r"\s+", " ", text).strip().rstrip(",").strip()
    return text.replace("|", "&#124;").replace("=", "&#61;")


def _split_abbr_cell(cell: str) -> list[str]:
    """A table cell may hold several comma-separated forms ("Bd, Bde")."""
    return [p.strip() for p in cell.split(",") if p.strip()]


def load_abbreviations(groups: set[str]) -> dict[str, tuple[str, str]]:
    """Parse the handbook, returning ``code -> (expansion, group)``.

    Only rows in the requested ``groups`` are kept; codes shared across tables
    are resolved by ``_GROUP_PRIORITY``.
    """
    text = ABBR_SOURCE.read_text(encoding="utf-8")
    per_group: dict[str, dict[str, str]] = {g: {} for g in ALL_GROUPS}
    current: str | None = None

    for line in text.splitlines():
        stripped = line.strip()

        heading = _HEADING_RE.match(stripped)
        if heading:
            title = heading.group(1)
            for substring, group in _SECTION_GROUPS:
                if substring in title:
                    current = group
                    break
            continue

        if current is None or not stripped.startswith("|"):
            continue
        if stripped.startswith(("|-", "|}", "{|")):
            continue

        cells = [c.strip() for c in stripped[1:].split("||")]
        if len(cells) < 2 or not cells[0]:
            continue

        if current == "biblical":
            expansion = " – ".join(c for c in cells[1:3] if c)
        else:
            expansion = cells[1]
        expansion = _sanitize_expansion(expansion)
        if not expansion:
            continue

        for code in _split_abbr_cell(cells[0]):
            per_group[current].setdefault(code, expansion)

    result: dict[str, tuple[str, str]] = {}
    for group in _GROUP_PRIORITY:
        if group not in groups:
            continue
        for code, expansion in per_group[group].items():
            result.setdefault(code, (expansion, group))
    return result


def _abbr_pattern(code: str) -> re.Pattern:
    """Token-bounded, case-sensitive matcher tolerant of internal spacing.

    "z. Z." matches both "z. Z." and "z.Z."; a trailing "." is its own right
    boundary ("S." may precede a digit as in "S.500"), otherwise a word boundary
    is required ("Bd" must not match inside "Bde").
    """
    pat = _pattern_cache.get(code)
    if pat is None:
        core = r"[ \t]*".join(re.escape(tok) for tok in code.split())
        trail = "" if code.endswith(".") else r"(?!\w)"
        pat = re.compile(r"(?<!\w)" + core + trail)
        _pattern_cache[code] = pat
    return pat


# ---------------------------------------------------------------------------
# Annotating one article body
# ---------------------------------------------------------------------------


def _protected_spans(body: str) -> list[tuple[int, int]]:
    spans = [
        (m.start(), m.end())
        for regex in _PROTECTED_RES
        for m in regex.finditer(body)
    ]
    spans.sort()
    return spans


def _intersects(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < s_end and s_start < end for s_start, s_end in spans)


def annotate_body(
    body: str,
    abbr_map: dict[str, tuple[str, str]],
    *,
    excluded: set[str],
    first_only: bool,
) -> tuple[str, Counter]:
    """Return (annotated_body, per-code hit Counter)."""
    protected = _protected_spans(body)

    # (start, end, code, expansion, matched_text)
    candidates: list[tuple[int, int, str, str, str]] = []
    for code, (expansion, _group) in abbr_map.items():
        if code in excluded:
            continue
        for m in _abbr_pattern(code).finditer(body):
            if _intersects(m.start(), m.end(), protected):
                continue
            candidates.append((m.start(), m.end(), code, expansion, m.group(0)))

    # Longest match wins on overlap; earliest position wins otherwise.
    candidates.sort(key=lambda c: (c[0], -(c[1] - c[0])))

    accepted: list[tuple[int, int, str, str, str]] = []
    last_end = 0
    seen: set[str] = set()
    for start, end, code, expansion, matched in candidates:
        if start < last_end:
            continue
        if first_only and code in seen:
            continue
        accepted.append((start, end, code, expansion, matched))
        seen.add(code)
        last_end = end

    counts: Counter = Counter()
    parts: list[str] = []
    prev = 0
    for start, end, code, expansion, matched in accepted:
        parts.append(body[prev:start])
        parts.append(f"{{{{abbr|{matched}|{expansion}}}}}")
        prev = end
        counts[code] += 1
    parts.append(body[prev:])
    return "".join(parts), counts


def _split_head_body(text: str) -> tuple[str, str]:
    """Return (head, body): head is the {{Artikel}} infobox (+ any preamble)."""
    template_block, _fields, _body = parse_article_file(text)
    if template_block and template_block in text:
        split_at = text.index(template_block) + len(template_block)
        return text[:split_at], text[split_at:]
    return "", text


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def run(
    abbr_map: dict[str, tuple[str, str]],
    *,
    band: str | None,
    apply: bool,
    excluded: set[str],
    first_only: bool,
    verbose: bool,
) -> tuple[int, int, Counter]:
    total_hits = 0
    changed_files = 0
    totals: Counter = Counter()

    for path in iter_formatted_articles(band):
        text = path.read_text(encoding="utf-8")
        head, body = _split_head_body(text)
        new_body, counts = annotate_body(
            body, abbr_map, excluded=excluded, first_only=first_only
        )
        n = sum(counts.values())
        if n == 0:
            continue

        changed_files += 1
        total_hits += n
        totals.update(counts)

        verb = "WRAP" if apply else "WOULD WRAP"
        print(f"[{verb}] {path.relative_to(REPO_ROOT)}: {n} occurrence(s)")
        if verbose:
            for code, c in counts.most_common():
                print(f"    {code} ×{c} → {abbr_map[code][0]}")

        if apply:
            path.write_text(head + new_body, encoding="utf-8")

    return total_hits, changed_files, totals


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--band", metavar="BAND", help="Only this band, e.g. Band01")
    parser.add_argument(
        "--apply", action="store_true",
        help="Write changes to disk (default: dry-run, only report)",
    )
    parser.add_argument(
        "--groups", default=",".join(ALL_GROUPS),
        help=f"Comma-separated groups to wrap (default: all). Choices: {', '.join(ALL_GROUPS)}",
    )
    parser.add_argument(
        "--exclude", default="",
        help="Comma-separated codes to skip, e.g. 'S,W,Io' (case-sensitive)",
    )
    parser.add_argument(
        "--first-only", action="store_true",
        help="Wrap only the first occurrence of each code per article",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    groups = {g.strip() for g in args.groups.split(",") if g.strip()}
    unknown = groups - set(ALL_GROUPS)
    if unknown:
        parser.error(f"unknown group(s): {', '.join(sorted(unknown))}")
    excluded = {c.strip() for c in args.exclude.split(",") if c.strip()}

    abbr_map = load_abbreviations(groups)
    print(
        f"Loaded {len(abbr_map)} abbreviation(s) from "
        f"{ABBR_SOURCE.relative_to(REPO_ROOT)} "
        f"(groups: {', '.join(sorted(groups))})\n"
    )

    total_hits, changed_files, totals = run(
        abbr_map,
        band=args.band,
        apply=args.apply,
        excluded=excluded,
        first_only=args.first_only,
        verbose=args.verbose,
    )

    mode = "Wrapped" if args.apply else "Would wrap"
    print(f"\n{mode} {total_hits} occurrence(s) across {changed_files} article(s).")

    if totals:
        print("\nPer-code totals (most frequent first — prune noise with --exclude):")
        for code, count in totals.most_common():
            group = abbr_map[code][1]
            flag = "  ⚠ ambiguous" if len(code.replace(".", "")) <= 2 else ""
            print(f"  {count:6d}  {code:<16} [{group}]{flag}")


if __name__ == "__main__":
    main()
