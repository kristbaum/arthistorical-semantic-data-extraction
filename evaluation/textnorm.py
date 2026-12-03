"""Text normalisation shared by the reference and every pipeline stage.

Two levels are applied to *both* sides of a comparison:

* ``strict``  – markup is removed and typographic variants that the reference
  itself does not keep consistent (quote marks, dash lengths, ``×``/``x``,
  Unicode compatibility forms) are folded. Everything else, including
  hyphenation at line ends, counts as an error.
* ``layout`` – additionally re-joins words hyphenated at a line end
  (``Augs-\\nburg`` → ``Augsburg``). This separates layout artefacts of the raw
  recognisers from genuine letter errors.

Image links, galleries and captions are dropped on both sides: the reference
(the online CbDD) uses its own image files and mostly empty captions.
"""

from __future__ import annotations

import html
import re
import unicodedata

_FOLD = str.maketrans(
    {
        "»": '"',
        "«": '"',
        "„": '"',
        "“": '"',
        "”": '"',
        "›": '"',
        "‹": '"',
        "‚": '"',
        "‘": '"',
        "’": '"',
        "'": '"',
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "–": "-",
        "—": "-",
        "―": "-",
        "−": "-",
        "¬": "-",  # Transkribus line-end hyphen
        "×": "x",
        " ": " ",
        " ": " ",
        " ": " ",
        "…": "...",
    }
)

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_GALLERY_RE = re.compile(r"<gallery\b.*?</gallery>", re.DOTALL | re.IGNORECASE)
_FILE_RE = re.compile(
    r"\[\[(?:File|Datei|Bild|Image):[^\[\]]*(?:\[\[[^\[\]]*\]\][^\[\]]*)*\]\]",
    re.IGNORECASE,
)
_ABK_RE = re.compile(r"\{\{Abk\|([^|{}]*)(?:\|[^{}]*)?\}\}")
_ENT_RE = re.compile(r"\{\{(?:Entität|Inschrift)\|([^|{}]*)(?:\|[^{}]*)?\}\}")
_TEMPLATE_RE = re.compile(r"\{\{[^{}]*\}\}")
_WIKILINK_RE = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]")
_EXTLINK_RE = re.compile(r"\[https?://\S+\s*([^\]]*)\]")
_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
_HEADING_RE = re.compile(r"^\s*=+[^=\n].*?=+\s*$", re.MULTILINE)
_HYPHEN_RE = re.compile(r"(\w)-[ \t]*\n[ \t]*([a-zäöüß])")


def strip_markup(text: str) -> str:
    """Wikitext → plain text with line structure preserved."""
    text = _COMMENT_RE.sub("\n", text)
    text = _GALLERY_RE.sub("\n", text)
    text = _FILE_RE.sub("\n", text)
    text = _ABK_RE.sub(r"\1", text)
    text = _ENT_RE.sub(r"\1", text)
    for _ in range(5):  # innermost-first, handles shallow nesting
        new = _TEMPLATE_RE.sub(" ", text)
        if new == text:
            break
        text = new
    text = _WIKILINK_RE.sub(r"\1", text)
    text = _EXTLINK_RE.sub(r"\1", text)
    text = _BR_RE.sub("\n", text)
    text = _TAG_RE.sub("", text)
    text = _HEADING_RE.sub("\n", text)
    lines = []
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith(("{|", "|}", "|-")):
            continue
        if s.startswith(("|", "!")):
            s = s[1:]
        s = s.replace("||", " ").replace("!!", " ")
        s = re.sub(r"^[*#:;]+\s*", "", s)
        lines.append(s)
    text = "\n".join(lines)
    return text.replace("'''", "").replace("''", "")


def normalize(text: str, level: str = "strict", *, markup: bool = True) -> str:
    """Return the comparison form of ``text`` (single spaces, no newlines)."""
    if markup:
        text = strip_markup(text)
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_FOLD)
    if level == "layout":
        text = _HYPHEN_RE.sub(r"\1\2", text)
    elif level != "strict":
        raise ValueError(level)
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> list[str]:
    """Whitespace tokens (punctuation stays attached, as in standard WER)."""
    return text.split()


_KEY_RE = re.compile(r"[^\w]+")


def key(token: str) -> str:
    """Case- and punctuation-insensitive form used for anchoring and flags."""
    return _KEY_RE.sub("", token).lower()
