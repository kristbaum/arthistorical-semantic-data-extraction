"""Locate a reference segment in a stage text and measure the edit distance.

The reference is re-ordered relative to the print (sections moved, sources
listed earlier), so the stage text cannot be aligned as a whole. Instead every
reference segment is located on its own:

1. **anchor** – word trigrams (case/punctuation-insensitive) shared by segment
   and stage vote for a start position; the densest cluster wins.
2. **refine** – start and end token of the stage window are moved (coordinate
   descent over ±20 % of the segment length) to minimise the character-level
   Levenshtein distance. This approximates a semi-global ("infix") alignment:
   the whole reference must be matched, the stage may contain extra text
   before and after.

A segment without any anchor in a stage counts as completely deleted there.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from rapidfuzz.distance import Levenshtein
from sources import Haystack
from textnorm import key, tokens

MAX_ANCHOR_FREQ = 40
BIN = 8


@dataclass
class Match:
    char_dist: int
    ref_chars: int
    word_dist: int
    ref_words: int
    hyp: str
    tok_start: int  # in haystack; -1 if not found
    tok_end: int

    @property
    def cer(self) -> float:
        return self.char_dist / max(self.ref_chars, 1)


class Locator:
    def __init__(self, hs: Haystack, n: int = 3):
        self.hs = hs
        self.n = n
        idx: dict[tuple[str, ...], list[int]] = defaultdict(list)
        k = hs.keys
        for i in range(len(k) - n + 1):
            gram = tuple(k[i : i + n])
            if all(gram):
                idx[gram].append(i)
        self.index = {g: p for g, p in idx.items() if len(p) <= MAX_ANCHOR_FREQ}

    def _votes(self, seg_keys: list[str]) -> list[int]:
        offsets: list[int] = []
        n = self.n
        for i in range(len(seg_keys) - n + 1):
            for p in self.index.get(tuple(seg_keys[i : i + n]), ()):
                offsets.append(p - i)
        return offsets

    def locate(self, seg_keys: list[str]) -> int | None:
        offsets = self._votes(seg_keys)
        if not offsets:
            return None
        bins = Counter(o // BIN for o in offsets)
        best = max(
            bins, key=lambda b: bins[b] + bins.get(b - 1, 0) + bins.get(b + 1, 0)
        )
        near = sorted(o for o in offsets if abs(o // BIN - best) <= 1)
        return near[len(near) // 2]

    def match(self, ref: str) -> Match:
        ref_toks = tokens(ref)
        n = len(ref_toks)
        start = self.locate([key(t) for t in ref_toks])
        if start is None:
            return Match(len(ref), len(ref), n, n, "", -1, -1)
        toks = self.hs.toks
        N = len(toks)
        m = max(6, n // 5)

        def text(s: int, e: int) -> str:
            return " ".join(toks[s:e])

        def dist(s: int, e: int) -> int:
            return Levenshtein.distance(ref, text(s, e)) if e > s else len(ref)

        s = min(max(start, 0), N - 1)
        e = min(max(start + n, s + 1), N)
        best = dist(s, e)
        for _ in range(3):
            improved = False
            for cand in range(max(0, s - m), min(e, s + m + 1)):
                d = dist(cand, e)
                if d < best:
                    best, s, improved = d, cand, True
            for cand in range(max(s + 1, e - m), min(N, e + m) + 1):
                d = dist(s, cand)
                if d < best:
                    best, e, improved = d, cand, True
            if not improved:
                break
        hyp = text(s, e)
        return Match(
            best, len(ref), Levenshtein.distance(ref_toks, toks[s:e]), n, hyp, s, e
        )


def word_alignment(ref: str, hyp: str) -> list[tuple[str | None, bool]]:
    """For each reference word: (aligned hypothesis text or None, clean).

    ``clean`` marks a 1:1 correspondence whose neighbouring alignment blocks
    are exact matches – only there may a hypothesis word replace the
    reference word (tokenisation differences such as »LHs Bilder« vs
    »LHs-Bilder« produce 1:1 substitutions next to an insertion/deletion).
    """
    r, h = tokens(ref), tokens(hyp)
    out: list[tuple[str | None, bool]] = [(None, False)] * len(r)
    ops = list(Levenshtein.opcodes(r, h))
    for n, op in enumerate(ops):
        tag, i1, i2, j1, j2 = (
            op.tag,
            op.src_start,
            op.src_end,
            op.dest_start,
            op.dest_end,
        )
        if tag == "equal":
            for k in range(i2 - i1):
                out[i1 + k] = (h[j1 + k], True)
        elif tag == "replace" and i2 - i1 == j2 - j1:
            isolated = all(
                ops[m].tag == "equal" for m in (n - 1, n + 1) if 0 <= m < len(ops)
            )
            for k in range(i2 - i1):
                out[i1 + k] = (h[j1 + k], isolated)
        elif tag == "replace":
            joined = " ".join(h[j1:j2])
            for k in range(i1, i2):
                out[k] = (joined, False)
    return out
