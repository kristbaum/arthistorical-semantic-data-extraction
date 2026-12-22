#!/usr/bin/env python3
"""Apply the deterministic cleanups to a hand-cleaned article, in place.

Runs `postprocess()` from src/articles/postprocess.py over the body (spaces
before punctuation, blank lines, one blank line around == headings ==), puts
one `* ` bullet on every line of the bibliography, marks the building and the
paintings with {{Entität}} (entities.py), keeps {{Inschrift}} marks
(inscriptions.py), leaves the {{Artikel …}} template untouched, and ensures
one trailing newline.
Run it again after fixing captions — it is idempotent.

Usage:
    python .claude/skills/clean-cbd-skill/scripts/finalize.py \\
        "data/cleaned/Band01/Lemma.wiki" [more.wiki …]
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "src"))

from articles.helpers import parse_article_file  # noqa: E402
from articles.postprocess import _LIT_HEADING_RE, postprocess  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entities import mark_body  # noqa: E402
from inscriptions import rewrap, unwrap_all  # noqa: E402

# a line that is only a label: '''Zum Bauwerk:''' / Zur Ausstattung:
# (also »Augustinus-Literatur und Quellen:«, Rottenbuch)
_LABEL_LINE_RE = re.compile(r"^(?:'{3}[^']+'{3}|[A-ZÄÖÜ][^\W\d][\w ,\-–]{0,58}:)\s*$")


# a known short title that follows a finished entry starts a new one:
# »… Tomi 3 . . . Capitulum 12. Braun-Augsburg, Bd 1, …« (rule 3.5)
_SPLIT_BEFORE_RE = re.compile(
    r"(?:(?<=\d\.)|(?<=[a-zäöüß]{4}\.)|(?<=\)\.)|(?<=[A-Z]{2}\.)|(?<=\d f\.)|(?<=\d ff\.))\s+"
    r"(?=(?:Braun-Augsburg|Dehio(?:-Gall)?|KDB|"
    r"Mayer-Westermayer|Steichele-Schröder|Thieme-Becker|Gailler)\b)")


def bullet_bibliography(body: str) -> str:
    """One `* ` bullet per line under == Quellen … / Literatur == (rule 3.5).
    Label lines, sub-headings, tables and existing bullets stay as they are.
    Splitting run-together entries is judgment — that stays with the model."""
    out, in_lit = [], False
    for line in body.split("\n"):
        s = line.strip()
        if s.startswith("=="):
            in_lit = bool(_LIT_HEADING_RE.match(s))
        elif (in_lit and s and not s.startswith(("{", "|", "[[", "<!--"))
              and not _LABEL_LINE_RE.match(s)
              # a Befund/lead label with its text (a sub-article printed after
              # the bibliography, Ettal Refektoriumsgang) is no entry
              and not re.match(r"'''[^'\n]{3,60}:'''\s*\S", s)
              # a bold sub-label with a note: »'''Quellen''' (Bei der Übersetzung …)«
              and not re.match(r"'''[^'\n]{3,60}'''\s*\(", s)):
            for part in _SPLIT_BEFORE_RE.split(s.lstrip("* ")):
                out.append("* " + part)
            continue
        out.append(line)
    return "\n".join(out)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        path = Path(arg)
        text = path.read_text(encoding="utf-8")
        template_block, _fields, body = parse_article_file(text)
        # {{Inschrift}} is set after finalize (rule 3.15); a re-run must keep it,
        # but the cleanups and entities.py work on the plain text
        body, inscriptions = unwrap_all(body)
        body = mark_body(bullet_bibliography(postprocess(body)))
        body, lost = rewrap(body, inscriptions)
        for gone in lost:
            print(f"  [WARN] {{{{Inschrift}}}} lost, wrap it again: »{gone}«")
        if "rolle=Bauwerk" not in body:
            # the first sentence names no building (place intro »Stadt seit
            # 1898 …«, a heading first): §3.13 wants one marked by hand
            print("  [WARN] NO-BAUWERK: no building template — mark the building by hand (§3.13)")
        new = template_block.rstrip("\n") + "\n\n" + body.strip("\n") + "\n"
        if new != text:
            path.write_text(new, encoding="utf-8")
            print(f"  [FINALIZED] {path}")
        else:
            print(f"  [UNCHANGED] {path}")


if __name__ == "__main__":
    main()
