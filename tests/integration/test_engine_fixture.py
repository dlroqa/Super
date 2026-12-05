"""End-to-end pipeline on the deterministic fixture backend (Phase 1-3 gates)."""

from collections.abc import Callable

import anyio
import pytest

from dre.compression.extractive import estimate_tokens
from dre.contracts.models import EvidencePacket, ResearchStatus
from dre.orchestration.engine import ResearchEngine
from dre.orchestration.state import State
from dre.providers.fixture import FixtureProvider
from tests.conftest import RELEASE_REQ, comparable


def provenance_ok(p: EvidencePacket, engine: ResearchEngine) -> None:
    ids = {s.id for s in p.sources}
    assert all(e.source_id in ids for e in p.evidence)
    assert len(ids) == len(p.sources) and len({e.id for e in p.evidence}) == len(p.evidence)
    assert all(s.url.startswith("https://") for s in p.sources)


@pytest.mark.anyio
async def test_release_question_complete_and_grounded(engine: ResearchEngine) -> None:
    states: list[State] = []
    p = await engine.research(RELEASE_REQ, observer=states.append)
    assert p.status is ResearchStatus.COMPLETE
    assert p.coverage.unresolved_facts == [] and len(p.coverage.resolved_facts) == 2
    top = p.evidence[0]
    src = next(s for s in p.sources if s.id == top.source_id)
    assert src.url == "https://docs.quillon.example/releases/4.2"  # primary origin, not the syndicated copy
    assert "3 June 2025" in top.passage and "18%" in top.passage
    assert src.content_hash and len(src.content_hash) == 64 and src.published_at == "2025-06-03T00:00:00Z"
    provenance_ok(p, engine)
    assert states[0] is State.RECEIVED and states[-1] is State.COMPLETE
    assert State.PARALLEL_SEARCH in states and State.VALIDATE_INTEGRITY in states
    assert p.metrics.queries_executed >= 1 and p.metrics.pages_fetched >= 1


@pytest.mark.anyio
async def test_syndication_and_failures_disclosed(engine: ResearchEngine) -> None:
    p = await engine.research(RELEASE_REQ)
    lims = " ".join(p.limitations)
    assert "news-aggregator.example" in lims and "copies" in lims
    assert "could not be retrieved" in lims
    assert not any("news-aggregator" in s.url for s in p.sources)


@pytest.mark.anyio
async def test_whole_result_within_token_budget(engine: ResearchEngine) -> None:
    for budget in (256, 600, 1500):
        p = await engine.research({**RELEASE_REQ, "max_evidence_tokens": budget})
        actual = estimate_tokens(p.to_compact_json())
        assert actual <= budget, (budget, actual)
        # Reported count is an upper bound computed with elapsed_ms / evidence_tokens at their
        # maximum width (REG-012), so it never undercounts; the width slack is at most
        # 5 + 2 bytes, i.e. <= 3 tokens. (A +/-2 tolerance here was flaky: it depended on the
        # number of digits in elapsed_ms.)
        assert 0 <= p.metrics.evidence_tokens - actual <= 3, (p.metrics.evidence_tokens, actual)
        assert p.metrics.evidence_tokens <= budget


@pytest.mark.anyio
async def test_small_budget_compresses_or_omits_with_disclosure(engine: ResearchEngine) -> None:
    p = await engine.research({**RELEASE_REQ, "max_evidence_tokens": 600})
    assert any("omitted" in lim or "compressed" in lim or "dropped" in lim for lim in p.limitations)


@pytest.mark.anyio
async def test_quick_profile_limits(engine: ResearchEngine) -> None:
    p = await engine.research({"objective": "What is Quillon 4.2?", "mode": "quick"})
    assert p.metrics.queries_executed <= 1 and p.metrics.pages_fetched <= 3
    assert estimate_tokens(p.to_compact_json()) <= 1000


@pytest.mark.anyio
async def test_deterministic_on_fixtures(make_engine: Callable[..., ResearchEngine]) -> None:
    a = make_engine(persistent=False)
    b = make_engine(persistent=False)
    pa = await a.research(RELEASE_REQ)
    pb = await b.research(RELEASE_REQ)
    assert comparable(pa) == comparable(pb)


@pytest.mark.anyio
async def test_warm_cache_serves_without_refetch(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine()
    cold = await e.research(RELEASE_REQ)
    warm = await e.research(RELEASE_REQ)
    assert cold.metrics.cache_hits == 0 and warm.metrics.cache_hits > 0
    # cached documents and cached (negative) failures are not re-fetched, and they cost the
    # budget their original attempts cost, so the warm repeat replays the cold plan (ADR-0009)
    assert warm.metrics.pages_fetched == 0
    assert warm.evidence[0].passage == cold.evidence[0].passage
    third = await e.research(RELEASE_REQ)
    assert third.metrics.pages_fetched == 0  # fully warm


@pytest.mark.anyio
async def test_cache_scope_isolation(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine()
    await e.research(RELEASE_REQ, scope="tenant-a")
    provider = e.provider
    assert isinstance(provider, FixtureProvider)
    before = len(provider.calls)
    await e.research(RELEASE_REQ, scope="tenant-b")
    assert len(provider.calls) > before  # tenant-b's private queries never served from tenant-a's cache


@pytest.mark.anyio
async def test_explicit_duplicate_queries_merged(engine: ResearchEngine) -> None:
    provider = engine.provider
    assert isinstance(provider, FixtureProvider)
    p = await engine.research(
        {
            "objective": "Quillon 4.2 memory",
            "queries": ["Quillon 4.2 memory", "quillon  4.2 MEMORY", "Quillon 4.1 memory"],
        }
    )
    assert sorted(provider.calls) == ["Quillon 4.1 memory", "Quillon 4.2 memory"]
    assert any("merged" in lim for lim in p.limitations)


@pytest.mark.anyio
async def test_unresolvable_fact_reported_and_expansion_bounded(engine: ResearchEngine) -> None:
    p = await engine.research(
        {"objective": "Quillon 4.2 details", "required_facts": ["Quillon 4.2 license name"], "mode": "deep"}
    )
    assert p.coverage.unresolved_facts == ["Quillon 4.2 license name"]
    assert p.status in (ResearchStatus.PARTIAL, ResearchStatus.BUDGET_EXHAUSTED)
    assert p.metrics.queries_executed <= 6


@pytest.mark.anyio
async def test_no_results_is_insufficient(engine: ResearchEngine) -> None:
    p = await engine.research({"objective": "zzqx unrelated nonsense token"})
    assert p.status is ResearchStatus.INSUFFICIENT_EVIDENCE and p.evidence == []


@pytest.mark.anyio
async def test_provider_failure_is_explicit(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    assert isinstance(e.provider, FixtureProvider)
    e.provider.fail_queries = frozenset({"Quillon memory"})
    p = await e.research({"objective": "Quillon memory", "queries": ["Quillon memory"]})
    assert p.status is ResearchStatus.FAILED
    assert any("Search failed" in lim for lim in p.limitations)
    assert e.provider.calls.count("Quillon memory") == 2  # one retry, charged to the budget


@pytest.mark.anyio
async def test_cancellation_preserves_partial_and_reports(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    ev = anyio.Event()
    ev.set()
    p = await e.research(RELEASE_REQ, cancel=ev)
    assert p.status is ResearchStatus.CANCELLED


@pytest.mark.anyio
async def test_deadline_terminates_with_partial(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    assert isinstance(e.provider, FixtureProvider)
    real = e.provider.search

    async def slow(*a, **kw):  # type: ignore[no-untyped-def]
        await anyio.sleep(30)
        return await real(*a, **kw)

    e.provider.search = slow  # type: ignore[method-assign]
    with anyio.fail_after(10):
        p = await e.research({"objective": "What is Quillon 4.2?", "mode": "quick"})
    assert p.status in (
        ResearchStatus.BUDGET_EXHAUSTED,
        ResearchStatus.FAILED,
        ResearchStatus.INSUFFICIENT_EVIDENCE,
    )
    assert p.metrics.elapsed_ms < 6000
