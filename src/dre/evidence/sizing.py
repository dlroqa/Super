"""Adaptive evidence sizing: stop adding passages when their marginal gain is low (ADR-0012).

``max_evidence_tokens`` is a ceiling. Before this step DRE filled it whenever enough relevant
passages existed, so a simple question received as much text as a complex one. The model-driven
pilot (docs/benchmarks/HOST_PILOT.md) showed that a long tail of weakly relevant passages made
DRE's result larger than what a model reads with conventional tools.

The rule is deterministic and works on the already ranked, diversity-ordered candidates:

* the best passage is always kept;
* a passage scoring at least ``relative_floor`` of the top score is kept;
* the best passage of a new full-text source is kept while fewer than ``min_sources`` sources
  are kept, so sizing never changes whether the profile's source target is met;
* another weaker passage is kept only for a concrete marginal gain, and only if it scores at
  least ``coverage_floor``:
  - it resolves a required fact that no kept passage resolves;
  - it contains a query term that no kept passage contains;
* a passage that conflicts with a kept passage is always kept, whatever its score, so
  contradictions are never removed by sizing (REQ-RANK-004).

Passages are never cut or rewritten here: numbers, dates, negations, qualifiers and provenance
stay intact. The token budget is applied afterwards, as before.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from dre.evidence.coverage import fact_resolved_by
from dre.query.planner import index_terms


class _Passage(Protocol):
    @property
    def text(self) -> str: ...


class Candidate(Protocol):
    @property
    def key(self) -> str: ...
    @property
    def passage(self) -> _Passage: ...
    @property
    def score(self) -> float: ...
    @property
    def snippet_only(self) -> bool: ...
    @property
    def conflicts(self) -> Sequence[object]: ...


@dataclass(frozen=True)
class SizingResult:
    kept: list[int]  # indices into the input, in input order
    omitted: int
    reasons: dict[str, int]  # why weaker passages were kept, for diagnostics


def select(
    candidates: Sequence[Candidate],
    *,
    query: str,
    required_facts: Sequence[str],
    min_sources: int,
    relative_floor: float,
    coverage_floor: float,
    context: Callable[[str], str] | None = None,
) -> SizingResult:
    """Choose which ranked candidates enter token packing. Pure and deterministic."""
    if not candidates:
        return SizingResult([], 0, {})
    top = max(c.score for c in candidates) or 1.0

    def ctx(key: str) -> str:  # the source page's title and host (REG-031)
        return context(key) if context is not None else ""

    qterms = set(index_terms(query))
    covered: set[str] = set()
    facts_left = list(required_facts)
    sources: set[str] = set()
    kept: list[int] = []
    kept_ids: set[int] = set()
    reasons: dict[str, int] = {}

    def keep(i: int, why: str) -> None:
        c = candidates[i]
        kept.append(i)
        kept_ids.add(id(c))
        terms = set(index_terms(c.passage.text))
        covered.update(qterms & terms)
        if not c.snippet_only:
            sources.add(c.key)
        facts_left[:] = [f for f in facts_left if not fact_resolved_by(f, c.passage.text, ctx(c.key))]
        reasons[why] = reasons.get(why, 0) + 1

    for i, c in enumerate(candidates):
        rel = c.score / top
        if not kept:
            keep(i, "top")
        elif rel >= relative_floor:
            keep(i, "relevance")
        elif _conflicts_with_kept(c, candidates, kept_ids):
            keep(i, "conflict")
        elif not c.snippet_only and c.key not in sources and len(sources) < min_sources:
            # independence: the profile's source target must not depend on sizing
            keep(i, "source")
        elif rel < coverage_floor:
            continue
        elif facts_left and any(fact_resolved_by(f, c.passage.text, ctx(c.key)) for f in facts_left):
            keep(i, "fact")
        elif qterms - covered and (qterms - covered) & set(index_terms(c.passage.text)):
            keep(i, "term")
    # a kept passage may conflict with one seen earlier and skipped: keep that one too
    for i, c in enumerate(candidates):
        if id(c) not in kept_ids and _conflicts_with_kept(c, candidates, kept_ids):
            keep(i, "conflict")
    kept.sort()
    return SizingResult(kept, len(candidates) - len(kept), reasons)


def _conflicts_with_kept(c: Candidate, candidates: Sequence[Candidate], kept_ids: set[int]) -> bool:
    if any(id(x) in kept_ids for x in c.conflicts):
        return True
    return any(id(k) in kept_ids and any(x is c for x in k.conflicts) for k in candidates)
