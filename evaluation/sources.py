"""Reference segments and pipeline-stage texts.

Reference
    The online CbDD (deckenmalerei.eu, "Modul 0") re-publishes some articles of
    the printed corpus as hand-checked full texts. They carry the note "Dieser
    Text wurde bereits im Band des Vorgängerprojekts veröffentlicht". These are
    the only full-text reference available; all lie in Bd. 3/1, 3/2 and 4.

Stages
    Page stages are read per PDF page from ``data/extracted`` and concatenated
    per band in reading order (band → chunk → page); article stages are read
    from a ``{Band}/{Lemma}.wiki`` tree (``data/formatted``, ``data/pass2``,
    ``data/cleaned-with-skill-v2`` …).
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from textnorm import key, normalize, tokens

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from articles.helpers import band_chunk_key, parse_article_file

EXTRACTED = REPO / "data" / "extracted"
DEFAULT_GT_DIR = REPO.parent / "DeckenmalereiWiki" / "output"
REFERENCE_DIR = Path(__file__).resolve().parent / "reference"

# Online-CbDD article → printed volume it reprints (pages for documentation).
REFERENCE_ARTICLES: dict[str, tuple[str, str]] = {
    "Hohenbrunn,_Pfarrkirche_St_Stephan.wiki": ("Band03-1", "127–130"),
    "München,_St_Johann_Nepomuk,_sog_Asamkirche.wiki": ("Band03-1", "37–52"),
    "München,_Residenz.wiki": ("Band03-2", "19–351"),
    "München,_Schloss_Nymphenburg,_Hauptschloss.wiki": ("Band03-2", "354–396"),
    "München,_Schloss_Nymphenburg,_Pagodenburg.wiki": ("Band03-2", "401–409"),
    "München,_Schloss_Nymphenburg,_Badenburg.wiki": ("Band03-2", "410–416"),
    "München,_Schloss_Nymphenburg,_Magdalenenklause.wiki": ("Band03-2", "417–420"),
    "München,_Schloss_Nymphenburg,_Amalienburg.wiki": ("Band03-2", "421–423"),
    "München,_Schloss_Nymphenburg,_Klosterkirche_der_Chorfrauen_von_Notre_Dame.wiki": (
        "Band03-2",
        "425",
    ),
    "Grafrath,_Wallfahrts_und_Klosterkirche_St_Rasso.wiki": ("Band04", "140–148"),
}

# Paragraphs added by the online edition, not part of the printed text.
_BOILERPLATE = re.compile(
    r"^(Dieses Objekt ist noch in Bearbeitung"
    r"|Dieser Text wurde bereits im Band"
    r"|Siehe hierzu"
    r"|Zudem finden sich in den Originalpublikationen"
    r"|\[https?://)"
    r"|in: Bauer, Hermann/Rupprecht, Bernhard"
)
_HEADING_LINE = re.compile(r"^\s*=+[^=].*=+\s*$")
MIN_SEGMENT_WORDS = 3


@dataclass
class Segment:
    id: str
    article: str
    band: str
    heading: str
    text: str  # normalised (strict == layout for the reference: no line breaks)


def _paragraph_blocks(wikitext: str) -> list[tuple[str, list[str]]]:
    """Split into (heading, [paragraph, …]) blocks; drops the modern lead text."""
    blocks: list[tuple[str, list[str]]] = []
    heading, paras, buf = None, [], []

    def flush_para() -> None:
        if buf:
            paras.append("\n".join(buf))
            buf.clear()

    for line in wikitext.split("\n"):
        if _HEADING_LINE.match(line):
            flush_para()
            if heading is not None:
                blocks.append((heading, paras))
            heading, paras = line.strip("= \t"), []
        elif not line.strip():
            flush_para()
        else:
            buf.append(line)
    flush_para()
    if heading is not None:
        blocks.append((heading, paras))
    return blocks  # text before the first heading (modern summary) is dropped


def extract_reference(gt_dir: Path) -> list[Segment]:
    """One segment per reference paragraph (>= MIN_SEGMENT_WORDS words).

    Paragraphs are not merged: the online edition moved blocks (e.g. sources)
    relative to the print, and a merged segment could straddle such a move.
    Shorter paragraphs are mostly bare labels ("Auftraggeber:").
    """
    segments: list[Segment] = []
    for fname, (band, _pages) in REFERENCE_ARTICLES.items():
        text = (gt_dir / fname).read_text(encoding="utf-8")
        article = fname.removesuffix(".wiki").replace("_", " ")
        n = 0
        for heading, paras in _paragraph_blocks(text):
            for para in paras:
                if _BOILERPLATE.search(para.strip()):
                    continue
                plain = normalize(para)
                if len(tokens(plain)) < MIN_SEGMENT_WORDS or _BOILERPLATE.search(plain):
                    continue
                n += 1
                segments.append(
                    Segment(f"{article}#{n:04d}", article, band, heading, plain)
                )
    return segments + extract_manual_reference()


def extract_manual_reference() -> list[Segment]:
    """Hand transcriptions of sampled scans (see sample_pages.py), if any."""
    segments: list[Segment] = []
    for path in sorted((REFERENCE_DIR / "manual").glob("*.txt")):
        scan = path.stem
        band = scan.split("_chunk")[0]
        paras = re.split(r"\n\s*\n", path.read_text(encoding="utf-8"))
        n = 0
        for para in paras:
            plain = normalize(para, markup=False)
            if len(tokens(plain)) >= MIN_SEGMENT_WORDS:
                n += 1
                segments.append(
                    Segment(
                        f"manual:{scan}#{n:04d}", f"manual: {scan}", band, "", plain
                    )
                )
    return segments


def save_reference(segments: list[Segment], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for s in segments:
            fh.write(json.dumps(s.__dict__, ensure_ascii=False) + "\n")


def load_reference(path: Path) -> list[Segment]:
    with path.open(encoding="utf-8") as fh:
        return [Segment(**json.loads(line)) for line in fh if line.strip()]


# --------------------------------------------------------------------------
# Stage texts
# --------------------------------------------------------------------------


@dataclass
class Haystack:
    """One stage's text for one band, normalised and tokenised."""

    stage: str
    band: str
    level: str
    toks: list[str] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    # (unit label, first token, end token) – unit = PDF page or article
    units: list[tuple[str, int, int]] = field(default_factory=list)

    def add_unit(self, label: str, raw: str, *, markup: bool = True) -> None:
        t = tokens(normalize(raw, self.level, markup=markup))
        if (
            self.level == "layout"
            and t
            and self.toks
            and self.toks[-1].endswith("-")
            and t[0][:1].islower()
        ):  # word hyphenated across a page break
            self.toks[-1] = self.toks[-1][:-1] + t.pop(0)
            self.keys[-1] = key(self.toks[-1])
        start = len(self.toks)
        self.toks.extend(t)
        self.keys.extend(key(x) for x in t)
        self.units.append((label, start, len(self.toks)))

    def unit_at(self, tok: int) -> str:
        for label, a, b in self.units:
            if a <= tok < b:
                return label
        return ""


def _page_num(path: Path) -> int:
    m = re.search(r"p(\d+)\.(?:wiki|txt)$", path.name)
    return int(m.group(1)) if m else -1


# page-stage name → (subdirectory, glob, contains wiki markup?)
PAGE_STAGES: dict[str, tuple[str, str, bool]] = {
    "Transkribus": ("add_txt", "*.txt", False),
    "Surya": ("wiki", "p*.wiki", True),
    "LLM merge (pass 1)": ("pass1", "p*.wiki", True),
}


def iter_band_pages(band: str, subdir: str, pattern: str):
    chunks = sorted(
        (d for d in EXTRACTED.glob(f"{band}_chunk*") if d.is_dir()), key=band_chunk_key
    )
    for chunk in chunks:
        for page in sorted((chunk / subdir).glob(pattern), key=_page_num):
            yield f"{chunk.name}_p{_page_num(page):03d}", page


def page_haystack(stage: str, band: str, level: str) -> Haystack:
    subdir, pattern, markup = PAGE_STAGES[stage]
    hs = Haystack(stage, band, level)
    for label, path in iter_band_pages(band, subdir, pattern):
        # Transkribus running headers and page numbers stay in: they are
        # genuine output of the recogniser that a reader would have to remove.
        hs.add_unit(label, path.read_text(encoding="utf-8"), markup=markup)
    return hs


def article_haystack(stage: str, root: Path, band: str, level: str) -> Haystack:
    hs = Haystack(stage, band, level)
    for path in sorted((root / band).glob("*.wiki")):
        text = path.read_text(encoding="utf-8")
        _tpl, _fields, body = parse_article_file(text)
        hs.add_unit(path.stem, body)
    return hs
