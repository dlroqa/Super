"""Extractive compression, token estimation and integrity checks (INV-009).

Baseline compression is purely extractive: a compressed passage is a subsequence of
*verbatim* sentences from the source passage, joined by an explicit omission marker
``" [...] "``. Nothing is paraphrased, so numbers, dates, names, versions, currency,
units, negations, qualifiers and quotations inside kept sentences are preserved by
construction. ``verify_integrity`` re-checks this against the source text and the
pipeline drops (and discloses) any passage that fails. LLMLingua-2 is not used (optional,
off by default, not installed in the baseline).

Token counting: no model-specific tokenizer is bundled, so a conservative estimate is
used (UTF-8 bytes / 3, rounded up) over the ENTIRE serialized result, including
metadata. This over-estimates typical English BPE token counts (~4 chars/token) and is
disclosed in the packet limitations.
"""

from __future__ import annotations

import math
import re

from dre.evidence.extraction import split_sentences
from dre.query.planner import content_terms

OMISSION = " [...] "
ESTIMATE_DISCLOSURE = "Token counts are conservative estimates (UTF-8 bytes/3) of the whole result."
_NUMERIC = re.compile(r"\d[\d,.]*\d|\d")


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text.encode("utf-8")) / 3)


def _norm(s: str) -> str:
    return " ".join(s.split())


def compress_passage(passage: str, query_terms: list[str], *, max_chars: int) -> str | None:
    """Keep only sentences that mention query terms (verbatim, in original order).

    Returns None when compression would not help (nothing relevant, or nothing removed),
    or the result still exceeds ``max_chars``.
    """
    qt = set(query_terms)
    segments: list[str] = []
    for line in passage.split("\n"):
        segments.extend(split_sentences(line))
    if len(segments) <= 1:
        return None
    kept = [s for s in segments if qt & set(content_terms(s))]
    if not kept or len(kept) == len(segments):
        return None
    out = OMISSION.join(kept)
    return out if len(out) <= max_chars else None


def verify_integrity(passage: str, source_text: str) -> bool:
    """Every verbatim segment must occur in the source and introduce no new numerals."""
    src = _norm(source_text)
    src_numbers = set(_NUMERIC.findall(source_text))
    for line in passage.split("\n"):
        for seg in line.split(OMISSION.strip()):
            seg = seg.strip()
            if seg and _norm(seg) not in src:
                return False
    return set(_NUMERIC.findall(passage)) <= src_numbers
