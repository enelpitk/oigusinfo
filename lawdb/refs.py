"""Ristviidete tuvastus tavatekstist ("käesoleva seaduse § 42 lõike 3 punktis 14")."""
from __future__ import annotations

import re
from dataclasses import dataclass

SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_SUP_TO_DIGIT = {c: str(i) for i, c in enumerate(SUP)}
NUM = rf"\d+[{SUP}]*"
LG = r"(?:lõi(?:ke|kes|kest|kega|get|getes|gete|ge)|lg)"
PT = r"(?:punkt(?:i|is|ist|iga|e|ides|id)?)"
LETTERS = "A-ZÕÄÖÜŠŽa-zõäöüšž"

MAIN = re.compile(
    rf"(?P<sect>§§?)(?:-\w+)?\s*(?P<nums>{NUM}(?:\s*(?:,|ja|ning|kuni)\s*{NUM})*)"
    rf"(?:\s+{LG}\s+(?P<lg>{NUM}))?"
    rf"(?:\s+{PT}\s+(?P<pt>{NUM}))?"
)
REL = re.compile(rf"(?<![\w§]){LG}\s+(?P<lg>{NUM})(?:\s+{PT}\s+(?P<pt>{NUM}))?")
THIS_ACT = re.compile(r"käesoleva\s+(?:seaduse|seadustiku)\s*$", re.I)
EXTERNAL = re.compile(
    rf"((?:[A-ZÕÄÖÜŠŽ][{LETTERS}\-]*\s+){{0,4}}[{LETTERS}\-]*(?:seadus|seadustik|määrus|konventsioon|direktiiv)\w*)\s*$"
)


@dataclass
class Ref:
    span_start: int
    span_end: int
    raw_text: str
    same_act: bool            # True = viitab samale aktile
    act_hint: str | None      # nt 'Vabariigi Valitsuse seaduse', kui teine akt
    cite_key: str
    kind: str                 # paragrahv / loige / alampunkt
    confidence: float


def _norm(num: str) -> str:
    digits = "".join(c for c in num if c.isdigit() and c not in _SUP_TO_DIGIT)
    sup = "".join(_SUP_TO_DIGIT[c] for c in num if c in _SUP_TO_DIGIT)
    return digits + (f"_{sup}" if sup else "")


def _key(par: str | None, lg: str | None, pt: str | None) -> tuple[str, str]:
    parts = []
    if par:
        parts.append("p" + _norm(par))
    if lg:
        parts.append("l" + _norm(lg))
    if pt:
        parts.append("pt" + _norm(pt))
    kind = "alampunkt" if pt else "loige" if lg else "paragrahv"
    return "/".join(parts), kind


def extract_refs(text: str, current_par_key: str | None = None) -> list[Ref]:
    """Leiab sätteviited. `current_par_key` (nt 'p42') lubab suhtelisi viiteid ('lõikes 2')."""
    refs: list[Ref] = []
    covered: list[tuple[int, int]] = []

    for m in MAIN.finditer(text):
        window = text[max(0, m.start() - 90): m.start()]
        same, hint, conf = True, None, 0.95
        if not THIS_ACT.search(window):
            ext = EXTERNAL.search(window)
            if ext:
                same, hint, conf = False, ext.group(1).strip(), 0.8
        nums = re.findall(NUM, m.group("nums"))
        if m.group("sect") == "§§" and len(nums) > 1:
            targets = [(n, None, None) for n in nums]
        else:
            targets = [(nums[0], m.group("lg"), m.group("pt"))]
        for par, lg, pt in targets:
            key, kind = _key(par, lg, pt)
            refs.append(Ref(m.start(), m.end(), m.group(0), same, hint, key, kind, conf))
        covered.append((m.start(), m.end()))

    if current_par_key:
        for m in REL.finditer(text):
            if any(a <= m.start() < b for a, b in covered):
                continue
            before = text[max(0, m.start() - 40): m.start()].lower()
            if "artikli" in before or "artikkel" in before or "direktiiv" in before:
                continue
            key = current_par_key + "/" + _key(None, m.group("lg"), m.group("pt"))[0]
            kind = "alampunkt" if m.group("pt") else "loige"
            refs.append(Ref(m.start(), m.end(), m.group(0), True, None, key, kind, 0.6))

    refs.sort(key=lambda r: r.span_start)
    return refs
