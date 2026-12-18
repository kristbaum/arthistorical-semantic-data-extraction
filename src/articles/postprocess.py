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


# »Quellen und Literatur«, »Spezialliteratur zum Gang«, »Literatur zur Ikonographie« …
_LIT_HEADING_RE = re.compile(r"^==\s*(?:[QO]uellen\b|[^=\n]*[Ll]iteratur)")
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
        # a verse in a printed Bible citation, not field V: »Gen. C. V8 (sic!)«
        if m[1] == "V" and re.search(r"\bC(?:ap)?[.:]\s*(?:\d+[.,]?\s*)?$", m.string[:m.start()]):
            return m.group(0)
        rng = f"{m[2]}–{m[3]}" if m[3] else m[2]
        return f"{m[1]}<sub>{rng}</sub>"

    # letter subscripts »Ba-c« -> »B<sub>a–c</sub>«, for letters the article
    # already writes with a letter subscript (»B<sub>a</sub>«, »B<sub>a–c</sub>«)
    letter_fields = set(re.findall(r"(?<![\w'])([A-Z]{1,2})<sub>[a-f]", text))
    # ... or whose letter members open entries (»Ba '''ENGEL'''«, »Bb Putto«): at
    # least two of them, one with a consonant (»Bb«, »Bc« are no words, »Da« is)
    heads: dict[str, set[str]] = {}
    for f, sub_letter in re.findall(r"(?m)^([A-Z]{1,2})([a-f])\s+(?:'''|[A-ZÄÖÜ])", text):
        heads.setdefault(f, set()).add(sub_letter)
    letter_fields |= {f for f, subs in heads.items() if len(subs) >= 2 and subs & set("bcdf")}
    letter_re = (re.compile(rf"(?<![\w<>/])({'|'.join(sorted(letter_fields, key=len, reverse=True))})"
                            r"([a-f])[-–]([a-f])(?![\w<])") if letter_fields else None)
    # Roman-numeral subscripts »UI-IV« -> »U<sub>I–IV</sub>«, only for letters the
    # article already writes with one (»U<sub>I</sub>«), not inside »quotations«
    # (caps inscriptions: »DIV«)
    roman = r"(?=[IVX])X{0,2}(?:IX|IV|V?I{0,3})"
    roman_fields = set(re.findall(r"(?<![\w'])([A-Z]{1,2})<sub>[IVX]+(?:[–-][IVX]+)?</sub>", text))
    roman_re = (re.compile(rf"(?<![\w<>/])({'|'.join(sorted(roman_fields, key=len, reverse=True))})"
                           rf"({roman})(?:[-–]({roman}))?(?![\w<])") if roman_fields else None)

    def roman_sub(m: re.Match) -> str:
        before = m.string[:m.start()]
        if before.count("»") > before.count("«") or before.count("›") > before.count("‹"):
            return m.group(0)
        # inside a caps inscription without quotes (»MORIMVR SI MORAMVR«, »FACITE EI«)
        if re.search(r"\b[A-ZÄÖÜ]{2,}[.,:;]?\s*(?:/\s*)?$", before):
            return m.group(0)
        return f"{m[1]}<sub>{m[2]}–{m[3]}</sub>" if m[3] else f"{m[1]}<sub>{m[2]}</sub>"

    def sub_line(chunk: str) -> str:
        chunk = ident_re.sub(sub, chunk)
        if roman_re:
            chunk = roman_re.sub(roman_sub, chunk)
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
# early medieval life or reign dates in parentheses: »(886-911)«, »(747-64)«
_EARLY_YEAR_RANGE_RE = re.compile(r"(?<=\()([1-9][0-9]{2})-(\d{2,3})(?=\))")
_PAGE_RANGE_RE = re.compile(r"(?<=\bS\. )(\d{1,4})-(\d{1,4})(?![\w/-])")
# verse ranges »Mt 16,18-19«, »Act 9,3-6« (chapter,verse-verse)
_VERSE_RANGE_RE = re.compile(r"(?<![\w,.])(\d{1,3},\d{1,3})-(\d{1,3})(?![\w,/-])")
# the same with a space after the comma, as Band 3 prints them (»Lc 7, 37-50«);
# only after a short book abbreviation, so number lists stay untouched
_SPACED_VERSE_RANGE_RE = re.compile(
    r"\b((?:[1-4] ?)?[A-Z][a-z]{0,3}\.? \d{1,3}, \d{1,3})-(\d{1,3})(?![\w,/-])")


def dash_ranges(text: str) -> str:
    """En dash in unspaced year and page ranges (pass-2 rule 2):
    »(1746-1759)«, »1737-70« -> »1746–1759«, »1737–70«; »(886-911)«, »(747-64)« in parentheses; »S. 337-43« -> »S. 337–43«;
    verses »Mt 16,18-19«, »Lc 7, 37-50« -> »Mt 16,18–19«, »Lc 7, 37–50«.
    Only when the second year lies after the first; file names and templates
    are left alone."""
    def year(m: re.Match) -> str:
        a, b = m[1], m[2]
        end = int(b) if len(b) == len(a) else int(a[:len(a) - len(b)] + b)
        return f"{a}–{b}" if end > int(a) else m.group(0)

    def fix(chunk: str) -> str:
        chunk = _PAGE_RANGE_RE.sub(r"\1–\2", _YEAR_RANGE_RE.sub(year, chunk))
        chunk = _EARLY_YEAR_RANGE_RE.sub(year, chunk)
        chunk = _VERSE_RANGE_RE.sub(r"\1–\2", chunk)
        return _SPACED_VERSE_RANGE_RE.sub(r"\1–\2", chunk)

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
    # — also after »« or a bracket: »». . . Caeterum«, »] . . kein«
    kept: list[str] = []

    def keep(m: re.Match) -> str:
        kept.append(m.group(0))
        return f"\x00{len(kept) - 1}\x00"

    # … and an inscription as printed (»IACOBUS : MAI«, »gerechtigkheit :6. 14.«)
    text = re.sub(r"\{\{Inschrift\|[^{}]*\}\}|[ \t]?\.(?: \.)+|[ \t]\.\.\.", keep, text)
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)
    # dashes (pass-2 rule 2): ranges inside <sub> and between identifiers use an
    # en dash; em dashes and spaced hyphens become spaced en dashes
    text = re.sub(r"<sub>(\w+)-(\w+)</sub>", r"<sub>\1–\2</sub>", text)
    # »A<sub>1</sub>–4« / »A<sub>1</sub>–<sub>4</sub>« fold into one <sub>; a second
    # end with its own letter (»B<sub>1</sub>-C1«, Elbach) is a range between fields
    text = re.sub(r"<sub>(\w+)</sub>[–-](?:<sub>(\w+)</sub>|(\d{1,2}|[a-z]|[IVX]{1,4}))(?![\w<])",
                  lambda m: f"<sub>{m[1]}–{m[2] or m[3]}</sub>", text)
    text = re.sub(r"(<sub>\w+</sub>)-(?=[A-Z]{1,2}(?:<sub>|\d))", r"\1–", text)
    # an em dash only between two subscripts: »A<sub>1</sub>—<sub>6</sub>« (Stoffen)
    text = re.sub(r"<sub>(\w+)</sub>—<sub>(\w+)</sub>", r"<sub>\1–\2</sub>", text)
    text = text.replace("—", "–")
    text = dash_ranges(text)
    text = re.sub(r"(?<=\S) - (?=\S)", " – ", text)
    # a ditto dash before punctuation: »1963. -, Bayrischzell«, »entflohen -,«,
    # also at the start of a bibliography line »* -, Der Pfaffenwinkel«
    text = re.sub(r"(?<=\S) -(?=[,;.](?:\s|$))", " –", text, flags=re.M)
    text = re.sub(r"^(\*\s*)?-(?=,\s)", lambda m: (m[1] or "") + "–", text, flags=re.M)
    # field ranges with a hyphen: »A-D«, »(A-C)«, »a-f,« -> en dash (rule 3.2);
    # only ascending pairs of one case, standing alone
    text = re.sub(r"(?<=[ (])([A-Z]-[A-Z]|[a-m]-[a-m])(?=[ ),.;:]|$)",
                  lambda m: m[1].replace("-", "–") if m[1][0] < m[1][2] else m[1],
                  text, flags=re.M)
    # no space after the life-date signs: »(* 1679 † 1754)« -> »(*1679 †1754)«,
    # also before »um/nach/vor/ca.« (rule 3.2); not a bullet at the line start
    text = re.sub(r"(?<=[( ])([*†]) (?=(?:um |nach |vor |ca\. )?\d)", r"\1", text)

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
