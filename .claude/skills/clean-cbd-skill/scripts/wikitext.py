"""Shared wikitext helpers for the clean-cbd scripts.

`shown_text()` turns the skill's inline templates back into the text as
printed, so every check (preservation, support, consensus, chronograms)
compares like with like:

    {{Abk|LHs}}                      -> LHs
    {{Abk|key|shown}}                -> shown
    {{Entität|A<sub>1</sub>|rolle=…}} -> A<sub>1</sub>
    {{Inschrift|QUIS / UT DEUS}}     -> QUIS / UT DEUS

Nested templates (»{{Entität|{{Abk|LHs}}|rolle=Raum}}«,
»'''{{Entität|{{Inschrift|LEMMA}}|…}}'''«) are unwrapped innermost first.
"""

from __future__ import annotations

import re

ABK_RE = re.compile(r"\{\{Abk\|([^{}|]*)(?:\|([^{}|=]*))?[^{}]*\}\}")
# templates whose first parameter is the shown text (old Entität names included)
SHOWN_RE = re.compile(
    r"\{\{(?:Entität|StructuredData|DynamicInfoPopover|Inschrift)\|(?:1=)?([^{}|]*)(?:\|[^{}]*)?\}\}"
)
# one {{Inschrift|…}} with its parameters: group 1 = text, group 2 = params
INSCHRIFT_RE = re.compile(r"\{\{Inschrift\|(?:1=)?([^{}|]*)((?:\|[^{}|]*)*)\}\}")


def shown_text(text: str) -> str:
    """Replace {{Abk}}, {{Entität}} and {{Inschrift}} by their shown text."""
    for _ in range(4):
        new = ABK_RE.sub(lambda m: m.group(2) or m.group(1), text)
        new = SHOWN_RE.sub(r"\1", new)
        if new == text:
            break
        text = new
    return text
