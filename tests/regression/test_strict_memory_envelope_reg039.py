"""REG-039: strict memory containment by a conservative envelope and atomic reservations.

Mechanism (kernel log, ci 48200983983): a worker exhausted the container's memory allowance; the
memcg OOM killer took the worker (oom_score_adj 1000) and 0.6-1.6 ms later the service. Fix
(ADR-0033): strict start-up refuses a configuration whose workers' permitted memory (RLIMIT_AS)
plus the service side does not fit the effective cgroup ceiling, and each spawn reserves its
worker's memory atomically, released only after the process is reaped.

The real container OOM is exercised by scripts/container_strict_check.py in the CI container job
(repeated rounds, cgroup oom_kill counter); these tests cover the logic on any Linux host and the
cgroup parsing everywhere.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path

import anyio
import pytest

from dre.config.settings import Settings
from dre.isolation.envelope import (
    MIB,
    MemoryEnvelope,
    MemoryScope,
    MemoryUnavailable,
    WorkerClass,
    max_worker_memory_mb,
    plan_envelope,
    read_memory_scope,
)
from dre.isolation.limits import capabilities, service_memory_ceiling
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool
from dre.orchestration.engine import ResearchEngine

CAPS = capabilities()
strict_only = pytest.mark.skipif(
    not CAPS.strict_available, reason="strict isolation is Linux x86_64/aarch64 only"
)
IPC = 48 * MIB


def _plan(
    ceiling_mib: int,
    *,
    workers: int = 2,
    memory_mb: int = 128,
    reserve: int = 64,
    rss: int = 0,
    other: int = 0,
):
    return plan_envelope(
        ceiling=ceiling_mib * MIB,
        workers=(WorkerClass("parser", workers, memory_mb),),
        service_reserve_mb=reserve,
        kernel_overhead_mb=16,
        headroom_mb=16,
        ipc_bytes_per_worker=IPC,
        fetch_buffer_bytes=0,
        service_rss=rss,
        other_consumers=other,
    )


def _envelope(capacity_workers: int, memory_mb: int, limiting_dir: str | None = None) -> MemoryEnvelope:
    need = 64 + 16 + capacity_workers * (48 + memory_mb + 16)
    return MemoryEnvelope(
        _plan(need, workers=capacity_workers, memory_mb=memory_mb), limiting_dir=limiting_dir
    )


# ------------------------------------------------------------------ cgroup reading
def _tree(tmp: Path, levels: dict[str, str | None], own: str = "svc.slice/app") -> tuple[str, str]:
    root = tmp / "cg"
    (root / own).mkdir(parents=True)
    for rel, val in levels.items():
        if val is not None:
            (root / rel / "memory.max").write_text(val + "\n") if rel else (root / "memory.max").write_text(
                val + "\n"
            )
    pc = tmp / "cgroup"
    pc.write_text(f"0::/{own}\n")
    return str(pc), str(root)


def test_nested_limits_tightest_ancestor_wins(tmp_path: Path) -> None:
    # the slice is tighter than the leaf: the slice is the enforcement scope
    pc, root = _tree(tmp_path, {"svc.slice": str(512 * MIB), "svc.slice/app": str(1024 * MIB)})
    s = read_memory_scope(pc, root)
    assert s.ceiling == 512 * MIB and s.limiting_dir == os.path.join(root, "svc.slice")
    assert len(s.levels) == 2 and s.unreadable == ()
    # a 'max' leaf under a limited parent is still limited
    pc, root = _tree(tmp_path / "b", {"svc.slice": str(256 * MIB), "svc.slice/app": "max"})
    assert read_memory_scope(pc, root).ceiling == 256 * MIB


def test_missing_and_unreadable_limit_information_fails_closed(tmp_path: Path) -> None:
    assert read_memory_scope(str(tmp_path / "missing"), str(tmp_path)).ceiling is None
    no_v2 = tmp_path / "v1"
    no_v2.write_text("4:memory:/x\n")
    assert "cgroup v2" in (read_memory_scope(str(no_v2), str(tmp_path)).reason or "")
    # an ancestor's memory.max exists but cannot be read: a tighter limit may be hidden there
    pc, root = _tree(tmp_path / "u", {"svc.slice/app": str(1024 * MIB)})
    (Path(root) / "svc.slice" / "memory.max").mkdir()  # IsADirectoryError, not FileNotFoundError
    s = read_memory_scope(pc, root)
    assert s.ceiling is None and s.unreadable and "unreadable" in (s.reason or "")
    assert service_memory_ceiling(pc, root) is None
    # garbage content is unreadable too
    pc, root = _tree(tmp_path / "g", {"svc.slice/app": "lots"})
    assert read_memory_scope(pc, root).ceiling is None


# ------------------------------------------------------------------ start-up admission
def test_unsafe_configuration_is_rejected_with_every_term() -> None:
    p = _plan(512, workers=2, memory_mb=768)  # the CI shape before the fix: workers above the ceiling
    assert not p.fits
    assert any("cgroup ceiling" in x for x in p.problems())
    d = p.to_dict()
    for k in (
        "service_reserve_mib",
        "other_consumers_mib",
        "ipc_buffers_mib",
        "worker_reservations_mib",
        "headroom_mib",
    ):
        assert k in d
    with pytest.raises(ValueError, match="ceiling"):
        MemoryEnvelope(p, limiting_dir=None)


def test_valid_configuration_and_exact_boundary() -> None:
    need = 64 + 16 + 2 * (48 + 128 + 16)
    assert _plan(need).fits and _plan(need).required == need * MIB
    assert not _plan(need - 1).fits  # one MiB less does not fit
    # other consumers in the same cgroup and the service's own floor both count
    assert not _plan(need, other=1 * MIB).fits
    assert not _plan(need + 100, rss=65 * MIB).fits  # measured service already above its reserve
    # operator helper agrees with the plan
    mb = max_worker_memory_mb(
        ceiling=need * MIB,
        count=2,
        service_reserve_mb=64,
        kernel_overhead_mb=16,
        headroom_mb=16,
        ipc_bytes_per_worker=IPC,
    )
    assert mb == 128


@strict_only
@pytest.mark.anyio
async def test_strict_engine_refuses_unsafe_and_unmeasurable_envelopes(
    make_engine: Callable[..., ResearchEngine],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import dre.orchestration.engine as eng_mod

    d = settings.defaults
    iso = d.isolation.model_copy(update={"mode": "strict", "workers": 2, "memory_mb": 768})
    strict = settings.model_copy(update={"defaults": d.model_copy(update={"isolation": iso})})
    # 4x the ceiling, as in the original pathological check: refused before any worker exists
    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(768 * MIB, None))
    with pytest.raises(IsolationUnavailable, match="does not fit"):
        make_engine(settings=strict, persistent=False)
    # a real limiting cgroup whose usage cannot be read: fail closed, no strict work admitted
    monkeypatch.setattr(eng_mod, "read_memory_scope", lambda: MemoryScope(8 << 30, str(tmp_path / "gone")))
    with pytest.raises(IsolationUnavailable, match="failed closed"):
        make_engine(settings=strict, persistent=False)


# ------------------------------------------------------------------ atomic reservations
def test_concurrent_reservations_never_exceed_capacity() -> None:
    env = _envelope(3, 128)
    per = (128 + 16) * MIB
    granted: list[int] = []
    barrier = threading.Barrier(16)

    def take(i: int) -> None:
        barrier.wait()
        try:
            env.reserve(("k", i), per)
            granted.append(i)
        except MemoryUnavailable:
            pass

    ts = [threading.Thread(target=take, args=(i,)) for i in range(16)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(granted) == 3 and env.reserved == 3 * per and env.peak_reserved <= env.capacity
    assert env.refusals == 13
    for i in granted:
        env.release(("k", i))
    assert env.reserved == 0


def test_service_outgrowing_its_reserve_blocks_new_workers(tmp_path: Path) -> None:
    cg = tmp_path / "cg"
    cg.mkdir()
    (cg / "memory.stat").write_text("anon 1\nactive_file 0\ninactive_file 0\n")
    (cg / "memory.current").write_text(str(10 * MIB))
    env = _envelope(2, 128, limiting_dir=str(cg))
    env.reserve("a", 144 * MIB)
    env.release("a")
    (cg / "memory.current").write_text(str(4096 * MIB))  # the service side grew far past its reserve
    with pytest.raises(MemoryUnavailable, match="outgrown"):
        env.reserve("b", 144 * MIB)
    assert env.service_refusals == 1
    # reclaimable page cache does not count against the service
    (cg / "memory.stat").write_text(f"active_file {2048 * MIB}\ninactive_file {2040 * MIB}\n")
    env.reserve("c", 144 * MIB)


# ------------------------------------------------------------------ the pool, with real workers
@strict_only
@pytest.mark.anyio
async def test_allocation_failure_concurrency_replacement_and_cleanup() -> None:
    env = _envelope(2, 192)
    pool = WorkerPool(size=2, memory_mb=192, strict=True, test_hooks=True, envelope=env)
    service = os.getpid()
    try:
        await pool.start(2)
        assert env.reserved == env.capacity  # two live workers hold the whole envelope
        await pool.start(2)  # pre-start never exceeds the pool size (live workers are counted)
        assert len(pool.live_pids) == 2 and env.reserved == env.capacity
        kinds: list[str] = []

        async def hog() -> None:
            try:  # 4 GiB against a 192 MiB address-space limit: the allocation fails in the worker
                await pool.run("_alloc", {"mb": 4096}, cpu_s=10, wall_s=30, queue_s=10)
                kinds.append("none")
            except IsolationError as exc:
                kinds.append(exc.kind)

        for _round in range(3):  # repeated concurrent memory-intensive workers
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog)
                tg.start_soon(hog)
            assert env.peak_reserved <= env.capacity
        assert kinds == ["memory_limit"] * 6
        assert os.getpid() == service  # this process (the service) survived
        # failed workers were reaped and their reservations released; replacements fit again
        res, _ = await pool.run("_probe", {"what": "env"}, cpu_s=5, wall_s=30, queue_s=10)
        assert "PATH" in res["text"]
        assert pool.stats["memory_unavailable"] == 0
    finally:
        await pool.aclose()
    assert env.reserved == 0 and pool.live_pids == [] and pool.unreaped_pids == []


@strict_only
@pytest.mark.anyio
async def test_cancellation_under_memory_pressure_reaps_and_releases() -> None:
    env = _envelope(1, 256)
    pool = WorkerPool(size=1, memory_mb=256, strict=True, test_hooks=True, envelope=env)
    try:
        with anyio.move_on_after(1.5):  # the worker holds ~200 MiB resident when cancelled
            await pool.run("_alloc", {"mb": 96, "hold_s": 30}, cpu_s=30, wall_s=60, queue_s=10)
        assert pool.live_pids == [] and env.reserved == 0  # killed, reaped, released
        res, _ = await pool.run("_probe", {"what": "env"}, cpu_s=5, wall_s=30, queue_s=10)
        assert "PATH" in res["text"]
    finally:
        await pool.aclose()
    assert env.reserved == 0


class _StubProc:
    """A killed process whose exit has not been observed yet (``returncode`` None)."""

    def __init__(self) -> None:
        self.returncode: int | None = None
        self.killed = False

    def kill(self) -> None:
        self.killed = True

    async def wait(self) -> int:
        while self.returncode is None:
            await anyio.sleep(0.01)
        return self.returncode

    async def aclose(self) -> None:
        return None


@pytest.mark.anyio
async def test_reservation_is_kept_until_the_worker_is_reaped() -> None:
    """A killed worker whose exit is not confirmed keeps its memory reservation, so no
    replacement can overlap its memory; the reservation is released once it is reaped."""
    from dre.isolation.pool import _Worker

    env = _envelope(1, 192)
    pool = WorkerPool(size=1, memory_mb=192, test_hooks=True, envelope=env)
    pool.reap_timeout_s = 0.05
    env.reserve("w1", pool.reservation_bytes)
    proc = _StubProc()
    w = _Worker(proc, None, pid=999_999, key="w1")  # type: ignore[arg-type]
    pool._live.add(w)
    await pool._kill(w)
    assert proc.killed and pool.unreaped_pids == [999_999] and env.reserved == env.capacity
    with pytest.raises(IsolationError, match="memory_unavailable"):  # no overlapping replacement
        await pool._new_worker()
    assert pool.stats["memory_unavailable"] == 1
    proc.returncode = -9  # the exit is now observed
    await pool._sweep_unreaped(wait_s=0.0)
    assert pool.unreaped_pids == [] and env.reserved == 0
    await pool.aclose()


@strict_only
@pytest.mark.anyio
async def test_exhausted_envelope_is_an_explicit_unavailable_outcome_never_in_process() -> None:
    from dre.evidence.extraction import ExtractionUnavailable, extract_document

    env = _envelope(1, 192)
    env.reserve("someone-else", env.capacity)  # e.g. a stage worker holds the whole envelope
    pool = WorkerPool(size=1, memory_mb=192, strict=True, test_hooks=True, envelope=env)
    try:
        with pytest.raises(ExtractionUnavailable) as ei:
            await extract_document(
                "<html><body><p>" + "Quillon 4.2 was released in March. " * 20 + "</p></body></html>",
                url="https://example.org/a",
                content_type="text/html",
                max_parse_chars=100_000,
                min_passage_chars=40,
                max_passage_chars=1200,
                timeout_s=5.0,
                limiter=anyio.CapacityLimiter(1),
                pool=pool,
                cpu_allowance_s=1.0,
            )
        assert ei.value.args[0] == "memory_unavailable"
        assert pool.live_pids == [] and pool.stats["memory_unavailable"] == 1
    finally:
        await pool.aclose()
        env.release("someone-else")
