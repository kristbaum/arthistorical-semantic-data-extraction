#!/usr/bin/env python3
"""Step 1 of the per-article procedure in one call.

Picks the article(s) and prints, per article: the body with line numbers,
`check_headings.py`, `ocr_diff.py` without the ORDER lines, `check_support.py`
(text in neither OCR: invented or misplaced) and
`page_images.py` (which also writes the captions sheets to read next).

    S=.claude/skills/clean-cbd-skill/scripts
    # next article not finished in the target (no done stamp; skips |Meta=):
    uv run python $S/prepare.py --target data/cleaned --band Band01
    # just list the next five:
    uv run python $S/prepare.py --target data/cleaned --band Band01 --list 5
    # a given article (--target also shows its pending moves, move.py):
    uv run python $S/prepare.py "data/formatted/Band01/Aich, Wallfahrtskirche Maria Aich.wiki" \
        --target data/cleaned
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

from articles.helpers import iter_formatted_articles, parse_article_file  # noqa: E402
from report import is_done, part_path  # noqa: E402


def pending(target: Path, band: str | None):
    for path in iter_formatted_articles(band):
        _, fields, _ = parse_article_file(path.read_text(encoding="utf-8"))
        if fields.get("Meta", "").strip():
            continue
        # finished = report part with a done stamp; a .wiki without one is an
        # interrupted run and is cleaned again
        if is_done(part_path(target, path.parent.name, path.stem)):
            continue
        yield path


def run(script: str, path: Path, drop: str | None = None, extra: tuple = ()) -> None:
    res = subprocess.run([sys.executable, str(HERE / script), str(path), *map(str, extra)],
                         capture_output=True, text=True, cwd=ROOT)
    for line in (res.stdout + res.stderr).splitlines():
        if not line.strip() or (drop and line.lstrip().startswith(drop)):
            continue
        print(line)


def show(path: Path, target: Path | None = None, out: Path | None = None) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "}}"), -1) + 1
    print(f"##### {path.relative_to(ROOT) if path.is_absolute() else path}")
    # blank lines are printed too (as a bare number): edit `old` blocks copied
    # from here must reproduce them exactly
    for i, line in enumerate(lines[start:], start + 1):
        print(f"{i:4d}  {line}".rstrip())
    print("##### headings");  run("check_headings.py", path)
    print("##### ocr_diff");  run("ocr_diff.py", path, drop="ORDER")
    print("##### support (article text in neither OCR)"); run("check_support.py", path)
    print("##### missing (OCR text on the article's pages that the article lacks)")
    run("check_support.py", path, extra=("--missing", "--text"))
    print("##### consensus (article differs where both OCRs agree)"); run("consensus.py", path)
    print("##### lint"); lint(path, text, target)
    if target:
        from move import pending_for
        moves = pending_for(target, f"{path.parent.name}/{path.stem}")
        if moves:
            print("##### moves (FOREIGN text/images to remove or insert, §3.8)")
            print("\n".join(moves))
    if "[[File:" in text:
        extra = (("--target", target) if target else ()) + (("--out", out) if out else ())
        print("##### page_images"); run("page_images.py", path, extra=extra)


_SECTION_WORDS = ("Beschreibung", "Ikonographie", "Befund", "Literatur",
                  "Quellen und Literatur", "Beschreibung und Ikonographie",
                  "Ergänzungen zur Ikonographie", "Bildabfolge")
_FILE_RE = re.compile(r"(?:\[\[|^)(?:File|Datei):([^|\]\n]+)", re.M)


_TRKB_HEAD_RE = re.compile(r"^(?:([A-Z]{1,2})([0-9ilzs]{1,2})|([a-h]))\s+['A-ZÄÖÜ]")


def _neighbour_text(path: Path, fields: dict) -> str:
    """Bodies of the template's davor/danach articles (cleaned or formatted)."""
    out = []
    for key in ("davor", "danach"):
        name = (fields.get(key) or "").strip()
        for root in (path.parent, ROOT / "data" / "formatted" / path.parent.name):
            nb = root / f"{name}.wiki"
            if name and nb.exists():
                out.append(nb.read_text(encoding="utf-8"))
                break
    return re.sub(r"\W+", " ", re.sub(r"</?sub>|'{3}", "", " ".join(out))).casefold()


def _lost_entry_heads(body: str, pages, neighbours: str = "") -> list[str]:
    """Entry identifiers Transkribus reads at a line start on the article's
    pages (»a Die Hungrigen …«, »Az Johannes«) that the article never names."""
    from find_sources import source_paths
    plain = re.sub(r"</?sub>", "", body)
    lost: list[str] = []
    for cdir, stem, _p in pages:
        trkb = source_paths(cdir, stem)["trkb"]
        if not trkb or not trkb.exists():
            continue
        for line in trkb.read_text(encoding="utf-8").splitlines()[1:]:
            m = _TRKB_HEAD_RE.match(line.strip())
            if not m:
                continue
            if not m[3]:
                continue  # capital fields: neighbour articles share the pages — too noisy
            rest = re.sub(r"\W+", " ", line.strip()[2:]).strip().casefold()[:30]
            if len(rest) >= 12 and rest in neighbours:
                continue  # the neighbour's entry on a shared spread
            if m[3]:  # lower-case field: a paragraph, caption or template opening with it
                ident = m[3]
                if re.search(rf"(?:^|\||\{{\{{Entität\|){ident}(?:[\s|}}]|–)", plain, re.M) or \
                        re.search(rf"\b[a-h]–[a-h]\b", plain) and re.search(
                            rf"(?:^|\s){ident}[\s)]", plain):
                    continue
            else:
                digits = m[2].translate(str.maketrans({"i": "1", "l": "1", "z": "2", "s": "3"}))
                ident = m[1] + digits
                alt = {ident, m[1] + digits.replace("3", "5")}
                if any(re.search(rf"(?<![A-Za-z]){a}(?!\d)", plain) for a in alt):
                    continue
                if re.search(rf"(?<![A-Za-z]){m[1]}(\d+)[-–](\d+)", plain) and any(
                        int(a) <= int(digits[:2] if digits.isdigit() else 0) <= int(b)
                        for a, b in re.findall(rf"(?<![A-Za-z]){m[1]}(\d+)[-–](\d+)", plain)):
                    continue
            if ident not in lost:
                lost.append(ident)
    # a run of at least three letters (a, b, c …) — single letters are noise
    run = sorted(x for x in lost if len(x) == 1)
    return run if len(run) >= 3 else []


def lint(path: Path, text: str, target: Path | None = None) -> None:
    """Structural problems the other checks miss."""
    _tpl, fields, body = parse_article_file(text)
    found = False
    markdown: list[int] = []
    # file line numbers, as the body listing above prints them
    pos = text.find(body) if body else -1
    off = text[:pos].count("\n") if pos >= 0 else 0
    for i, line in enumerate(body.splitlines(), off + 1):
        s = line.strip()
        # an unclosed link swallows the rest of the article into its caption
        if s.startswith("[[") and s.count("[[") > s.count("]]"):
            print(f"  UNCLOSED  L{i}: {s[:90]}")
            found = True
        # body text that ended up in a caption (Hurlach p005 img002, Arnried)
        m = re.match(r"\[\[(?:File|Datei):[^|\]]*\|thumb\|(.*?)\]*$", s)
        # a long real caption ends in its photo note (»Teilansicht … (Photo 1943)«)
        photo_note = m and len(m.group(1)) < 200 and re.search(
            r"\((?:Photo|Foto|Aufnahme)[^()]*\)\W*$", m.group(1))
        if m and not photo_note and (len(m.group(1)) > 90 or re.search(r"[a-zäöüß]{3}\. [A-ZÄÖÜ]", m.group(1))):
            # the only copy of the text (Rott: a whole entry and the Literatur
            # heading sat in a caption): then it is a restore, not a move
            words = re.findall(r"\w{4,}", m.group(1))[2:10]
            rest = "\n".join(body.splitlines()[:i - 1] + body.splitlines()[i:])
            missing = len(words) >= 4 and sum(w in rest for w in words) < len(words) / 2
            print(f"  CAPTION-TEXT  L{i}: caption looks like body text"
                  + (" — MISSING from the body: restore it as body text (entry, Literatur …),"
                     " keep only the printed caption" if missing else "")
                  + f": {m.group(1)[:70]}…")
            found = True
        # a section title that lost its == ==
        if s.rstrip(":") in _SECTION_WORDS:
            print(f"  BARE-HEADING  L{i}: »{s}« — make it `== {s.rstrip(':')} ==`")
            found = True
        # pass 1 filler at a page break: »eine... typische Symbolik der...«
        # (the book's own ellipsis is spaced ». . .« or stands in a quotation)
        outside = re.sub(r"»[^«]*«|›[^‹]*‹", " ", s)
        if not s.startswith("*") and re.search(
                r"[a-zäöüß](?:\.\.\.|…)\s+[a-zäöüß]"
                r"|\b(?:der|die|das|des|dem|den|ein|eine|einer|und|mit|von|zu|als)(?:\.\.\.|…)\s*$",
                outside):
            print(f"  ELLIPSIS  L{i}: unspaced »…« after a word — pass-1 filler at a "
                  f"page break? check the OCRs: {s[:70]}")
            found = True
        # the book's list of a place's buildings at the top of its first article
        # (Andechs, Polling: »Stiftskirche, z. Z. Pfarrkirche S. 450 Reliquienkapelle … S. 451«)
        refs = len(re.findall(r"\bS\. \d{1,3}\b(?![,.]?\s*\d)", s))
        # (also a single entry: »Pfarrkirche Kapelle S. 229«, Schwabhausen)
        if i <= 6 and not s.startswith(("*", "=", "[[", "{{", "'''")) and not fields.get(
                "Meta", "").strip() and (refs >= 2 and len(s.split()) <= 15 * refs or (
                refs == 1 and len(s.split()) <= 8 and re.search(r"\bS\. \d{1,3}$", s))):
            print(f"  BUILDING-LIST  L{i}: the book's list of the place's buildings "
                  f"(§3.8) — move it to the place's overview article if one exists, else "
                  f"delete it (LEFTOVER): {s[:70]}")
            found = True
        # pass 1 left Markdown: »**bold**«, numbered lists »1. …« (Schwabhausen:
        # the list hid a renumbering of the printed cartouches 1–4, 7–10)
        # also single-star italics (»*Benedicta Tu in Mulieribus*«, Unterhausen);
        # not life dates »(*1735 …)«, »*um 1715«, whose star is never closed
        if re.search(r"\*\*[^*\s][^*]*\*\*", s) or re.search(
                r"(?<![\w*])\*(?=[A-Za-zÄÖÜ])(?!um\b|nach\b|vor\b|ca\.)[^*\n]{2,}?[^\s*]"
                r"\*(?![\w*])", s) or re.match(r"^[-+] \S", s) or (
                re.match(r"^\d{1,2}\. \S", s) and "\n" + s in body and re.search(
                    r"^1\. .*\n(?:\n?\d{1,2}\. .*\n){2,}", body, re.M)):
            markdown.append(i)
        # pass-1 placeholders for a quotation it did not copy (Steingaden,
        # St. Georgen: »{{ZITAT|005}}«, »{ZITAT|NNN}«) — the text is in the OCRs
        if re.search(r"\{\{?[A-ZÄÖÜ]{3,}\|[^{}]*\}\}?", s):
            print(f"  PLACEHOLDER  L{i}: pass-1 placeholder — restore the printed text "
                  f"from Transkribus: {s[:70]}")
            found = True
        # a leading space makes MediaWiki show a preformatted box
        if re.match(r"^ +\S", line) and not s.startswith(("|", "!", "{|")):
            print(f"  INDENTED  L{i}: leading space (preformatted on the wiki) — strip it")
            found = True
        # pass 1 wrote measurements as LaTeX (Leeder: »(19,50 × 14,10)«)
        if "<math" in s:
            print(f"  MATH  L{i}: <math> markup — restore the printed form: {s[:80]}")
            found = True
    # Maße printed as several lines/fields but not yet a table (§3.3; Unterigling)
    for m in re.finditer(r"Maße[^:\n]*:(?:''')?(.*?)(?=\n\s*\n|'''[A-ZÄÖÜ][^'\n]{2,40}:'''|^==)",
                         body, flags=re.S | re.M):
        seg = m.group(1)
        dims = re.findall(r"\d+(?:,\d+)?\s*[×xX]\s*\d+(?:,\d+)?", seg)
        if "{|" not in seg and (len(dims) >= 2 or len(re.findall(r"(?:^|\s)[A-Z](?:<sub>[^<]*</sub>)?\s+Höhe\b", seg)) >= 2):
            print(f"  MASSE-TABLE?  {len(dims)} measurements after »Maße:« but no table — "
                  f"build the wikitable (§3.3): {seg.strip()[:70]}")
            found = True
    # Literatur line that lost its ditto dash »–, Der Pfaffenwinkel« (Weilheim St. Pölten)
    lit = re.search(r"^==\s*(?:Quellen und )?Literatur\s*==\s*$(.*?)(?=^==|\Z)",
                    body, flags=re.M | re.S)
    if lit:
        for line in lit.group(1).splitlines():
            if re.match(r"^\*?\s*,", line):
                print(f"  DITTO-DASH  Literatur line starts with »,« — the ditto dash »–,« "
                      f"was lost; restore it from the OCRs: {line.strip()[:60]}")
                found = True
    # the same identifier opening entries in two description sections: two
    # paintings (Nymphenburg Steinerner Saal: A of 1701 and A of 1755) —
    # entities.py marks each per section; check each one's bild/titel
    from entities import repeated_idents
    repeated = repeated_idents(body)
    if repeated:
        secs = sorted({s for v in repeated.values() for s in v}, key=lambda x: body.find(x))
        print(f"  REPEATED-IDENT  {', '.join(repeated)} open entries in several sections "
              f"({' / '.join('»' + x + '«' for x in secs)}) — read as one painting per section "
              "(finalize.py gives each its own template: check every one's titel/bild); "
              "a room label line (»I Vorzimmer«) must become a heading instead")
        found = True
    # an image name that names no crop (Ettal Stadthaus: »Band03-1_chunk006_p001.jpg«,
    # a whole-page name pass 1 made up) — the real crop is an UNUSED-CROP of the page
    for name in sorted(set(re.findall(r"(?:File|Datei):([^|\]\n]+)", body))):
        if not re.search(r"_p\d{3}_img\d{3}\.\w+$", name.strip()):
            print(f"  BAD-FILENAME  {name.strip()}: names no crop — find the real one "
                  "among the page's UNUSED-CROP images (page_images.py)")
            found = True
    # a page Surya failed on: pass 1 then kept raw (often interleaved) Transkribus
    # lines — rebuild that stretch from Transkribus in reading order
    try:
        from find_sources import find_pages, source_paths
        von = int(fields["Originalseitenvon"])
        for cdir, stem, _pr in find_pages(path.parent.name, int(fields["Chunk"]), von,
                                          int(fields.get("Originalseitenbis") or von)):
            src = source_paths(cdir, stem)
            sw = len(re.findall(r"\w{3,}", src["surya"].read_text(encoding="utf-8"))) \
                if src["surya"].exists() else 0
            tw = len(re.findall(r"\w{3,}", src["trkb"].read_text(encoding="utf-8"))) \
                if src["trkb"] and src["trkb"].exists() else 0
            if tw >= 300 and sw < 0.3 * tw:
                print(f"  SURYA-FAILED  {cdir.name}/{stem}: Surya {sw} words, Transkribus {tw} — "
                      "the article's text of this page comes from Transkribus alone (columns "
                      "may be interleaved line by line): check its reading order on the overview")
                found = True
    except (KeyError, ValueError, OSError):
        pass
    if markdown:
        print(f"  MARKDOWN  L{', '.join(map(str, markdown[:12]))}"
              f"{' …' if len(markdown) > 12 else ''}: Markdown from pass 1 (**bold**, »- « "
              "bullets, numbered lists) — use wiki markup, check list numbers against the OCRs")
        found = True
    # a sentence pass 1 wrote twice at a page break (Raisting) — check_support
    # misses it, the words are in the OCR
    prose = re.sub(r"\[\[[^\]]*\]\]|\{\{[^{}]*\}\}|<[^>]+>|'{2,}", " ", body)
    seen: dict[str, int] = {}
    for sent in re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ»])", prose):
        key = " ".join(re.findall(r"\w+", sent.casefold()))
        if len(key.split()) >= 10:
            seen[key] = seen.get(key, 0) + 1
    for key, n in seen.items():
        if n > 1:
            print(f"  DUPLICATE-TEXT  sentence {n}× in the article — pass-1 repeat at a page "
                  f"break? keep the printed one: »{key[:70]}…«")
            found = True
    # the same crop embedded twice: pass 1 hid a dropped crop behind a
    # duplicate name (Ursulinenkloster: p001_img001 under the Orgelempore caption)
    names = re.findall(r"(?:\[\[|^)(?:File|Datei):([^|\]\n]+)", body, flags=re.M)
    for name in sorted({n.strip() for n in names if names.count(n) > 1}):
        print(f"  DUPLICATE-EMBED  {name} embedded {names.count(name)}× — "
              "one copy probably belongs to an UNUSED-CROP of the page")
        found = True
    # crops Surya made on the article's pages that no article embeds
    try:
        from find_sources import find_pages
        band, chunk = path.parent.name, int(fields["Chunk"])
        von = int(fields["Originalseitenvon"])
        bis = int(fields.get("Originalseitenbis") or von)
        used = set()
        # crops already restored in a cleaned neighbour count as used
        roots = [path.parent] + ([target / path.parent.name] if target else [])
        for p in (q for r in roots for q in r.glob("*.wiki")):
            used |= {f.strip() for f in _FILE_RE.findall(p.read_text(encoding="utf-8"))}
        pages = find_pages(band, chunk, von, bis)
        mine = {(cdir.name, stem) for cdir, stem, _p in pages}
        # crops this article embeds from pages outside its printed range
        for f in sorted({f.strip() for f in _FILE_RE.findall(body)}):
            m = re.match(r"(.+_chunk\d+)_(p\d+)_img\d+", f)
            if m and (m[1], m[2]) not in mine:
                print(f"  FOREIGN-CROP  {f} is printed outside this article's pages "
                      f"(S. {von}–{bis}) — does it belong to the neighbour?")
                found = True
        for cdir, stem, _printed in pages:
            page = (cdir / "wiki" / f"{stem}.wiki").read_text(encoding="utf-8")
            for f in sorted({f.strip() for f in _FILE_RE.findall(page)} - used):
                print(f"  UNUSED-CROP  {f} is on {cdir.name}/{stem} but in no article "
                      "of the band — probably dropped by pass 1 (§3.11)")
                found = True
        # pass 1 modernised the authors' spelling (Reisch: »läßt« → »lässt");
        # ocr_diff filters it out when Surya modernised it too
        from find_sources import source_paths
        ocr = ""
        for cdir, stem, _p in pages:
            for key in ("trkb", "surya"):
                src = source_paths(cdir, stem).get(key)
                if src and src.exists():
                    ocr += src.read_text(encoding="utf-8").replace("¬\n", "") + "\n"
        ocr_words = set(re.findall(r"\w+", ocr))
        modern = sorted({w for w in re.findall(r"\w*ss\w*", body)
                         if w not in ocr_words
                         and any(w[:k] + "ß" + w[k + 2:] in ocr_words
                                 for k in range(len(w) - 1) if w[k:k + 2] == "ss")})
        if modern:
            print(f"  MODERN  {', '.join(modern)} — the OCRs print »ß«: pass-1 modernised "
                  "the spelling, restore the printed form (SLIP)")
            found = True
        # whole groups of entries can vanish without a clear ocr_diff BLOCK
        # (Obermeitingen a–c): entry heads Transkribus reads that the article lacks
        lost = _lost_entry_heads(body, pages, _neighbour_text(path, fields))
        if lost:
            print(f"  LOST-ENTRIES?  Transkribus has entry heads the article never names: "
                  f"{', '.join(lost)} — grep Transkribus, restore them if they are this article's")
            found = True
    except (KeyError, ValueError, OSError) as exc:
        print(f"  (crop check skipped: {exc})")
    if not found:
        print("  [OK]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("article", nargs="?", type=Path)
    ap.add_argument("--target", type=Path, help="cleaned tree, to find the next article")
    ap.add_argument("--band")
    ap.add_argument("--list", type=int, metavar="N", help="only list the next N articles")
    ap.add_argument("--out", type=Path, help="scratch dir for page_images.py sheets (parallel runs)")
    args = ap.parse_args()

    if args.article:
        show(args.article, args.target, args.out)
        return
    if not args.target:
        ap.error("give an article or --target")
    todo = pending(args.target, args.band)
    if args.list:
        for _, p in zip(range(args.list), todo):
            print(p.relative_to(ROOT))
        return
    nxt = next(todo, None)
    if nxt is None:
        print("nothing left to clean")
        return
    show(nxt, args.target, args.out)


if __name__ == "__main__":
    main()
