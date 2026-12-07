"""Process-isolated extraction: enforcement, lifecycle and containment (ADR-0021, V04 §17–§20, §26).

Runs on the Linux, macOS and Windows unit runners. Every expectation follows
``dre.isolation.limits.capabilities()``. A guarantee is asserted only on platforms that claim
it; elsewhere the test asserts the documented fallback (wall-clock kill) or the refusal of
strict mode.
"""

from __future__ import annotations

import os
import sys
import time

import anyio
import pytest

from dre.isolation.limits import capabilities
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool

CAPS = capabilities()
HTML = (
    "<html><head><title>Release</title></head><body><article><p>"
    + "Quillon 4.2 was released on 3 June 2025 and cut peak memory by 18%. " * 4
    + "</p></article></body></html>"
)


def _pool(**kw: object) -> WorkerPool:
    return WorkerPool(test_hooks=True, **{"size": 1, "memory_mb": 512, **kw})  # type: ignore[arg-type]


async def _kind(pool: WorkerPool, kind: str, payload: dict, **kw: float) -> str:
    try:
        await pool.run(kind, payload, cpu_s=kw.get("cpu_s", 1.0), wall_s=kw.get("wall_s", 20.0), queue_s=5)
    except IsolationError as exc:
        return exc.kind
    return "ok"


def _alive(pid: int) -> bool:
    if sys.platform.startswith("linux"):
        try:
            with open(f"/proc/{pid}/stat", encoding="utf-8") as fh:
                return fh.read().split()[2] != "Z"
        except FileNotFoundError:
            return False
    if sys.platform.startswith("win"):
        import subprocess

        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False
        )
        return str(pid) in out.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@pytest.mark.anyio
async def test_html_extraction_matches_in_process_and_is_reused() -> None:
    from dre.evidence.extraction import _extract_sync_meta

    pool = _pool(max_docs_per_worker=3)
    try:
        for _ in range(3):
            res, cpu_ms = await pool.run(
                "html", {"html": HTML, "url": "https://x.example/"}, cpu_s=2, wall_s=20, queue_s=5
            )
            text, title, date, canonical = _extract_sync_meta(HTML, "https://x.example/", 50_000)
            assert (res["text"], res["title"], res["date"], res["canonical"]) == (
                text,
                title,
                date,
                canonical,
            )
            assert cpu_ms >= 0
        assert pool.stats["started"] == 1 and pool.stats["recycled"] == 1  # reused, then retired at 3
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_cpu_burn_is_stopped() -> None:
    pool = _pool()
    try:
        t0 = time.perf_counter()
        if CAPS.hard_cpu:
            # hard limit: SIGXCPU after allowance + up to 1 s rounding; the wall bound is far away
            kind = await _kind(pool, "_burn", {"seconds": 60}, cpu_s=1, wall_s=30)
            if sys.platform == "darwin":
                # observed on shared macOS runners: SIGXCPU late (14.8 s, run 47668630976) or not
                # before the 30 s wall bound (run 47671881023); the wall kill is the backstop
                assert kind in {"cpu_limit", "wall_timeout"}
            else:
                assert kind == "cpu_limit"
            # stopped by the CPU limit well before the 30 s wall bound; the wall time also covers
            # worker start-up, which took 14.8 s on a shared macOS runner (PR #18, run 47668630976)
            assert time.perf_counter() - t0 < 40  # the burn never outlives the wall bound
        else:
            # documented fallback: wall-clock kill only
            assert await _kind(pool, "_burn", {"seconds": 60}, cpu_s=1, wall_s=2) == "wall_timeout"
            assert time.perf_counter() - t0 < 10
        assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"  # replaced
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_memory_exhaustion_is_contained() -> None:
    if not CAPS.hard_memory:
        pytest.skip(f"no hard memory limit on {CAPS.platform}: {CAPS.memory_mechanism}")
    pool = _pool(memory_mb=256)
    try:
        assert await _kind(pool, "_alloc", {"mb": 4096}) in {"memory_limit", "crash", "killed"}
        assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_wall_clock_kill_crash_and_malformed_output() -> None:
    pool = _pool()
    try:
        t0 = time.perf_counter()
        assert await _kind(pool, "_sleep", {"seconds": 60}, wall_s=1) == "wall_timeout"
        assert time.perf_counter() - t0 < 8
        assert await _kind(pool, "_crash", {}) in {"crash", "killed"}
        assert await _kind(pool, "_garbage", {}) == "malformed"
        assert await _kind(pool, "_big", {"chars": 3_000_000}) == "output_too_large"
        assert await _kind(pool, "no-such-kind", {}) == "unsupported_kind"
        assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_worker_capabilities_are_restricted() -> None:
    pool = _pool()
    try:
        for what in ("net", "fork", "write"):
            res, _ = await pool.run("_probe", {"what": what}, cpu_s=2, wall_s=20, queue_s=5)
            if what == "net" or (
                what in ("fork", "write") and (CAPS.no_fork if what == "fork" else CAPS.no_file_write)
            ):
                if what == "fork" and hasattr(os, "geteuid") and os.geteuid() == 0:
                    continue  # RLIMIT_NPROC does not bind root (documented)
                assert res["text"].startswith("denied"), (what, res["text"])
        if CAPS.no_new_descriptors:
            # kernel-enforced (RLIMIT_NOFILE): no local file can be read and no socket opened, even
            # by code that bypasses the patched socket module
            for what, extra in (("read", {"path": __file__}), ("raw_socket", {})):
                res, _ = await pool.run("_probe", {"what": what, **extra}, cpu_s=2, wall_s=20, queue_s=5)
                # EMFILE (RLIMIT_NOFILE) or, on Linux, EPERM from the seccomp filter first (ADR-0025)
                assert res["text"] in ("denied:OSError", "denied:PermissionError"), (what, res["text"])
            # and extraction still works after the cap
            assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"
        res, _ = await pool.run("_probe", {"what": "env"}, cpu_s=2, wall_s=20, queue_s=5)
        keys = set(res["text"].split(","))
        assert keys <= {"PATH", "SYSTEMROOT", "LC_CTYPE", "__CF_USER_TEXT_ENCODING", "COMSPEC", "PATHEXT"}
        assert not any("TOKEN" in k or "KEY" in k or "SECRET" in k or k == "HOME" for k in keys)
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_restart_budget_is_bounded() -> None:
    pool = _pool(max_restarts=2, restart_window_s=60)
    try:
        kinds = [await _kind(pool, "_crash", {}) for _ in range(4)]
        assert kinds[:2] == [kinds[0], kinds[0]] and kinds[0] in {"crash", "killed"}
        assert kinds[2:] == ["restart_limit", "restart_limit"]
        assert pool.stats["started"] <= 3
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_queue_saturation_times_out_without_holding_a_slot() -> None:
    pool = _pool()
    try:
        async with anyio.create_task_group() as tg:
            tg.start_soon(
                _kind,
                pool,
                "_sleep",
                {"seconds": 2},
            )
            await anyio.sleep(0.3)
            t0 = time.perf_counter()
            with pytest.raises(IsolationError) as ei:
                await pool.run("html", {"html": HTML, "url": "u"}, cpu_s=1, wall_s=5, queue_s=0.3)
            assert ei.value.kind == "queue_timeout" and time.perf_counter() - t0 < 2
        assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_cancellation_kills_the_running_parse_and_frees_the_slot() -> None:
    pool = _pool()
    try:
        await pool.start(1)
        pid = pool.live_pids[0]
        with anyio.move_on_after(0.5):
            await pool.run("_burn", {"seconds": 60}, cpu_s=30, wall_s=60, queue_s=5)
        t0 = time.perf_counter()
        while _alive(pid) and time.perf_counter() - t0 < 5:
            await anyio.sleep(0.05)
        assert not _alive(pid), "the cancelled parse kept running"
        assert pool.stats["cancelled"] == 1
        assert await _kind(pool, "html", {"html": HTML, "url": "https://x.example/"}) == "ok"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_shutdown_leaves_no_worker_processes() -> None:
    pool = _pool(size=3)
    await pool.start(3)
    pids = pool.live_pids
    assert len(pids) == 3
    await pool.aclose()
    t0 = time.perf_counter()
    while any(_alive(p) for p in pids) and time.perf_counter() - t0 < 5:
        await anyio.sleep(0.05)
    assert not any(_alive(p) for p in pids)
    with pytest.raises(IsolationError):
        await pool.run("html", {"html": HTML, "url": "u"}, cpu_s=1, wall_s=1, queue_s=1)


def test_strict_mode_only_where_hard_limits_exist() -> None:
    if CAPS.strict_available:
        WorkerPool(strict=True)
    else:
        with pytest.raises(IsolationUnavailable):
            WorkerPool(strict=True)


@pytest.mark.anyio
async def test_oversized_input_rejected_before_any_worker_starts() -> None:
    pool = _pool()
    try:
        assert await _kind(pool, "html", {"html": "x" * (25 * 1024 * 1024), "url": "u"}) == "input_too_large"
        assert pool.stats["started"] == 0
    finally:
        await pool.aclose()
