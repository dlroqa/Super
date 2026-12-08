"""Document/passage deduplication and syndication lineage (MASTER "Evidence and compression").

* exact document duplicates: SHA-256 of extracted text
* near-duplicate documents (syndication): 64-bit SimHash over word 3-shingles
* passage duplicates: normalized paragraph hash, then lexical Jaccard for near-duplicates

Duplicates are not silently discarded: lineage is retained and disclosed in the packet's
``limitations`` (e.g. "e2 also appears in s4, s5 (syndicated/duplicate)"), keeping the
versioned evidence contract unchanged.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from dre.query.planner import tokens

SIMHASH_BITS = 64
NEAR_DUP_HAMMING = 3
PASSAGE_NEAR_DUP_JACCARD = 0.85


def _h64(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


def simhash(text: str) -> int:
    """64-bit SimHash over word 3-shingles.

    Equivalent to summing +1/-1 per bit for every shingle, but each distinct shingle is hashed
    once and counted per byte (8 table updates instead of 64 bit operations; REG-030).
    """
    toks = tokens(text)
    shingles: Iterable[str] = (
        (" ".join(toks[i : i + 3]) for i in range(len(toks) - 2)) if len(toks) >= 3 else toks
    )
    counts = Counter(shingles)
    total = sum(counts.values())
    tables = [[0] * 256 for _ in range(SIMHASH_BITS // 8)]
    for sh, n in counts.items():
        h = _h64(sh)
        for i in range(SIMHASH_BITS // 8):
            tables[i][(h >> (8 * i)) & 0xFF] += n
    out = 0
    for i, table in enumerate(tables):
        for b in range(8):
            ones = sum(c for value, c in enumerate(table) if c and (value >> b) & 1)
            if 2 * ones - total > 0:  # (+1 per set bit) + (-1 per clear bit) > 0
                out |= 1 << (8 * i + b)
    return out


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def near_duplicate(a: int, b: int, threshold: int = NEAR_DUP_HAMMING) -> bool:
    return hamming(a, b) <= threshold


def passage_jaccard(a: str, b: str) -> float:
    return set_jaccard(frozenset(tokens(a)), frozenset(tokens(b)))


def token_set(text: str) -> frozenset[str]:
    return frozenset(tokens(text))


def set_jaccard(sa: frozenset[str], sb: frozenset[str], *, at_least: float = 0.0) -> float:
    """Jaccard similarity of precomputed token sets.

    With ``at_least`` > 0, pairs whose sizes alone make that similarity impossible
    (``min/max < at_least``) return 0.0 without computing the intersection.
    """
    if not sa or not sb:
        return 0.0
    small, big = sorted((len(sa), len(sb)))
    if small < at_least * big:
        return 0.0
    return len(sa & sb) / len(sa | sb)


# --------------------------------------------------------------------------- conflicts
# Near-duplicate passages that differ in a number, date, version, unit-bearing value or
# negation are NOT the same evidence: they may be a correction, an update or a genuine
# disagreement between sources. They are kept side by side and flagged (REG-007).
_NEGATIONS = frozenset(
    {"not", "no", "never", "none", "cannot", "without", "neither", "nor", "unsupported", "deprecated"}
)
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_CONTRACTION = re.compile(r"\b\w+n't\b", re.IGNORECASE)


def critical_signature(text: str) -> tuple[frozenset[str], frozenset[str]]:
    """(numbers, negation markers) - the facts that must not be merged away."""
    nums = frozenset(n.replace(",", "") for n in _NUM.findall(text))
    words = {w.casefold() for w in re.findall(r"[A-Za-z']+", text)}
    negs = frozenset((words & _NEGATIONS) | {m.casefold() for m in _CONTRACTION.findall(text)})
    return nums, negs


def conflicting(a: str, b: str) -> bool:
    """True when two (near-identical) passages disagree on numbers or negation."""
    return critical_signature(a) != critical_signature(b)


# ------------------------------------------------------------------- syndication origin
_ATTRIBUTION = re.compile(
    r"\b(syndicated from|originally (?:published|appeared)|republished (?:from|with permission)|"
    r"reprinted (?:from|with permission)|this (?:article|story|post) (?:first )?appeared|"
    r"via\s+\w|source:\s*\w|courtesy of)",
    re.IGNORECASE,
)


def declares_copy(text: str) -> bool:
    """The document says of itself that it reproduces another publisher's content."""
    head = text[:2000]
    return bool(_ATTRIBUTION.search(head))


@dataclass(frozen=True)
class DocSignals:
    url: str  # canonical url
    text: str
    declared_canonical: str | None
    published_at: datetime | None
    rank_score: float


def origin_order(members: list[DocSignals]) -> list[DocSignals]:
    """Order a cluster of duplicate documents, most likely *origin* first.

    Publication timestamps alone are not trusted (copies are often re-dated, or dated
    when the original is not). Signals, strongest first:

    1. inbound canonical: other copies' ``rel=canonical`` names this document;
    2. the document does not declare a canonical elsewhere;
    3. the document does not describe itself as syndicated/republished;
    4. earliest publication date - only when *every* member is dated, so an undated
       original never loses to a dated copy on the date alone;
    5. higher retrieval rank, then URL (stable).
    """
    urls = {m.url for m in members}
    inbound = {u: sum(1 for m in members if m.declared_canonical == u and m.url != u) for u in urls}
    all_dated = all(m.published_at is not None for m in members)

    def key(m: DocSignals) -> tuple[int, int, int, str, float, str]:
        points_elsewhere = m.declared_canonical is not None and m.declared_canonical != m.url
        date = m.published_at.isoformat() if (all_dated and m.published_at) else ""
        return (
            -inbound[m.url],
            int(points_elsewhere),
            int(declares_copy(m.text)),
            date,
            -m.rank_score,
            m.url,
        )

    return sorted(members, key=key)
