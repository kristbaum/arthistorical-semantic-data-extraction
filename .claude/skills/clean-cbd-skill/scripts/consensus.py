#!/usr/bin/env python3
"""Words where the article differs from both OCRs while the OCRs agree.

`ocr_diff.py` compares the two OCRs with each other and `check_support.py`
needs 8 unsupported words in a row, so a single word pass 1 changed while
both OCRs agree (St. Georgen: »gebräuchlicher« for printed »geläufiger«,
»GEORGI« for »GEORGIO«) slips through both. This aligns the article with
the Surya pages and keeps only the spots where Transkribus reads like
Surya — a change against both sources, usually a pass-1 slip:

    CONSENSUS  …context [article words] → OCRs: [printed words] …context

Run on the source (step 1, `prepare.py` includes it) and on the cleaned
result. Every hit is either fixed to the OCR reading (SLIP/OCR in the
report) or a deliberate change by a rule (subscript, dash, rejoined
hyphen, restored caption) — those are filtered where possible.

    uv run python .claude/skills/clean-cbd-skill/scripts/consensus.py ARTICLE.wiki
"""

from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from find_sources import REPO_ROOT, find_pages, source_paths  # noqa: E402
from ocr_diff import _trivial, tokens  # noqa: E402

sys.path.insert(0, str(REPO_ROOT / "src"))
from articles.helpers import parse_article_file  # noqa: E402

MAX = 3  # at most this many tokens on either side


def _plain_templates(text: str) -> str:
    # {{Entität|shown|…}} / {{Abk|LHs}} -> their shown text
    for _ in range(3):
        text = re.sub(r"\{\{(?:Entität|Abk)\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", text)
    return text


_DEUML = str.maketrans("ÄÖÜ", "AOU")


def _words(toks: list[str]) -> list[str]:
    return [t for t in toks if re.match(r"\w", t)]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    _tpl, fields, body = parse_article_file(path.read_text(encoding="utf-8"))
    try:
        band = path.parent.name
        chunk = int(fields["Chunk"])
        von = int(fields["Originalseitenvon"])
        bis = int(fields.get("Originalseitenbis") or von)
    except (KeyError, ValueError) as exc:
        sys.exit(f"  (skipped: {exc})")
    surya, trkb = [], []
    for cdir, stem, _printed in find_pages(band, chunk, von, bis):
        src = source_paths(cdir, stem)
        if src["surya"].exists():
            surya += _words(tokens(src["surya"].read_text(encoding="utf-8")))
        if src["trkb"] and src["trkb"].exists():
            # drop the page header line
            t = src["trkb"].read_text(encoding="utf-8").split("\n", 1)[-1]
            trkb += _words(tokens(t))
    # tables and headings are the cleaner's markup, not text: »class wikitable
    # Bereich Höhe Maße«, »== Quellen und Literatur ==« for printed »Literatur«
    plain = "\n".join(l for l in _plain_templates(body).split("\n")
                       if not re.match(r"\s*(?:\{\||\|\}|\|-|!|==|\[\[(?:File|Datei):|<gallery|</gallery|(?:File|Datei):)", l))
    # image captions: printed text the article keeps under its image, not in
    # the running text (Wessobrunn Gasthaus »E Chronos Saturn«)
    captions = " " + " ".join(
        " ".join(_words(tokens(c))).lower() for c in re.findall(
            r"^\s*(?:\[\[)?(?:File|Datei):[^|\]\n]*(?:\|(?:thumb|mini))?\|([^\]\n]*)",
            _plain_templates(body), flags=re.M)) + " "
    plain = re.sub(r"^\|\s*", "", plain, flags=re.M).replace("||", " ")
    art = _words(tokens(plain))
    if not surya or not trkb:
        print("  (no OCR pages)")
        return
    tj = " " + " ".join(trkb).lower() + " "
    sj = " " + " ".join(surya).lower() + " "
    hits = 0
    sm = difflib.SequenceMatcher(None, art, surya, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or (i2 - i1) > MAX or (j2 - j1) > MAX:
            continue
        a, b = art[i1:i2], surya[j1:j2]
        if a and b and _trivial(a, b):
            continue
        # subscript identifiers, Transkribus' letters etc.: »A 1« vs »A1«
        ja, jb = "".join(a).lower(), "".join(b).lower()
        if ja == jb:
            continue
        # a word Surya split at a line end: »bezeichnen« vs »bezeich« + »nen«
        nxt_s = surya[j2].lower() if j2 < len(surya) else ""
        nxt_a = art[i2].lower() if i2 < len(art) else ""
        if ja == jb + nxt_s or jb == ja + nxt_a:
            continue
        # a printed section title the article has as a == heading ==
        if not a and any(t.lower() in {"literatur", "ikonographie", "ikonologie", "beschreibung",
                                       "befund", "quellen", "bildabfolge", "ergänzungen",
                                       "spezialliteratur", "inschriften"} for t in b):
            continue
        # an OCR-only stretch that is one of the article's captions
        if not a and " " + " ".join(b).lower() + " " in captions:
            continue
        # Transkribus' letter for a subscript, which Surya shares: »As« for A<sub>8</sub>
        if len(a) == len(b) == 1 and re.fullmatch(r"[A-Z]{1,2}\d{1,2}", a[0]) and re.fullmatch(
                r"[A-Z]{1,2}[ilzsIZS]{1,2}", b[0]) and a[0].rstrip("0123456789") == b[0][:len(a[0].rstrip("0123456789"))]:
            continue
        # both OCRs drop the umlaut on a capital (»Otschmann«, »CACILIA«, »Alterer«):
        # the article's umlaut is the print's (checked on scans many times)
        if len(a) == len(b) and all(
                x != y and x.translate(_DEUML) == y and re.search(r"[ÄÖÜ]", x)
                or x == y for x, y in zip(a, b)):
            continue
        # old hyphenation »Dek-kenbild« = Deckenbild; italic V (Vers) read as U
        if ja == jb.replace("kk", "ck") or (ja, jb) == ("v", "u"):
            continue
        # Befund table labels the cleaner moved into the header row
        if set(t.lower() for t in a + b) <= {"maße", "höhe", "bereich", "stich", "bemerkung"}:
            continue
        left, right = surya[max(0, j1 - 2):j1], surya[j2:j2 + 2]
        if len(left) + len(right) < 3:
            continue
        printed = " " + " ".join(left + b + right).lower() + " "
        changed = " " + " ".join(left + a + right).lower() + " "
        # Transkribus must read like Surya, and neither OCR like the article
        if printed not in tj or changed in tj or changed in sj:
            continue
        # a pure deletion of a short number/letter: usually a removed
        # signature or page number — still worth a look, but only words
        if not a and all(len(t) <= 2 for t in b):
            continue
        ctx_l = " ".join(art[max(0, i1 - 3):i1])
        ctx_r = " ".join(art[i2:i2 + 3])
        print(f"  CONSENSUS  …{ctx_l} [{' '.join(a) or '∅'}] → OCRs: [{' '.join(b) or '∅'}] {ctx_r}…")
        hits += 1
    if not hits:
        print("  [OK]")


if __name__ == "__main__":
    main()
