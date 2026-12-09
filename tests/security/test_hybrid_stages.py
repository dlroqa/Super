"""ADR-0034: opt-in hybrid stage workers (ADR-0032 option 4), resource accounting and fail-closed rules.

Passage scoring and document fingerprinting run in supervised stage workers when
``defaults.isolation.stage_workers`` is ``on``. The default stays ``off`` and unchanged.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from typing import Any

import anyio
import pytest
from pydantic import ValidationError

from dre.config.settings import Settings
from dre.isolation import pool as pool_mod
from dre.isolation.envelope import MemoryScope
from dre.isolation.limits import capabilities
from dre.isolation.pool import IsolationError, WorkerPool
from dre.orchestration import engine as engine_mod
from dre.orchestration.engine import ResearchEngine, _validate_hashes, _validate_scores

CAPS = capabilities()
posix = pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX worker CPU limits")
linux = pytest.mark.skipif(not pool_mod.CPU_SUPERVISED, reason="CPU supervisor needs Linux /proc")
strict_only = pytest.mark.skipif(not CAPS.strict_available, reason="strict isolation is Linux only")

QUESTIONS = [
    {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]},
    {"objective": "What is the Quillon 4.2 memory reduction?", "mode": "standard"},
    {"objective": "Who created Kestrel?", "mode": "quick"},
]


def _iso(settings: Settings, **upd: Any) -> Settings:
    d = settings.defaults
    return settings.model_copy(
        update={"defaults": d.model_copy(update={"isolation": d.isolation.model_copy(update=upd)})}
    )


def _strip(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k not in ("retrieved_at", "metrics", "request_id")}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def _comparable(p: Any) -> dict[str, Any]:
    """Canonical and compact forms; retrieval timestamps and timing metrics differ by nature."""
    import json

    return {
        "canonical": _strip(p.model_dump(mode="json")),
        "compact": _strip(json.loads(p.to_compact_json())),
    }


def test_default_is_off_and_on_needs_isolation(settings: Settings) -> None:
    assert settings.defaults.isolation.stage_workers == "off"
    with pytest.raises(ValidationError, match="stage_workers"):
        type(settings.defaults.isolation)(mode="off", stage_workers="on")


@pytest.mark.anyio
async def test_default_engine_has_no_stage_pool(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    try:
        assert e.stage_pool is None
    finally:
        await e.aclose()


@pytest.mark.anyio
async def test_hybrid_results_equal_the_default_path(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    """Canonical and compact packets, citations and provenance are identical (same functions)."""
    base = make_engine(settings=_iso(settings, mode="process"), persistent=False)
    hyb = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    try:
        for q in QUESTIONS:
            a = await base.research(q)
            b = await hyb.research(q)
            assert _comparable(a) == _comparable(b), q
        assert hyb.stage_pool is not None and hyb.stage_pool.stats["ok"] >= len(QUESTIONS)
    finally:
        await base.aclose()
        await hyb.aclose()
    assert hyb.stage_pool.live_pids == []  # every stage worker reaped at close


# ------------------------------------------------------------------ CPU ledger
def _burning(pool: WorkerPool, kind: str = "_burn", **payload: Any) -> None:
    """Make the stage pool run a test hook instead of the stage (test hooks only)."""
    real = pool.run

    async def run(_kind: str, _payload: dict[str, Any], **kw: Any) -> Any:
        kw.pop("structured", None)
        kw.pop("validate", None)
        return await real(kind, payload, **kw)

    pool.run = run  # type: ignore[method-assign]


def _run(e: ResearchEngine, request: dict[str, Any], cpu_ms: int) -> Any:
    """A request's run state from the engine's own allocation, with a given CPU allowance."""
    from dre.contracts.models import ResearchRequest

    run = e._allocate(ResearchRequest.model_validate(request), "test")
    run.budget.limits.cpu_ms = cpu_ms
    return run


def _hybrid_engine(
    make_engine: Callable[..., ResearchEngine], settings: Settings, **upd: Any
) -> ResearchEngine:
    e = make_engine(
        settings=_iso(settings, **{"mode": "process", "stage_workers": "on", **upd}), persistent=False
    )
    assert e.stage_pool is not None
    e.stage_pool._test_hooks = True
    return e


@posix
@linux
@pytest.mark.anyio
async def test_stage_is_killed_at_the_request_allowance_and_charged_exactly(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    e = _hybrid_engine(make_engine, settings)
    try:
        _burning(e.stage_pool, seconds=30)  # type: ignore[arg-type]
        run = _run(e, {"objective": "When was Quillon 4.2 released?", "mode": "quick"}, 300)
        res = await e._run_stage(run, "score_passages", {}, _validate_scores(0))
        assert res is None and run.stage_failure == "cpu_limit"
        keep = run.budget.cpu_keep_ms  # ADR-0037: the stage is granted the allowance minus the headroom
        assert keep == e.settings.defaults.isolation.stage_cpu_headroom_ms
        over = run.stage_cpu_ms - (300 - keep)
        print(f"stage CPU overshoot {over:.1f} ms")
        assert 0 <= over <= 150  # the supervisor's documented bound (ADR-0026)
        assert run.budget.cpu_reserved_ms == 0  # released, after the worker was reaped
        assert run.budget.cpu_used_ms >= 300 - keep and "cpu_ms" in run.budget.exhausted
        assert e.stage_pool.live_pids == []  # type: ignore[union-attr]
        # nothing is left: a further stage is refused without starting a worker
        before = e.stage_pool.stats["started"]  # type: ignore[union-attr]
        assert await e._run_stage(run, "score_passages", {}, _validate_scores(0)) is None
        assert run.stage_failure == "cpu_budget" and e.stage_pool.stats["started"] == before  # type: ignore[union-attr]
    finally:
        await e.aclose()


@posix
@pytest.mark.anyio
@pytest.mark.parametrize("prestart", [True, False], ids=["running", "starting"])
async def test_cancellation_kills_reaps_and_releases_the_reservation(
    make_engine: Callable[..., ResearchEngine], settings: Settings, prestart: bool
) -> None:
    """Cancelled while the stage runs, or while its worker is still starting (the latter left a
    live worker until pool close before this change): killed, reaped, reservation released."""
    e = _hybrid_engine(make_engine, settings)
    try:
        if prestart:
            await e.stage_pool.start(1)  # type: ignore[union-attr]
        _burning(e.stage_pool, kind="_sleep", seconds=30)  # type: ignore[arg-type]
        run = _run(e, {"objective": "When was Quillon 4.2 released?"}, 5000)
        with anyio.move_on_after(0.5 if prestart else 0.05):
            await e._run_stage(run, "score_passages", {}, _validate_scores(0))
        assert run.budget.cpu_reserved_ms == 0
        assert e.stage_pool.live_pids == []  # type: ignore[union-attr]
        assert e.stage_pool.stats["cancelled"] == 1  # type: ignore[union-attr]
    finally:
        await e.aclose()


@pytest.mark.anyio
async def test_concurrent_stage_and_parser_reservations_never_share_cpu(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    """The stage reserves everything left; a parser document asking at the same time gets nothing."""
    e = _hybrid_engine(make_engine, settings, mode="process")
    try:
        run = _run(e, {"objective": "When was Quillon 4.2 released?"}, 1000)
        seen: list[float] = []
        real = e.stage_pool.run  # type: ignore[union-attr]

        async def run_stage(*a: Any, **kw: Any) -> Any:
            seen.append(run.budget.cpu_reserved_ms)
            seen.append(run.budget.reserve_cpu(500))  # a concurrent document's request
            return {"scores": []}, 12.5

        e.stage_pool.run = run_stage  # type: ignore[union-attr, method-assign]
        await e._run_stage(run, "score_passages", {}, _validate_scores(0))
        # the stage held everything but the ADR-0037 headroom; a concurrent document gets nothing,
        # the headroom included
        assert seen == [1000.0 - run.budget.cpu_keep_ms, 0.0] and run.budget.cpu_keep_ms > 0
        assert run.budget.cpu_reserved_ms == 0 and run.budget.cpu_used_ms == 12.5  # measured, once
        e.stage_pool.run = real  # type: ignore[union-attr, method-assign]
    finally:
        await e.aclose()


# ------------------------------------------------------------------ fail closed / portable fallback
def _start_fails(pool: WorkerPool) -> None:
    async def fail(*_a: Any, **_k: Any) -> Any:
        pool.stats["start_failed"] += 1
        raise IsolationError("start_failed")

    pool._new_worker = fail  # type: ignore[method-assign]


@strict_only
@pytest.mark.anyio
async def test_strict_worker_failure_never_runs_stages_in_process(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine_mod, "read_memory_scope", lambda: MemoryScope(8 << 30, None))
    # reserve sized for the test process (ADR-0033 refuses a service already above its reserve)
    e = make_engine(
        settings=_iso(settings, mode="strict", stage_workers="on", service_reserve_mb=1536), persistent=False
    )
    assert e.memory_plan is not None and any("stage" in w for w in e.memory_plan["workers"])  # type: ignore[union-attr]

    def forbidden(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("a stage ran in the service process under strict isolation")

    monkeypatch.setattr(engine_mod, "score_passages", forbidden)
    monkeypatch.setattr(engine_mod, "simhash_texts", forbidden)
    try:
        _start_fails(e.stage_pool)  # type: ignore[arg-type]
        p = await e.research(QUESTIONS[0])
    finally:
        await e.aclose()
    assert p.status != "COMPLETE" and not p.evidence
    assert any("Strict isolation" in x and "start_failed" in x for x in p.limitations)


@pytest.mark.anyio
async def test_portable_fallback_is_disclosed_and_equal(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    base = make_engine(settings=_iso(settings, mode="process"), persistent=False)
    e = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    try:
        _start_fails(e.stage_pool)  # type: ignore[arg-type]
        a = await base.research(QUESTIONS[0])
        b = await e.research(QUESTIONS[0])
    finally:
        await base.aclose()
        await e.aclose()
    assert [x.passage for x in a.evidence] == [x.passage for x in b.evidence]
    assert any("cooperative CPU accounting only" in x for x in b.limitations)
    assert not any("cooperative CPU accounting only" in x for x in a.limitations)


# ------------------------------------------------------------------ untrusted IPC
@pytest.mark.parametrize(
    "resp",
    [
        {"scores": [[0, 1.0], [0, 0.5]]},  # not increasing
        {"scores": [[3, 1.0]]},  # out of range
        {"scores": [[0, float("nan")]]},
        {"scores": [[0, "1.0"]]},
        {"scores": [[True, 1.0]]},
        {"scores": "x"},
        {},
    ],
)
def test_malformed_scores_are_rejected(resp: dict[str, Any]) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        _validate_scores(2)(resp)


@pytest.mark.parametrize(
    "resp", [{"hashes": [1]}, {"hashes": [-1, 2]}, {"hashes": [1 << 64, 2]}, {"hashes": [1.0, 2]}]
)
def test_malformed_hashes_are_rejected(resp: dict[str, Any]) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        _validate_hashes(2)(resp)


@pytest.mark.anyio
async def test_malformed_worker_output_fails_safely(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    e = _hybrid_engine(make_engine, settings)
    try:
        _burning(e.stage_pool, kind="_garbage")  # type: ignore[arg-type]
        run = _run(e, {"objective": "When was Quillon 4.2 released?"}, 5000)
        assert await e._run_stage(run, "score_passages", {}, _validate_scores(0)) is None
        assert run.stage_failure == "malformed" and run.budget.cpu_reserved_ms == 0
        assert e.stage_pool.live_pids == []  # type: ignore[union-attr]
    finally:
        await e.aclose()


def test_stage_worker_environment_is_sanitized() -> None:
    from dre.isolation.pool import sanitized_env

    os.environ["DRE_TEST_SECRET"] = "x"
    try:
        assert "DRE_TEST_SECRET" not in sanitized_env()
    finally:
        del os.environ["DRE_TEST_SECRET"]
