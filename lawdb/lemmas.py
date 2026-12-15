"""Eesti keele lemmatiseerimine otsinguks (EstNLTK / Vabamorf)."""
from __future__ import annotations

import re

_WORD = re.compile(r"\w+", re.UNICODE)


class Lemmatizer:
    """Lemmatiseerib teksti. Liitsõnadest lisatakse indekseerimisel ka osad
    (võlaõigusseadus -> võlaõigusseadus võla õigus seadus), päringus mitte."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, bool], str] = {}

    @staticmethod
    def _analyse(text: str):
        from estnltk import Text  # aeglane import, laisalt
        return Text(text).tag_layer(["morph_analysis"]).morph_analysis

    def lemmatize(self, text: str, parts: bool = True) -> str:
        if not text or not text.strip():
            return ""
        key = (text, parts)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        out: list[str] = []
        for span in self._analyse(text):
            lemma = span.lemma[0] if span.lemma else span.text
            lemma = lemma.lower()
            if not _WORD.search(lemma):
                continue  # kirjavahemärk
            out.append(lemma)
            if parts:
                roots = span.root_tokens[0] if span.root_tokens else []
                if len(roots) > 1:
                    out.extend(r.lower() for r in roots if len(r) >= 3 and r.lower() != lemma)
        res = " ".join(out)
        self._cache[key] = res
        return res

    def query_terms(self, query: str) -> str:
        """Päringu lemmad (ilma liitsõnaosadeta), valmis `plainto_tsquery('simple', ...)` jaoks."""
        return self.lemmatize(query, parts=False)
