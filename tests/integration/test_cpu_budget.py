"""REQ-BUD-004 / ADR-0017: per-request CPU accounting, extraction wait bound and thread cap.

Tests that substitute the in-process parser (``_extract_sync_meta``) exercise the explicit ``off``
compatibility mode, so they select it: a worker process cannot see the substitution. Since
ADR-0030 the default is ``process``; its accounting has a counterpart below.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

import anyio
import pytest

from dre.config.settings import Settings
from dre.evidence import extraction
from dre.evidence.extraction import ExtractionTimeout, extract_document
from dre.orchestration.engine import ResearchEngine

pytestmark = pytest.mark.anyio

REQ = {"objective": "When was Quillon 4.2 released and how much did it reduce memory use?", "mode": "deep"}


def _with(
    settings: Settings, *, cpu_ms: int | None = None, isolation: str | None = None, **sched: Any
) -> Settings:
    profiles = dict(settings.budgets.profiles)
    if cpu_ms is not None:
        profiles = {k: v.model_copy(update={"cpu_ms": cpu_ms}) for k, v in profiles.items()}
    budgets = settings.budgets.model_copy(update={"profiles": profiles})
    update: dict[str, Any] = {"scheduling": settings.defaults.scheduling.model_copy(update=sched)}
    if isolation is not None:
        update["isolation"] = settings.defaults.isolation.model_copy(update={"mode": isolation})
    defaults = settings.defaults.model_copy(update=update)
    return settings.model_copy(update={"budgets": budgets, "defaults": defaults})


def _burn(ms: float) -> None:
    end = time.thread_time() + ms / 1000
    while time.thread_time() < end:
        pass


async def test_cpu_is_measured_and_reported(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    diag: dict[str, int] = {}
    p = await e.research(REQ, diagnostics=diag)
    await e.aclose()
    assert diag["cpu_ms_request"] >= diag.get("cpu_ms_charged", 0) >= 0
    assert not any("CPU budget" in lim for lim in p.limitations)


async def test_spent_cpu_budget_stops_further_work(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = extraction._extract_sync_meta

    def heavy(html: str, url: str, n: int) -> Any:  # a pathological page: 150 ms CPU each
        _burn(150)
        return real(html, url, n)

    monkeypatch.setattr(extraction, "_extract_sync_meta", heavy)
    unlimited = make_engine(persistent=False, settings=_with(settings, isolation="off"))
    full = await unlimited.research(REQ)
    await unlimited.aclose()

    limited = make_engine(persistent=False, settings=_with(settings, cpu_ms=100, isolation="off"))
    d: dict[str, int] = {}
    p = await limited.research(REQ, diagnostics=d)
    await limited.aclose()
    assert any("cpu_ms" in lim for lim in p.limitations)
    assert any("CPU budget (100 ms) exhausted" in lim for lim in p.limitations)
    assert p.status.value != "COMPLETE"
    assert d["cpu_ms_charged"] >= 100
    # work already in flight finishes; nothing new is started after the budget is spent
    assert d["extractions_skipped_cpu"] >= 1
    assert len(p.sources) < len(full.sources)


async def test_spent_cpu_budget_stops_further_work_under_process_isolation(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    """Default mode (ADR-0030): worker CPU is charged to the request budget like thread CPU."""
    unlimited = make_engine(persistent=False, settings=_with(settings, isolation="process"))
    full = await unlimited.research(REQ)
    await unlimited.aclose()

    limited = make_engine(persistent=False, settings=_with(settings, cpu_ms=100, isolation="process"))
    assert limited.pool is not None
    real_run = limited.pool.run

    async def heavy(*a: Any, **k: Any) -> Any:  # each isolated parse reports 150 ms of worker CPU
        res, worker_ms = await real_run(*a, **k)
        return res, worker_ms + 150.0

    limited.pool.run = heavy  # type: ignore[method-assign]
    d: dict[str, int] = {}
    p = await limited.research(REQ, diagnostics=d)
    await limited.aclose()
    assert any("CPU budget (100 ms) exhausted" in lim for lim in p.limitations)
    assert p.status.value != "COMPLETE"
    assert d["cpu_ms_charged"] >= 100
    assert d["extractions_skipped_cpu"] >= 1
    assert len(p.sources) < len(full.sources)


async def test_slow_extraction_is_abandoned_not_waited_for(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = threading.Event()

    def stuck(html: str, url: str, n: int) -> Any:
        release.wait(5)  # stands in for a parser that never returns in time
        return ("", "", None, None)

    monkeypatch.setattr(extraction, "_extract_sync_meta", stuck)
    e = make_engine(persistent=False, settings=_with(settings, extraction_timeout_s=0.2, isolation="off"))
    d: dict[str, int] = {}
    t0 = time.monotonic()
    try:
        p = await e.research(REQ, diagnostics=d)
    finally:
        release.set()
        await e.aclose()
    assert time.monotonic() - t0 < 4
    assert d["extraction_timeouts"] >= 1
    assert any("extraction time limit" in lim for lim in p.limitations)
    assert p.status.value in {"INSUFFICIENT_EVIDENCE", "BUDGET_EXHAUSTED", "PARTIAL"}


async def test_extract_document_timeout_and_cpu_sink(monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()
    monkeypatch.setattr(extraction, "_extract_sync_meta", lambda h, u, n: (release.wait(5), "", None, None))
    cpu: list[float] = []
    with pytest.raises(ExtractionTimeout):
        await extract_document(
            "<html><p>x</p></html>",
            url="https://example.org/",
            content_type="text/html",
            max_parse_chars=1000,
            min_passage_chars=1,
            max_passage_chars=100,
            timeout_s=0.1,
            cpu_ms=cpu,
        )
    release.set()
    assert len(cpu) == 1 and cpu[0] >= 0


async def test_limiter_caps_concurrent_extraction_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    active = peak = 0
    lock = threading.Lock()

    def slow(html: str, url: str, n: int) -> Any:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1
        return ("some text here", "t", None, None)

    monkeypatch.setattr(extraction, "_extract_sync_meta", slow)
    limiter = anyio.CapacityLimiter(2)
    async with anyio.create_task_group() as tg:
        for i in range(8):
            tg.start_soon(
                lambda i=i: extract_document(
                    "<p>x</p>",
                    url=f"https://example.org/{i}",
                    content_type="text/html",
                    max_parse_chars=1000,
                    min_passage_chars=1,
                    max_passage_chars=100,
                    limiter=limiter,
                )
            )
    assert peak == 2
