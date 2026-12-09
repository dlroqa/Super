"""Strict Linux execution profile: CPU and memory enforcement and spend accounting (ADR-0026).

CPU: on Linux the pool supervisor reads the worker's CPU from /proc every ``cpu_poll_s`` and kills
it once it passes the document allowance; the measured overshoot is asserted against a bound.
Strict requests reserve document allowances atomically, so their sum never exceeds the CPU left.
Memory: strict needs a kernel-enforced service ceiling (cgroup v2 ``memory.max``).
Spend: an unknown provider cost is never zero.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from dre.budget.controller import BudgetController, BudgetLimits
from dre.config.settings import Settings
from dre.isolation import pool as pool_mod
from dre.isolation.limits import capabilities, service_memory_ceiling
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool
from dre.orchestration.engine import ResearchEngine

CAPS = capabilities()
linux_supervised = pytest.mark.skipif(not pool_mod.CPU_SUPERVISED, reason="CPU supervisor needs Linux /proc")
# documented bound on the supervisor's overshoot: poll interval (20 ms) + /proc tick (10 ms),
# with headroom for shared CI runners; the measured value is printed for the record
MAX_OVERSHOOT_MS = 150.0


def _limits(cpu_ms: int = 2000, spend: float = 0.0) -> BudgetLimits:
    return BudgetLimits(
        queries=1, candidates=1, page_fetches=1, provider_requests=5, bytes=1, browser_calls=0,
        evidence_tokens=256, rounds=1, deadline_s=30.0, target_sources_min=1, target_sources_max=1,
        cpu_ms=cpu_ms, spend_usd=spend,
    )  # fmt: skip


@linux_supervised
@pytest.mark.anyio
async def test_supervisor_kills_at_the_document_allowance_with_bounded_overshoot() -> None:
    pool = WorkerPool(test_hooks=True, size=1, memory_mb=512)
    try:
        t0 = time.perf_counter()
        with pytest.raises(IsolationError) as ei:
            await pool.run("_burn", {"seconds": 20}, cpu_s=0.3, wall_s=30, queue_s=5)
        wall = time.perf_counter() - t0
        assert ei.value.kind == "cpu_limit"
        over = pool.last_cpu_overshoot_ms
        assert over is not None and 0 <= over <= MAX_OVERSHOOT_MS, over
        assert wall < 3.0  # far below RLIMIT_CPU's 1 s granularity plus the 30 s wall bound
        print(f"supervisor overshoot {over:.1f} ms, wall {wall * 1000:.0f} ms", file=sys.stderr)
        # the pool replaced the killed worker and still serves
        res, _ = await pool.run("_probe", {"what": "env"}, cpu_s=1, wall_s=20, queue_s=5)
        assert "PATH" in res["text"]
    finally:
        await pool.aclose()


@linux_supervised
@pytest.mark.anyio
async def test_work_within_the_allowance_is_not_killed() -> None:
    pool = WorkerPool(test_hooks=True, size=1, memory_mb=512)
    try:
        res, cpu_ms = await pool.run("_burn", {"seconds": 0.1}, cpu_s=1.0, wall_s=30, queue_s=5)
        assert int(res["text"]) > 0 and 50 <= cpu_ms <= 1000
    finally:
        await pool.aclose()


def test_cpu_reservations_never_exceed_the_budget() -> None:
    b = BudgetController(_limits(cpu_ms=2000))
    grants = [b.reserve_cpu(800) for _ in range(5)]
    assert grants[:2] == [800, 800] and grants[2] == pytest.approx(400) and grants[3:] == [0.0, 0.0]
    assert sum(grants) <= 2000 and "cpu_ms" in b.exhausted
    b.release_cpu(800)
    b.charge_cpu(50)  # actual use is charged separately
    assert b.reserve_cpu(800) == pytest.approx(750)


def test_unknown_provider_cost_is_never_zero() -> None:
    b = BudgetController(_limits(spend=0.0))
    assert b.try_spend(0.0, 0.01)  # declared free (self-hosted SearXNG, fixture)
    assert not b.try_spend(None, 0.01)  # unknown cost: refused under the default 0 ceiling
    assert "spend_usd" in b.exhausted and b.spend_unknown_requests == 0
    b2 = BudgetController(_limits(spend=0.025))
    assert b2.try_spend(None, 0.01) and b2.try_spend(None, 0.01) and not b2.try_spend(None, 0.01)
    assert b2.spend_unknown_requests == 2 and b2.spend_used_usd == pytest.approx(0.02)


@pytest.mark.anyio
async def test_engine_refuses_unknown_cost_provider_by_default(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    e.provider.cost_per_request_usd = None  # type: ignore[attr-defined]  # an adapter that declares nothing
    diag: dict[str, int] = {}
    p = await e.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"}, diagnostics=diag)
    await e.aclose()
    print(p.status, p.metrics, p.limitations, diag, file=sys.stderr)
    # no provider request was made (queries_executed counts the planned query)
    assert p.metrics.pages_fetched == 0 and not p.sources
    assert p.status.value == "BUDGET_EXHAUSTED"
    assert any("spend" in x.lower() for x in p.limitations), p.limitations


def _fake_cgroup(tmp: Path, leaf: str | None, parent: str | None) -> tuple[str, str]:
    root = tmp / "cg"
    (root / "svc.slice" / "app").mkdir(parents=True)
    if parent is not None:
        (root / "svc.slice" / "memory.max").write_text(parent + "\n")
    if leaf is not None:
        (root / "svc.slice" / "app" / "memory.max").write_text(leaf + "\n")
    (root / "memory.max").write_text("max\n")
    pc = tmp / "cgroup"
    pc.write_text("0::/svc.slice/app\n")
    return str(pc), str(root)


def test_service_memory_ceiling_detection(tmp_path: Path) -> None:
    assert service_memory_ceiling(*_fake_cgroup(tmp_path / "a", "max", "1073741824")) == 1073741824
    assert service_memory_ceiling(*_fake_cgroup(tmp_path / "b", "536870912", "1073741824")) == 536870912
    assert service_memory_ceiling(*_fake_cgroup(tmp_path / "c", "max", None)) is None
    assert service_memory_ceiling(str(tmp_path / "missing"), str(tmp_path)) is None


def _strict(settings: Settings, ceiling: str) -> Settings:
    d = settings.defaults
    # the test process is the "service": after many tests its RSS can pass the default 384 MiB
    # reserve, which the ADR-0033 envelope rightly refuses; declare a reserve that covers it
    iso = d.isolation.model_copy(
        update={"mode": "strict", "service_memory_ceiling": ceiling, "service_reserve_mb": 1536}
    )
    return settings.model_copy(update={"defaults": d.model_copy(update={"isolation": iso})})


@pytest.mark.skipif(not CAPS.strict_available, reason="strict isolation is Linux x86_64/aarch64 only")
@pytest.mark.anyio
async def test_strict_engine_fails_closed_without_a_service_memory_ceiling(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    import dre.orchestration.engine as eng_mod
    from dre.isolation.envelope import MemoryScope

    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(None, None, reason="test"))
    with pytest.raises(IsolationUnavailable, match="service memory ceiling"):
        make_engine(settings=_strict(settings, "required"), persistent=False)
    e = make_engine(settings=_strict(settings, "optional"), persistent=False)  # explicit choice
    assert e.service_memory_ceiling is None
    assert e.memory_envelope is None  # no ceiling, nothing to admit against (operator's choice)
    await e.aclose()
    # REG-039: 2 x 768 MiB workers + reserve + IPC + headroom (3264 MiB here) do not fit 2 GiB
    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(2 << 30, None))
    with pytest.raises(IsolationUnavailable, match="REG-039"):
        make_engine(settings=_strict(settings, "required"), persistent=False)
    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(4 << 30, None))
    e = make_engine(settings=_strict(settings, "required"), persistent=False)
    assert e.service_memory_ceiling == 4 << 30
    assert e.memory_envelope is not None and e.pool is not None and e.pool.envelope is e.memory_envelope
    p = await e.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"})
    await e.aclose()
    assert p.evidence  # strict requests still research


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="oom_score_adj is Linux-only")
@pytest.mark.anyio
async def test_workers_are_the_oom_killers_first_choice() -> None:
    pool = WorkerPool(test_hooks=True, size=1, memory_mb=512)
    try:
        await pool.start(1)
        (w,) = pool._live
        assert w.applied.get("oom_first") is True
    finally:
        await pool.aclose()


def test_cli_strict_without_ceiling_fails_closed_without_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Strict refused on this host: exit 2 (configuration) and one error line, never a traceback.

    Seen in the memory-limited container check (ADR-0026): without ``--memory`` the CLI failed
    closed but printed a Python traceback.
    """
    from dre.cli import main as cli
    from dre.orchestration import engine as engine_mod

    monkeypatch.setenv("DRE_ISOLATION", "strict")
    from dre.isolation.envelope import MemoryScope

    unknown = MemoryScope(None, None, reason="test")
    monkeypatch.setattr(engine_mod, "read_memory_scope", lambda *a, **k: unknown)
    with pytest.raises(SystemExit) as ei:
        corpus = str(Path(__file__).resolve().parents[1] / "fixtures" / "corpus")
        cli.main(
            [
                "research",
                "When was Quillon 4.2 released?",
                "--backend",
                "fixture",
                "--no-cache",
                "--fixture-dir",
                corpus,
            ]
        )
    err = capsys.readouterr().err
    assert ei.value.code == 2
    assert err.startswith("error: ") and "Traceback" not in err
    # Linux reaches the ceiling check; other platforms are refused earlier for missing limits
    assert ("memory ceiling" if CAPS.strict_available else "strict isolation needs") in err


@pytest.mark.skipif(not CAPS.strict_available, reason="strict isolation is Linux x86_64/aarch64 only")
@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["cpu_limit", "memory_limit", "crash"])
async def test_failed_workers_release_every_cpu_reservation(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """V05-RC §12: a killed or crashed worker returns its document CPU reservation, so later
    documents of the same request can still be granted CPU (no leaked reservations)."""
    import dre.orchestration.engine as eng_mod
    from dre.evidence.extraction import ExtractionFailed
    from dre.isolation.envelope import MemoryScope

    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(4 << 30, None))
    reserved: list[float] = []
    released: list[float] = []
    real_reserve, real_release = BudgetController.reserve_cpu, BudgetController.release_cpu

    def reserve(self: BudgetController, cap_ms: float, min_ms: float = 10.0) -> float:
        g = real_reserve(self, cap_ms, min_ms)
        if g:
            reserved.append(g)
        return g

    def release(self: BudgetController, ms: float) -> None:
        released.append(ms)
        real_release(self, ms)

    async def failing(*a: object, **k: object) -> None:
        raise ExtractionFailed(kind)

    monkeypatch.setattr(BudgetController, "reserve_cpu", reserve)
    monkeypatch.setattr(BudgetController, "release_cpu", release)
    monkeypatch.setattr(eng_mod, "extract_document", failing)
    e = make_engine(settings=_strict(settings, "required"), persistent=False)
    try:
        p = await e.research({"objective": "When was Quillon 4.2 released?", "mode": "standard"})
    finally:
        await e.aclose()
    assert reserved, "strict mode reserves document CPU"
    assert sorted(released) == sorted(reserved)  # every reservation returned
    assert any("could not be extracted in isolation" in lim for lim in p.limitations)
