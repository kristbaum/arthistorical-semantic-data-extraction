"""Deterministic MediaWiki formatting rules applied in Python (not by the LLM).

These rules need no language judgment, so run_pass2 applies them in code after
the LLM step instead of asking the model to do them:
  - Remove spaces before punctuation (, . ; : ! ?)
  - Collapse runs of blank lines to a single one
  - Ensure exactly one blank line before and after each == heading ==
  - Strip leading/trailing blank lines

Can also be run standalone to reformat every article in the formatted folder
(the article template is left untouched; only the body is normalised):

    # dry-run over all bands
    python src/articles/postprocess.py

    # write changes for one band
    python src/articles/postprocess.py --band Band01 --apply
"""

import re
from pathlib import Path

# "!!" is the wikitable header-cell separator ("! Bereich !! Höhe"), not
# punctuation, so a "!" followed by another "!" is left alone.
_SPACE_BEFORE_PUNCT_RE = re.compile(r"[ \t]+([,.;:?]|!(?!!))")


def is_heading(line: str) -> bool:
    """True for a level-2 MediaWiki heading ("== Befund =="), not "=== Sub ==="."""
    s = line.strip()
    return s.startswith("== ") and s.endswith(" ==") and not s.startswith("=== ")


_LIT_HEADING_RE = re.compile(r"^==\s*(?:Quellen|Literatur)")
# a field letter as it is already written somewhere in the article: »A<sub>1</sub>«,
# an entry head »A1 Petrus« / »B<sub>1–4</sub> '''EVANGELISTEN'''«
_KNOWN_FIELD_RE = re.compile(r"(?<![\w'])([A-Z]{1,2})(?:<sub>|\d{1,2}(?:[-–]\d{1,2})?\s+(?:'''|[A-ZÄÖÜ]))")
_LINK_OR_TPL_RE = re.compile(r"\[\[(?:File|Datei):[^|\]]*|\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}")


def subscript_identifiers(text: str) -> str:
    """Field identifiers as subscripts (pass-2 rule 4): »A1« -> »A<sub>1</sub>«,
    »D1-4« / »(A1–3)« -> »D<sub>1–4</sub>«.

    Only letters the article itself uses as field identifiers (already
    subscripted somewhere, or opening an entry: »A1 Petrus«), so archive
    sigla and other letter+number codes stay alone. Skips the bibliography,
    file names and templates."""
    fields = set(_KNOWN_FIELD_RE.findall(text)) or {"\x00"}
    letters = "|".join(sorted(fields, key=len, reverse=True))
    ident_re = re.compile(rf"(?<![\w<>/])(?<!\w-)({letters})(\d{{1,2}})(?:[-–](\d{{1,2}}))?(?![\w<])")

    def sub(m: re.Match) -> str:
        rng = f"{m[2]}–{m[3]}" if m[3] else m[2]
        return f"{m[1]}<sub>{rng}</sub>"

    # letter subscripts »Ba-c« -> »B<sub>a–c</sub>«, for letters the article
    # already writes with a letter subscript (»B<sub>a</sub>«, »B<sub>a–c</sub>«)
    letter_fields = set(re.findall(r"(?<![\w'])([A-Z]{1,2})<sub>[a-f]", text))
    letter_re = (re.compile(rf"(?<![\w<>/])({'|'.join(sorted(letter_fields, key=len, reverse=True))})"
                            r"([a-f])[-–]([a-f])(?![\w<])") if letter_fields else None)

    def sub_line(chunk: str) -> str:
        chunk = ident_re.sub(sub, chunk)
        return letter_re.sub(r"\1<sub>\2–\3</sub>", chunk) if letter_re else chunk

    out, in_lit = [], False
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("=="):
            in_lit = bool(_LIT_HEADING_RE.match(s))
        if in_lit or s.startswith("=="):
            out.append(line)
            continue
        parts, pos = [], 0
        for m in _LINK_OR_TPL_RE.finditer(line):
            parts.append(sub_line(line[pos:m.start()]))
            parts.append(m.group(0))
            pos = m.end()
        parts.append(sub_line(line[pos:]))
        out.append("".join(parts))
    return "\n".join(out)


_YEAR_RANGE_RE = re.compile(r"(?<![\w/.,-])(1[0-9]{3})-(\d{2}|1[0-9]{3})(?![\w/-]|,\d)")
_PAGE_RANGE_RE = re.compile(r"(?<=\bS\. )(\d{1,4})-(\d{1,4})(?![\w/-])")
# verse ranges »Mt 16,18-19«, »Act 9,3-6« (chapter,verse-verse)
_VERSE_RANGE_RE = re.compile(r"(?<![\w,.])(\d{1,3},\d{1,3})-(\d{1,3})(?![\w,/-])")


def dash_ranges(text: str) -> str:
    """En dash in unspaced year and page ranges (pass-2 rule 2):
    »(1746-1759)«, »1737-70« -> »1746–1759«, »1737–70«; »S. 337-43« -> »S. 337–43«;
    verses »Mt 16,18-19« -> »Mt 16,18–19«.
    Only when the second year lies after the first; file names and templates
    are left alone."""
    def year(m: re.Match) -> str:
        a, b = m[1], m[2]
        end = int(b) if len(b) == 4 else int(a[:2] + b)
        return f"{a}–{b}" if end > int(a) else m.group(0)

    def fix(chunk: str) -> str:
        chunk = _PAGE_RANGE_RE.sub(r"\1–\2", _YEAR_RANGE_RE.sub(year, chunk))
        return _VERSE_RANGE_RE.sub(r"\1–\2", chunk)

    out, pos = [], 0
    for m in _LINK_OR_TPL_RE.finditer(text):
        out += [fix(text[pos:m.start()]), m.group(0)]
        pos = m.end()
    out.append(fix(text[pos:]))
    return "".join(out)


def postprocess(text: str) -> str:
    """Apply the deterministic formatting rules in Python."""
    text = subscript_identifiers(text)
    # Remove spaces before punctuation.
    # keep the book's spaced ellipsis »Tomi 3 . . .« intact
    # (and a spaced »Rottenbuech ... so«, the OCR's reading of it)
    text = text.replace(" . . .", "\x00").replace(" ...", "\x01")
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = text.replace("\x00", " . . .").replace("\x01", " ...")
    # dashes (pass-2 rule 2): ranges inside <sub> and between identifiers use an
    # en dash; em dashes and spaced hyphens become spaced en dashes
    text = re.sub(r"<sub>(\w+)-(\w+)</sub>", r"<sub>\1–\2</sub>", text)
    text = re.sub(r"<sub>(\w+)</sub>[–-](?:<sub>)?(\w+)(?:</sub>)?(?![\w<])",
                  r"<sub>\1–\2</sub>", text)
    # an em dash only between two subscripts: »A<sub>1</sub>—<sub>6</sub>« (Stoffen)
    text = re.sub(r"<sub>(\w+)</sub>—<sub>(\w+)</sub>", r"<sub>\1–\2</sub>", text)
    text = text.replace("—", "–")
    text = dash_ranges(text)
    text = re.sub(r"(?<=\S) - (?=\S)", " – ", text)

    lines = [ln.rstrip() for ln in text.splitlines()]

    out: list[str] = []
    for ln in lines:
        if is_heading(ln):
            # Exactly one blank line before the heading (unless at start).
            if out and out[-1] != "":
                out.append("")
            out.append(ln)
            out.append("")  # one blank line after; collapsed below if doubled
        else:
            # Collapse consecutive blank lines.
            if ln == "" and out and out[-1] == "":
                continue
            out.append(ln)

    # Strip leading/trailing blank lines.
    while out and out[0] == "":
        out.pop(0)
    while out and out[-1] == "":
        out.pop()

    return "\n".join(out)


def _format_article(text: str, parse_article_file) -> str:
    """Reformat one article file: normalise the body, leave the template as-is.

    Files without an {{Artikel}} template (e.g. before_articles.wiki) are
    normalised whole.
    """
    template_block, _fields, body = parse_article_file(text)
    if template_block:
        return template_block.rstrip("\n") + "\n\n" + postprocess(body) + "\n"
    return postprocess(text) + "\n"


def main() -> None:
    """Standalone entry point: reformat every article in data/formatted."""
    import argparse
    import sys

    # Make src/ importable when run as `python src/articles/postprocess.py`.
    src_dir = Path(__file__).resolve().parent.parent
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
    from articles.helpers import iter_formatted_articles, parse_article_file

    parser = argparse.ArgumentParser(
        description="Apply deterministic MediaWiki post-processing to formatted articles."
    )
    parser.add_argument("--band", metavar="BAND", help="Only this band, e.g. Band01")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write changes to disk (default: dry-run, only report).",
    )
    args = parser.parse_args()

    changed = total = 0
    for path in iter_formatted_articles(args.band):
        total += 1
        text = path.read_text(encoding="utf-8")
        new_text = _format_article(text, parse_article_file)
        if new_text == text:
            continue
        changed += 1
        if args.apply:
            path.write_text(new_text, encoding="utf-8")
            print(f"  [WROTE] {path.name}", flush=True)
        else:
            print(f"  [WOULD CHANGE] {path.name}", flush=True)

    mode = "Changed" if args.apply else "Would change"
    print(f"\n{mode} {changed}/{total} article(s).", flush=True)


if __name__ == "__main__":
    main()
