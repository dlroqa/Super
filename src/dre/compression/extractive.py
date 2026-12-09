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


# A sentence that qualifies its neighbour (negation, condition, exception, contrast,
# scope restriction) is kept together with the sentence it qualifies, even when it shares
# no query term: dropping "This price does not apply in the EU." after keeping
# "The Pro plan costs $20." would change the meaning (INV-009, REG-006).
_QUALIFIER = re.compile(
    r"^\W*(however|but|except|unless|only|although|though|provided|note|notably|otherwise|"
    r"excluding|including|instead|if|when|whereas|while|this|these|that|those|it|they|such)\b"
    r"|\b(not|no|never|none|cannot|can't|won't|doesn't|don't|isn't|aren't|without|except|unless|"
    r"only if|provided that|subject to|excluding|limited to|at most|at least|up to|deprecated|"
    r"until|before|after)\b",
    re.IGNORECASE,
)


def _is_qualifier(sentence: str) -> bool:
    return bool(_QUALIFIER.search(sentence))


def compress_passage(passage: str, query_terms: list[str], *, max_chars: int) -> str | None:
    """Keep only sentences that mention query terms (verbatim, in original order).

    Sentences that qualify a kept sentence (the following sentence when it carries a
    negation, condition, exception or anaphoric reference) are kept with it. Tables are
    precision-sensitive and are never compressed. A leading heading line is kept.

    Returns None when compression would not help (nothing relevant, or nothing removed),
    or the result still exceeds ``max_chars``.
    """
    lines = passage.split("\n")
    if sum(1 for ln in lines if ln.lstrip().startswith("|")) >= 2:
        return None  # table: rows are meaningless without header/units; keep intact
    qt = set(query_terms)
    segments: list[str] = []
    for line in lines:
        segments.extend(split_sentences(line))
    if len(segments) <= 1:
        return None
    keep = [bool(qt & set(content_terms(s))) for s in segments]
    if not any(keep):
        return None
    for i in range(1, len(segments)):  # forward-attach qualifiers (single pass, bounded)
        if keep[i - 1] and not keep[i] and _is_qualifier(segments[i]):
            keep[i] = True
    if len(lines) > 1 and segments[0] == lines[0].strip() and not lines[0].rstrip().endswith((".", "!", "?")):
        keep[0] = True  # heading line gives the passage its subject
    if all(keep):
        return None
    out = OMISSION.join(s for s, k in zip(segments, keep, strict=True) if k)
    return out if len(out) <= max_chars else None


def integrity_reference(source_text: str) -> tuple[str, frozenset[str]]:
    """The normalized source and its numerals, for :func:`verify_integrity` (computed once per
    source when several passages of one document are checked)."""
    return _norm(source_text), frozenset(_NUMERIC.findall(source_text))


def verify_integrity(
    passage: str, source_text: str, *, reference: tuple[str, frozenset[str]] | None = None
) -> bool:
    """Every verbatim segment must occur in the source and introduce no new numerals.

    ``reference``, if given, is ``integrity_reference(source_text)``; the result is the same."""
    src, src_numbers = reference if reference is not None else integrity_reference(source_text)
    for line in passage.split("\n"):
        for seg in line.split(OMISSION.strip()):
            seg = seg.strip()
            if seg and _norm(seg) not in src:
                return False
    return set(_NUMERIC.findall(passage)) <= src_numbers
