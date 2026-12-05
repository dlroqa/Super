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
from collections.abc import Iterable

from dre.query.planner import tokens

SIMHASH_BITS = 64
NEAR_DUP_HAMMING = 3
PASSAGE_NEAR_DUP_JACCARD = 0.85


def _h64(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


def simhash(text: str) -> int:
    toks = tokens(text)
    shingles: Iterable[str] = (
        (" ".join(toks[i : i + 3]) for i in range(len(toks) - 2)) if len(toks) >= 3 else toks
    )
    v = [0] * SIMHASH_BITS
    for sh in shingles:
        h = _h64(sh)
        for bit in range(SIMHASH_BITS):
            v[bit] += 1 if (h >> bit) & 1 else -1
    out = 0
    for bit in range(SIMHASH_BITS):
        if v[bit] > 0:
            out |= 1 << bit
    return out


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def near_duplicate(a: int, b: int, threshold: int = NEAR_DUP_HAMMING) -> bool:
    return hamming(a, b) <= threshold


def passage_jaccard(a: str, b: str) -> float:
    sa, sb = set(tokens(a)), set(tokens(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)
