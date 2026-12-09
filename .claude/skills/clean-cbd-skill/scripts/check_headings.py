#!/usr/bin/env python3
"""Check headings and labels of an article (rules 3.8, 3.9, 3.14).

Only formatting is ever changed — no section is renamed, reordered or added.

Fixed with --apply (deterministic, safe):
  ENTRY   a painting entry that came out as a heading:
            == A AUFFINDUNG DER GEBEINE DES SELIGEN RATHARD ==
          -> paragraph  A '''AUFFINDUNG DER GEBEINE DES SELIGEN RATHARD'''
          (identifiers A, A<sub>2</sub>, EB<sub>1</sub>, 4, a; the text after
          the heading stays the entry's text, joined onto the same line).
          A group head with an identifier range stays a paragraph of its own:
            == A<sub>1</sub>-<sub>4</sub> EMBLEME ==
          -> A<sub>1–4</sub> '''EMBLEME'''   (the next entry A<sub>1</sub> … is not joined)
  LABEL   an inline label without bold or colon at the start of a line:
            Erhaltungszustand: …        -> '''Erhaltungszustand:''' …
            '''Maße''' …                -> '''Maße:''' …
  TITLE   an entry's caps title without bold (rule 3.4):
            A MARIA VOM SIEGE Schauplatz …  -> A '''MARIA VOM SIEGE''' Schauplatz …
          the run of words without lower-case letters after the entry head
          (also after a {{Entität|A|…}} head); a trailing single letter,
          number, dash or »(NW)« stays outside. Not for »IN …«/»O …« (Latin)
          or two-letter heads the article never subscripts.

Reported only (judgment — fix with an edit, log in the report):
  LEFTOVER  a heading left over from splitting the book into articles: the
            last non-empty line of the body (the next article's place or
            title: »HAGNBERG«, »LUSTHAUS IM NACHMALIGEN HOFGARTEN«), a book-part
            title (»EINGEMEINDETE VORORTE«, »ANHANG VERLORENE DECKENMALEREIEN«),
            or a caps heading before the first paragraph. Remove it; text after
            it that belongs to the next article is logged as FOREIGN, not
            deleted.
            Also a running header / book-part line »LANDKREIS TRAUNSTEIN · GRASSAU«,
            »STADT FREISING« anywhere, with or without == ==, also glued to
            the start of a text line.
  CAPS      a caps heading inside the article: a running header (place name,
            »STADT FREISING«, »WIES BEI STEINGADEN«) -> remove; or the title of
            a group of entries (»PAULUSFOLGE«, »GLORREICHER ROSENKRANZ«) ->
            === Paulusfolge === (title case, rule 3.4).
  EMPTY     a known section with no text at the end of the article.
  LABELONLY a bold label alone on its line, its text below — join them by hand
            (--apply only adds the blank line between Befund labels on
            consecutive lines)
  NOLABEL   a label word without bold and colon (»Maße 9,10 × 6,00«) —
            probably the label, check and fix by hand.
  RUNIN     a Befund label run into the previous text (»… Stichkappentonne
            Rahmen: A …«, »… Öl auf Leinwand Maße: …«) that the article has
            nowhere as a bold label — split it off as its own paragraph.
  SECTION   (only with --sections) a section name outside the known variants (see the normalisation
            table in the deckenmalerei-lab skill) — usually fine, sometimes an
            OCR slip (»Ikonologi«) to correct.

Usage:
    uv run python .claude/skills/clean-cbd-skill/scripts/check_headings.py FILE.wiki [...] [--apply] [--sections]
"""

import re
import sys
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

_HEADING_RE = re.compile(r"^(=+)\s*(.+?)\s*\1\s*$")
# field letters: one or two capitals, or a Roman numeral of a palace room
# (Band 3: »III«, »III<sub>1–4</sub>«, »VIII«); a room heading in a palace
# article (»==== I Vorzimmer ====«) is a heading, no painting entry — as in entities.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from entities import _CAP, ROOM_RE as _ROOM_RE  # noqa: E402
_ENTRY_HEADING_RE = re.compile(
    r"^(=+)\s*((?:" + _CAP + r"(?:<sub>[^<]+</sub>(?:\s*[–-]\s*<sub>[^<]+</sub>)?|\d+(?:[–-]\d+)?)?"
    r"|\d{1,2}(?:[–-]\d{1,2})?|[a-z](?:[–-][a-z])?))"
    r"\s+(.+?)\s*\1\s*$")
# an entry head at the start of a line (the next entry — never joined onto a group head)
_LINE_HEAD_RE = re.compile(r"^(?:" + _CAP + r"(?:<sub>[^<]+</sub>)?|\d{1,2})\s+\S")


def norm_ident(ident: str) -> str:
    """»A<sub>1</sub>-<sub>4</sub>« / »A<sub>1-4</sub>« -> »A<sub>1–4</sub>«."""
    ident = re.sub(r"</sub>\s*[–-]\s*<sub>", "–", ident)
    ident = re.sub(r"^(\d{1,2})-(\d{1,2})$", r"\1–\2", ident)  # »1-4 PUTTI …« group head
    ident = re.sub(r"^([a-z])-([a-z])$", r"\1–\2", ident)  # »a-d EMBLEME« group head
    return re.sub(r"(<sub>[^<]*?)-([^<]*</sub>)", r"\1–\2", ident)
_CAPS_RE = re.compile(r"^[^a-zäöüß]*[A-ZÄÖÜ]{3}[^a-zäöüß]*$")
# an entry title: starts with a caps word (a lower-case tail like »(Act 1,9–11)« is fine)
_CAPS_START_RE = re.compile(r"^(?:[A-ZÄÖÜ][A-ZÄÖÜ.\-]+\b|ST\.)(?:\s+[A-ZÄÖÜ0-9][^\s]*)*")

LEAD_LABELS = ("Patrozinium", "Zur Geschichte", "Zum Bauwerk", "Auftraggeber",
               "Autor und Entstehungszeit")
BEFUND_LABELS = ("Träger der Deckenmalerei", "Rahmen", "Technik", "Maße",
                 "Erhaltungszustand und Restaurierungen", "Erhaltungszustand",
                 "Verbleib")
_LABELS = "|".join(re.escape(x) for x in sorted(LEAD_LABELS + BEFUND_LABELS, key=len, reverse=True))
_PLAIN_COLON_RE = re.compile(rf"^({_LABELS}):\s*")
_BOLD_NOCOLON_RE = re.compile(rf"^'''({_LABELS})'''\s*:?\s*")
_NOLABEL_RE = re.compile(rf"^({_LABELS})\s+(?=[\dA-ZÄÖÜ])")

# section names seen in the corpus (normalisation table); anything else is reported
KNOWN_SECTIONS = re.compile(
    r"^(?:Befund|Beschreibung(?: und Ikonographie| und Ikonologie)?|Ikonographie(?: und Ikonologie)?|"
    r"Ikonologie|Zur Ikonologie|Ergänzungen zur Ikonographie|Rekonstruierende Beschreibung(?: und Ikonographie)?|"
    r"Bildabfolge(?: und Inschriften)?|Rekonstruierte Bildabfolge|Rekonstruierende Bildabfolge|"
    r"Darstellungen?|Erste Ausstattung|Zeichnungen?|Entwurf|Entwurfszeichnungen|Quellen und Literatur|"
    r"Literatur(?: zur Ikonographie)?|Nachrichten in den Quellen|Spezialliteratur.*)$")


@lru_cache(maxsize=1)
def place_names() -> frozenset[str]:
    """Upper-case place names of all lemmas — a caps heading that is one is
    a running header or the neighbour article's place."""
    names = set()
    for p in (REPO_ROOT / "data" / "formatted").glob("*/*.wiki"):
        place = re.sub(r"\s*\(.*?\)", "", p.stem.split(",")[0]).strip()
        if len(place) > 3:
            names.add(place.upper())
    return frozenset(names)


SHOW_SECTIONS = "--sections" in sys.argv


def _norm_title(s: str) -> str:
    s = re.sub(r"^(?:ehem\.|ehemalige[rs]?)\s+", "", s.strip().lower())
    return re.sub(r"[^\w]+", " ", s).strip()


def check_body(body: str, lemma: str = "") -> tuple[str, list[str]]:
    """Return (body with the safe fixes, report lines). `lemma` (the file
    stem) lets a top heading that repeats the article's own sub-title
    (»== Verbindungsgang ==« in »Benediktbeuern, …, Verbindungsgang«) count
    as a leftover."""
    own = _norm_title(lemma.split(",")[-1]) if "," in lemma else ""
    lines = body.split("\n")
    out, report = [], []
    # index after which only headings, images and comments follow
    tail_start = len(lines)
    for k in range(len(lines) - 1, -1, -1):
        s = lines[k].strip()
        if s and not _HEADING_RE.match(s) and not s.startswith(("[[File:", "[[Datei:", "<!--")):
            break
        tail_start = k
    first_para = next((i for i, l in enumerate(lines) if l.strip() and not _HEADING_RE.match(l)), len(lines))
    section = ""
    # two-letter fields the article writes with a subscript (»ED<sub>1</sub>«):
    # only those count as a plain two-letter entry head (»ED '''…'''«)
    sub_letters = frozenset(re.findall(r"(?<![\w'])([A-Z]{2})<sub>", body))
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        # the book's running header / part line »LANDKREIS TRAUNSTEIN · GRASSAU«,
        # »STADT FREISING« — with or without == ==, alone or glued to the text
        bp = _BOOKPART_RE.match(s)
        if bp:
            rest = s[bp.end():].strip()
            if rest:
                report.append(f"LEFTOVER L{i + 1}: running header »{bp.group(1)}« at the start of "
                              f"the line — remove it, join the text: {rest[:40]}")
            else:
                report.append(f"LEFTOVER L{i + 1}: {s[:70]} — running header / book-part line, "
                              "remove it (and join the sentence it interrupted)")
                out.append(line)
                i += 1
                continue
        m = _ENTRY_HEADING_RE.match(s)
        if m and (_CAPS_START_RE.match(m.group(3)) or m.group(1) != "==") and not (
                re.fullmatch(r"[IVX]+", m.group(2)) and _ROOM_RE.match(m.group(3))):
            # entry heading -> paragraph; join the next text line onto it
            ident = norm_ident(m.group(2))
            # bold only the caps title; a lower-case tail (»GEISTESTAUBE über
            # dem Altar«) stays plain
            title, rest = m.group(3), ""
            cm = _CAPS_START_RE.match(title)
            if cm and re.match(r"\s+[a-zäöüß]", title[cm.end():]):
                title, rest = title[:cm.end()], title[cm.end():]
            head = f"{ident} '''{title}'''{rest}"
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            nxt = lines[j].strip() if j < len(lines) else ""
            # a group head (»== A<sub>1</sub>-<sub>4</sub> EMBLEME ==«) is followed by
            # its first member entry — never join an entry head onto it
            if (nxt and "–" not in ident and not _LINE_HEAD_RE.match(nxt)
                    and not _HEADING_RE.match(nxt)
                    and not nxt.startswith(("[[", "{|", "|", "*", "<"))):
                out.append(f"{head} {nxt}")
                i = j + 1
            else:
                out.append(head)
                i += 1
            report.append(f"ENTRY   L{i}: {s[:70]} -> {head[:70]}")
            continue
        h = _HEADING_RE.match(s)
        if h:
            title = h.group(2)
            section = title.strip()
            caps = bool(_CAPS_RE.match(title))
            place = any(title.upper().startswith(pn) for pn in place_names())
            if i >= tail_start and KNOWN_SECTIONS.match(title):
                report.append(f"EMPTY   L{i + 1}: {s[:70]} — section without content at the end; "
                              "is its text missing (check the OCR) or does it belong elsewhere?")
            elif i >= tail_start or ((caps or place or (own and _norm_title(title) == own))
                                     and i < first_para):
                report.append(f"LEFTOVER L{i + 1}: {s[:70]} — left over from splitting? remove; "
                              "text after it that belongs to the next article -> FOREIGN")
            elif caps:
                hint = "running header (place name) -> remove" if place else \
                       "running header -> remove, or group title -> === Title case ==="
                report.append(f"CAPS    L{i + 1}: {s[:70]} — {hint}")
            elif SHOW_SECTIONS and len(h.group(1)) == 2 and not KNOWN_SECTIONS.match(title):
                report.append(f"SECTION L{i + 1}: {s[:70]} — not a known variant (room heading? OCR slip?)")
            out.append(line)
            i += 1
            continue
        new = _PLAIN_COLON_RE.sub(lambda m: f"'''{m.group(1)}:''' ", line, count=1)
        if new == line:
            new = _BOLD_NOCOLON_RE.sub(lambda m: f"'''{m.group(1)}:''' ", line, count=1)
        if new != line:
            report.append(f"LABEL   L{i + 1}: {line[:50]} -> {new[:50]}")
        elif _NOLABEL_RE.match(line):
            report.append(f"NOLABEL L{i + 1}: {line[:70]} — label without bold and colon?")
        if not _BIBLIO_RE.match(section):
            titled = bold_entry_title(new, sub_letters)
            if titled:
                report.append(f"TITLE   L{i + 1}: caps title bolded -> {titled[:70]}")
                new = titled
            for lab in _RUNIN_LABEL_RE.finditer(new) if section == "Befund" else ():
                # only a label the article does not have yet (else »über dem
                # östlichen Rahmen:« is the noun)
                if (lab.start() > 0 and new[:lab.start()].count("'''") % 2 == 0
                        and f"'''{lab.group(1)}:'''" not in body
                        and not (lab.group(1).startswith("Erhaltungszustand")
                                 and "'''Erhaltungszustand" in body)):
                    report.append(f"RUNIN   L{i + 1}: label »{lab.group(1)}:« run into the line "
                                  f"(…{new[max(0, lab.start() - 30):lab.start()]}) — split it off "
                                  "as its own bold label paragraph (§3.9)")
        out.append(new)
        i += 1
    return "\n".join(_label_layout(out, report)), report


_BIBLIO_RE = re.compile(r"(?:Quellen|Literatur|Spezialliteratur|Nachrichten)")
# a Befund label run into the text before it: »… Stichkappentonne Rahmen: A …«
_RUNIN_LABEL_RE = re.compile(r"(?<=[\w.)])\s+(Rahmen|Technik|Maße|Erhaltungszustand(?: und Restaurierungen)?"
                             r"|Träger der Deckenmalerei):\s")
# an entry head at the start of a line: »A«, »A<sub>1</sub>«, »ED<sub>I</sub>«, »12«, »a«,
# also already marked »{{Entität|A|…}}«, and lists »B<sub>1–2</sub>, A<sub>1–4</sub>«
# also bare ranges as group heads: »1-4 EMBLEME«, »a-d PUTTI …«
_IDENT_ONE = r"(?:" + _CAP + r"(?:<sub>[^<]{1,9}</sub>)?|\d{1,2}(?:[–-]\d{1,2})?|[a-m](?:[–-][a-m])?)"
_IDENT_TPL = r"\{\{Entität\|(?:1=)?" + _IDENT_ONE + r"\|[^{}]*\}\}"
_ENTRY_START_RE = re.compile(rf"^((?:{_IDENT_TPL}|{_IDENT_ONE})(?:,\s*(?:{_IDENT_TPL}|{_IDENT_ONE}))*)\s+(?=\S)")


def bold_entry_title(line: str, sub_letters: frozenset = frozenset()) -> str | None:
    """»A MARIA VOM SIEGE Schauplatz …« -> »A '''MARIA VOM SIEGE''' Schauplatz …«
    (rule 3.4). The title is the run of words without lower-case letters right
    after the entry head; it ends before the first word with a lower-case
    letter. Left out at its end: single letters (»… CHRISTI A zeigt«), dashes,
    numbers; a trailing »,;:« stays outside the bold. None if nothing to do
    (already bold, no caps run, too short to be a title)."""
    m = _ENTRY_START_RE.match(line)
    if not m:
        return None
    head = m.group(1)
    plain = re.sub(r"\{\{Entität\|(?:1=)?([^|{}]*)\|[^{}]*\}\}", r"\1", head)
    # a plain two-letter head only for fields the article subscripts somewhere
    # (»IN HOC SIGNO« is no field »IN«); »O«/»I« open Latin (»O MARIA«)
    first = re.match(r"[A-Z]{1,2}(?![<\w])", plain)
    if first and (len(first.group(0)) == 2 and first.group(0) not in sub_letters
                  or first.group(0) in ("O", "I")):
        return None
    rest = line[m.end():]
    if rest.startswith(("'''", "{{", "[[", "<", "(")):
        return None
    toks = rest.split(" ")
    run = []
    for t in toks:
        if not t or re.search(r"[a-zäöüß<>{}|=]|\[\[|\]\]", t):
            break
        run.append(t)
    # trim the end: no letters, single letters, dashes, a position note »(NW)«
    while run and (not re.search(r"[A-ZÄÖÜ]", run[-1])
                   or re.fullmatch(r"\([A-ZÄÖÜ]{1,3}\)[.,;:]?", run[-1])
                   or len(re.sub(r"[^A-ZÄÖÜ]", "", run[-1])) == 1 and len(run) > 1
                   and not run[-1].endswith(".")):
        run.pop()
    if not run:
        return None
    letters = re.sub(r"[^A-ZÄÖÜ]", "", "".join(run))
    # a three-letter single word counts when a capitalised sentence follows
    # (»M<sub>5</sub> MAI Eine junge Frau …«, Verbindungsgang)
    nxt = toks[len(run)] if len(toks) > len(run) else ""
    short_ok = (len(run) == 1 and re.fullmatch(r"[A-ZÄÖÜ]{3}\.?", run[0])
                and re.match(r"[A-ZÄÖÜ][a-zäöüß]", nxt))
    if (len(letters) < 4 and not short_ok) or not any(len(re.sub(r"[^A-ZÄÖÜ]", "", t)) >= 3 for t in run):
        return None
    title = " ".join(run)
    tail = ""
    mt = re.search(r"[,;:]+$", title)
    if mt:
        title, tail = title[:mt.start()], mt.group(0)
    after = rest[len(" ".join(run)):]
    lead = re.sub(r"^(\d{1,2}|[a-m])-(\d{1,2}|[a-m])(?=\s)", r"\1–\2", line[:m.end()])
    return f"{lead}'''{title}'''{tail}{after}"


_BOOKPART_RE = re.compile(
    r"^(?:=+\s*)?((?:KREISFREIE STADT|LANDKREIS|STADT)\s+[A-ZÄÖÜ][A-ZÄÖÜ\-]+"
    r"(?:\s*[·:–-]\s*[A-ZÄÖÜ][A-ZÄÖÜ\-.]+(?:\s+[A-ZÄÖÜ][A-ZÄÖÜ\-.]+)*)?)(?:\s*=+)?(?=\s|$)")
_LABEL_ONLY_RE = re.compile(r"^'''[^'\n]{3,60}:'''\s*$")
_LABEL_START_RE = re.compile(r"^'''[^'\n]{3,60}:'''")


def _label_layout(lines: list[str], report: list[str]) -> list[str]:
    """A label alone on its line is reported (LABELONLY: join its text onto
    it by hand); a Befund label right
    under the previous line gets a blank line before it (MediaWiki joins
    single line breaks). Not in the bibliography (label lines over bullets)."""
    out: list[str] = []
    section = ""
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        h = _HEADING_RE.match(s)
        if h:
            section = h.group(2).strip()
        biblio = bool(re.match(r"(?:Quellen|Literatur|Spezialliteratur|Nachrichten)", section))
        if not biblio and _LABEL_ONLY_RE.match(s):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            nxt = lines[j].strip() if j < len(lines) else ""
            if (nxt and not _HEADING_RE.match(nxt) and not _LABEL_START_RE.match(nxt)
                    and not nxt.startswith(("[[", "{|", "|", "!", "*", "<", "=", "{{"))):
                # reported only: the text below can be scrambled layout that
                # belongs to the next label (Band06 Haag »Auftraggeber:« / »Erste Ausmalung«)
                report.append(f"LABELONLY L{i + 1}: {s[:40]} alone on its line — join its "
                              f"text onto it if »{nxt[:30]}…« is that label's content")
        if (section == "Befund" and _LABEL_START_RE.match(s) and out and out[-1].strip()
                and not _HEADING_RE.match(out[-1].strip())):
            report.append(f"LABEL   L{i + 1}: {s[:40]} — blank line before the label")
            out.append("")
        out.append(lines[i])
        i += 1
    return out


def main() -> None:
    args = [a for a in sys.argv[1:] if a not in ("--apply", "--sections")]
    if not args:
        sys.exit(__doc__)
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from articles.helpers import parse_article_file
    for arg in args:
        path = Path(arg)
        text = path.read_text(encoding="utf-8")
        tpl, fields, body = parse_article_file(text)
        if fields.get("Meta", "").strip():
            print(f"[skip: register/list page] {path}")
            continue
        new_body, report = check_body(body, path.stem)
        # report file line numbers (as prepare.py lists them and @@L…@@ edits use)
        pos = text.find(body) if body else -1
        off = text[:pos].count("\n") if pos >= 0 else 0
        print(f"[{len(report)}] {path}")
        for line in report:
            line = re.sub(r"\bL(\d+)\b", lambda m: f"L{int(m[1]) + off}", line, count=1)
            print("  " + line)
        if "--apply" in sys.argv and new_body != body:
            path.write_text(tpl.rstrip("\n") + "\n\n" + new_body.strip("\n") + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
