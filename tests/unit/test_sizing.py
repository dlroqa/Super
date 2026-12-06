"""Adaptive evidence sizing (ADR-0012): pure selection rules."""

from __future__ import annotations

from dataclasses import dataclass, field

from dre.evidence.sizing import select


@dataclass
class P:
    text: str


@dataclass
class C:
    key: str
    passage: P
    score: float
    snippet_only: bool = False
    conflicts: list[C] = field(default_factory=list)


def run(
    cands: list[C], query: str = "quillon release date", facts: tuple[str, ...] = (), min_sources: int = 1
) -> list[int]:
    return select(
        cands,
        query=query,
        required_facts=list(facts),
        min_sources=min_sources,
        relative_floor=0.3,
        coverage_floor=0.1,
    ).kept


def test_keeps_top_and_relevant_drops_tail() -> None:
    cands = [
        C("a", P("Quillon release date was 3 June 2025."), 1.0),
        C("a", P("Quillon release notes list the date."), 0.5),
        C("a", P("Quillon indexing is fast."), 0.2),  # no new query term
        C("a", P("Unrelated filler about quillon."), 0.05),
    ]
    assert run(cands) == [0, 1]


def test_weak_passage_kept_for_new_query_term_but_not_below_coverage_floor() -> None:
    cands = [
        C("a", P("Quillon was released."), 1.0),
        C("a", P("The date: 3 June 2025."), 0.2),  # adds "date"
        C("a", P("Another date mention."), 0.05),  # below coverage floor
    ]
    assert run(cands) == [0, 1]


def test_weak_passage_kept_when_it_resolves_a_required_fact() -> None:
    cands = [
        C("a", P("Quillon 4.2 release notes."), 1.0),
        C("b", P("Peak memory use fell by 18% in Quillon 4.2."), 0.15),
    ]
    kept = run(cands, query="Quillon 4.2 release notes", facts=("peak memory",))
    assert kept == [0, 1]


def test_sources_kept_until_profile_target_whatever_their_score() -> None:
    cands = [
        C("a", P("Quillon release date 3 June 2025."), 1.0),
        C("a", P("More Quillon release date text."), 0.9),
        C("b", P("Something else entirely."), 0.02),
        C("c", P("Snippet text."), 0.02, snippet_only=True),  # snippets are not sources
        C("d", P("Yet another page."), 0.01),
    ]
    assert run(cands, min_sources=3) == [0, 1, 2, 4]
    assert run(cands, min_sources=1) == [0, 1]


def test_contradictions_are_never_dropped() -> None:
    kept_one = C("a", P("Quillon supports Python 3.9."), 1.0)
    conflicting = C("b", P("Quillon does not support Python 3.9."), 0.01)
    kept_one.conflicts.append(conflicting)
    assert run([kept_one, conflicting]) == [0, 1]
    # and in the other direction: the weak passage lists the strong one
    a = C("a", P("Quillon supports Python 3.9."), 1.0)
    b = C("b", P("Quillon does not support Python 3.9."), 0.01, conflicts=[a])
    assert run([a, b]) == [0, 1]


def test_deterministic_and_reports_reasons() -> None:
    cands = [C("a", P(f"quillon release {i}"), 1.0 / (i + 1)) for i in range(8)]
    r1 = select(
        cands,
        query="quillon release",
        required_facts=[],
        min_sources=1,
        relative_floor=0.3,
        coverage_floor=0.1,
    )
    r2 = select(
        cands,
        query="quillon release",
        required_facts=[],
        min_sources=1,
        relative_floor=0.3,
        coverage_floor=0.1,
    )
    assert r1 == r2
    assert r1.kept == [0, 1, 2]  # 1/3 >= 0.3 > 1/4
    assert r1.omitted == 5
    assert r1.reasons == {"top": 1, "relevance": 2}
    assert (
        select([], query="x", required_facts=[], min_sources=1, relative_floor=0.3, coverage_floor=0.1).kept
        == []
    )
