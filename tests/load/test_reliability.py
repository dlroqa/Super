"""Bounded in-process reliability checks under concurrency (REQ-TST-007, V03 §22).

The REST-level load test (``benchmarks/run_load_test.py``) covers authentication, per-client and
global limits, disconnects and graceful shutdown. These tests cover engine internals that are not
visible over HTTP: single-flight, shared SQLite, concurrent provider failures and cleanup after
cancellation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import anyio
import pytest

from dre.cache.store import Cache
from dre.contracts.models import ResearchStatus
from dre.orchestration.engine import ResearchEngine
from dre.providers.fixture import FixtureProvider
from tests.conftest import RELEASE_REQ

pytestmark = pytest.mark.anyio


async def _gather(n: int, fn: Callable[[int], object]) -> None:
    with anyio.fail_after(60):
        async with anyio.create_task_group() as tg:
            for i in range(n):
                tg.start_soon(fn, i)  # type: ignore[arg-type]


async def test_single_flight_collapses_identical_concurrent_searches(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    assert isinstance(e.provider, FixtureProvider)
    statuses: list[ResearchStatus] = []

    async def one(_: int) -> None:
        statuses.append((await e.research(RELEASE_REQ, scope="same")).status)

    await _gather(20, one)
    await e.aclose()
    distinct = set(e.provider.calls)
    assert statuses == [ResearchStatus.COMPLETE] * 20
    # 20 identical cold requests in one scope: each distinct query reaches the provider once
    assert len(e.provider.calls) == len(distinct)


async def test_two_engines_share_one_sqlite_cache_without_errors(
    make_engine: Callable[..., ResearchEngine], tmp_path: Path
) -> None:
    path = tmp_path / "shared.sqlite3"
    engines = [make_engine(cache=Cache(sqlite_path=path, l1_max_entries=8)) for _ in range(2)]
    results: list[ResearchStatus] = []

    async def one(i: int) -> None:
        req = {**RELEASE_REQ, "objective": f"{RELEASE_REQ['objective']} v{i % 6}"}
        results.append((await engines[i % 2].research(req, scope=f"s{i % 3}")).status)

    await _gather(24, one)
    for e in engines:
        await e.aclose()
    assert len(results) == 24
    assert ResearchStatus.FAILED not in results


async def test_concurrent_provider_failures_stay_explicit_and_isolated(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    assert isinstance(e.provider, FixtureProvider)
    e.provider.fail_queries = frozenset({"Quillon memory"})
    bad: list[ResearchStatus] = []
    good: list[ResearchStatus] = []

    async def one(i: int) -> None:
        if i % 2:
            p = await e.research(
                {"objective": "Quillon memory", "queries": ["Quillon memory"]}, scope=f"b{i}"
            )
            bad.append(p.status)
        else:
            good.append((await e.research(RELEASE_REQ, scope=f"g{i}")).status)

    await _gather(16, one)
    await e.aclose()
    assert bad == [ResearchStatus.FAILED] * 8
    assert good == [ResearchStatus.COMPLETE] * 8


async def test_mass_cancellation_releases_every_slot(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    assert isinstance(e.provider, FixtureProvider)
    real = e.provider.search

    async def slow(*a, **kw):  # type: ignore[no-untyped-def]
        await anyio.sleep(0.2)
        return await real(*a, **kw)

    e.provider.search = slow  # type: ignore[method-assign]
    with anyio.move_on_after(0.1):
        async with anyio.create_task_group() as tg:
            for i in range(16):
                tg.start_soon(lambda i=i: e.research(RELEASE_REQ, scope=f"c{i}"))
    await anyio.sleep(0.05)
    # every engine-wide limiter is back to idle: no leaked fetch, extraction or domain slots
    assert e._fetch_sem.value == e.settings.defaults.scheduling.max_concurrent_fetches
    if e._extract_limiter is not None:
        assert e._extract_limiter.borrowed_tokens == 0
    assert all(
        s.value == e.settings.defaults.scheduling.max_fetches_per_domain for s in e._domains._sems.values()
    )
    e.provider.search = real  # type: ignore[method-assign]
    p = await e.research(RELEASE_REQ, scope="after")
    await e.aclose()
    assert p.status is ResearchStatus.COMPLETE
