#!/usr/bin/env python3
"""End-to-end strict-profile check inside a memory-limited container (REQ-BUD-004, ADR-0026, ADR-0033).

Run by the CI ``container`` job inside the real image, which has a cgroup v2 ``memory.max`` set
by ``docker run --memory`` (the job runs it several times: repetitions, not one passing run):

    docker run --memory 768m --memory-swap 768m -e DRE_ISOLATION=strict \\
        -v "$PWD/scripts:/check:ro" -v "$PWD/tests/fixtures/corpus:/corpus:ro" \\
        --entrypoint python dre-mcp:ci /check/container_strict_check.py /corpus

REG-039 (2026-12-09): the earlier stage 4 gave one worker 4x the ceiling to show that the OOM
killer picks the worker. It does, but 0.6-1.6 ms later it sometimes also killed the service. The
memory envelope (ADR-0033) now refuses that configuration at start-up, so stage 4 checks:

1. The service ceiling is detected, and every strict protection is available.
2. With the largest per-worker ``memory_mb`` that fits two workers in the envelope, a strict
   engine starts and completes a fixture research request.
3. A worker whose ``RLIMIT_AS`` is below the ceiling fails with ``memory_limit``.
4. (a) The original configuration (one worker allowed 4x the ceiling) and the default
   configuration (2 x 768 MiB) are **refused at start-up**, before any worker exists.
   (b) The original pathological workload, two concurrent workers each allocating 4x the
   ceiling, repeated for several rounds under the validated envelope: every allocation fails
   inside its worker (``memory_limit``), the workers are replaced, and the cgroup's ``oom_kill``
   counter does not move.
   (c) Two workers hold real resident memory near their limits; a third round is cancelled
   while they hold it: the workers are killed and reaped and every reservation is released.
   (d) The pool serves afterwards; this process (the service) is alive; ``memory.peak`` stayed
   below the ceiling.

It prints one JSON report, and exits non-zero on any failed check.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import anyio

from dre.config.settings import load_settings
from dre.isolation.envelope import (
    cgroup_unreclaimable_bytes,
    max_worker_memory_mb,
    process_rss_bytes,
    read_memory_scope,
)
from dre.isolation.limits import capabilities
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool
from dre.isolation.protocol import MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES
from dre.orchestration.factory import create_engine

_CG = Path("/sys/fs/cgroup")


def cgroup_state() -> dict[str, Any]:
    """REG-039 diagnostics: the container cgroup's memory counters at this moment."""
    out: dict[str, Any] = {}
    for f in ("memory.current", "memory.peak", "memory.max", "memory.oom.group", "memory.swap.max"):
        try:
            out[f] = (_CG / f).read_text().strip()
        except OSError:
            out[f] = None
    for f in ("memory.events", "memory.events.local"):
        try:
            out[f] = dict(line.split() for line in (_CG / f).read_text().splitlines())
        except (OSError, ValueError):
            out[f] = None
    try:
        out["self_oom_score_adj"] = Path("/proc/self/oom_score_adj").read_text().strip()
        out["self_rss_kb"] = next(
            int(x.split()[1])
            for x in Path("/proc/self/status").read_text().splitlines()
            if x.startswith("VmRSS")
        )
    except (OSError, StopIteration, ValueError):
        pass
    return out


TRACE: list[dict[str, Any]] = []


def stage(name: str) -> None:
    """Progress on stderr, flushed: if this process is killed (REG-039) the log shows where.

    Each line carries the cgroup's memory counters (oom, oom_kill, oom_group_kill, peak), so a
    kill of this process can be told apart from a worker kill or a whole-group kill."""
    st = cgroup_state()
    TRACE.append({"stage": name, **st})
    print(
        f"[strict-check pid={os.getpid()}] {name} cgroup={json.dumps(st, sort_keys=True)}",
        file=sys.stderr,
        flush=True,
    )


def _events() -> dict[str, int]:
    st = cgroup_state().get("memory.events") or {}
    return {k: int(v) for k, v in st.items()}


def _strict_settings(**iso_update: Any) -> Any:
    settings = load_settings()  # bundled config; DRE_ISOLATION=strict from the environment
    d = settings.defaults
    iso = d.isolation.model_copy(update=iso_update)
    return settings.model_copy(update={"defaults": d.model_copy(update={"isolation": iso})})


ROUNDS = 5
SERVICE_RESERVE_MB = 256  # declared for this check; start-up proves the measured floor fits


async def main(corpus: Path) -> dict[str, Any]:
    stage("start")
    rep: dict[str, Any] = {"checks": {}}
    ok = rep["checks"]
    scope = read_memory_scope()
    ceiling = scope.ceiling
    caps = capabilities()
    rep["ceiling_bytes"] = ceiling
    rep["memory_scope"] = {"limiting_dir": scope.limiting_dir, "levels": scope.levels, "reason": scope.reason}
    rep["capabilities"] = {
        "hard_cpu": caps.hard_cpu,
        "hard_memory": caps.hard_memory,
        "syscall_filter": caps.syscall_filter,
    }
    ok["ceiling_detected"] = ceiling is not None and ceiling > 0
    ok["strict_available"] = bool(caps.strict_available)
    ok["strict_configured"] = load_settings().defaults.isolation.mode == "strict"
    assert ceiling is not None
    base = load_settings().defaults.isolation
    mem_mb = (
        max_worker_memory_mb(
            ceiling=ceiling,
            count=2,
            service_reserve_mb=SERVICE_RESERVE_MB,
            kernel_overhead_mb=base.worker_kernel_overhead_mb,
            headroom_mb=base.memory_headroom_mb,
            ipc_bytes_per_worker=MAX_REQUEST_BYTES + 2 * MAX_RESPONSE_BYTES,
            other_consumers=max(
                0, (cgroup_unreclaimable_bytes(scope.limiting_dir or "/") or 0) - (process_rss_bytes() or 0)
            ),
        )
        - 8
    )  # margin for growth of other consumers between this estimate and admission
    rep["worker_memory_mb"] = mem_mb
    ok["two_workers_fit"] = mem_mb >= 128

    # 2. admitted strict engine, real research
    stage(f"2 strict research (2 workers x {mem_mb} MiB, reserve {SERVICE_RESERVE_MB} MiB)")
    fit = _strict_settings(workers=2, memory_mb=mem_mb, service_reserve_mb=SERVICE_RESERVE_MB)
    eng = create_engine(fit, backend="fixture", fixture_dir=corpus)
    envelope = eng.memory_envelope
    rep["memory_plan"] = eng.memory_plan
    ok["envelope_admitted"] = envelope is not None
    try:
        packet = await eng.research(
            {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]}
        )
        rep["strict_status"] = packet.status
        ok["strict_research_complete"] = packet.status == "COMPLETE" and bool(packet.evidence)
    finally:
        await eng.aclose()
    assert envelope is not None
    ok["engine_released_reservations"] = envelope.reserved == 0

    # 3. per-worker address-space limit below the service ceiling
    stage("3 RLIMIT_AS worker")
    small = WorkerPool(test_hooks=True, size=1, memory_mb=mem_mb, strict=True, envelope=envelope)
    try:
        try:
            await small.run("_alloc", {"mb": 2048}, cpu_s=10, wall_s=60, queue_s=10)
            rep["rlimit_kind"] = "none"
        except IsolationError as exc:
            rep["rlimit_kind"] = exc.kind
        ok["rlimit_as_memory_limit"] = rep["rlimit_kind"] == "memory_limit"
    finally:
        await small.aclose()

    # 4a. unsafe configurations are refused before any worker exists
    big_mb = int(ceiling / (1024 * 1024)) * 4
    stage(f"4a admission: 1 x {big_mb} MiB and the defaults against a {ceiling} byte ceiling")
    refusals: dict[str, str] = {}
    for name, upd in {
        "original_4x_ceiling": {"workers": 1, "memory_mb": min(big_mb, 16384)},
        "defaults_2x768": {"workers": base.workers, "memory_mb": base.memory_mb},
    }.items():
        try:
            e = create_engine(_strict_settings(**upd), backend="fixture", fixture_dir=corpus)
            await e.aclose()
            refusals[name] = "admitted"
        except IsolationUnavailable as exc:
            refusals[name] = str(exc)[:300]
    rep["admission_refusals"] = refusals
    ok["unsafe_configurations_refused"] = all("REG-039" in v for v in refusals.values())

    # 4b. the original pathological workload, repeated, under the validated envelope
    ev0 = _events()
    # failure-driven replacements: 2 per round plus the cancelled round (restart limit, ADR-0021)
    pool = WorkerPool(
        test_hooks=True, size=2, memory_mb=mem_mb, strict=True, envelope=envelope, max_restarts=4 * ROUNDS + 8
    )
    kinds: list[str] = []
    try:

        async def hog(mb: int, hold_s: float = 0.0) -> None:
            try:
                await pool.run("_alloc", {"mb": mb, "hold_s": hold_s}, cpu_s=30, wall_s=120, queue_s=30)
                kinds.append("ok")
            except IsolationError as exc:
                kinds.append(exc.kind)

        for r in range(ROUNDS):
            stage(f"4b round {r + 1}/{ROUNDS}: 2 concurrent workers allocating {big_mb} MiB each")
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog, big_mb)
                tg.start_soon(hog, big_mb)
        rep["pathological_kinds"] = kinds
        ok["pathological_rounds_memory_limit"] = kinds == ["memory_limit"] * (2 * ROUNDS)
        # 4c. real resident memory near the limit, then cancelled while held
        near = max(16, mem_mb - 120)  # the interpreter itself takes about 100 MiB of address space
        stage(f"4c resident {near} MiB x 2, held")
        kinds.clear()
        async with anyio.create_task_group() as tg:
            tg.start_soon(hog, near, 0.5)
            tg.start_soon(hog, near, 0.5)
        rep["resident_kinds"] = list(kinds)
        ok["resident_near_limit_completes"] = kinds == ["ok", "ok"]
        stage("4c resident, cancelled while held")
        kinds.clear()
        with anyio.move_on_after(2.0):
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog, near, 60.0)
                tg.start_soon(hog, near, 60.0)
        ok["cancel_reaps_and_releases"] = pool.live_pids == [] and envelope.reserved == 0
        # 4d. replacement workers serve
        res, _ = await pool.run("_probe", {"what": "env"}, cpu_s=5, wall_s=30, queue_s=10)
        ok["pool_serves_after_pressure"] = "PATH" in res["text"]
        rep["pool_stats"] = dict(pool.stats)
    finally:
        await pool.aclose()
    ev1 = _events()
    rep["memory_events_before"] = ev0
    rep["memory_events_after"] = ev1
    ok["no_cgroup_oom_kill"] = ev1.get("oom_kill", 0) == ev0.get("oom_kill", 0)
    ok["reservations_released"] = envelope.reserved == 0
    rep["envelope_peak_reserved_mib"] = envelope.peak_reserved // (1024 * 1024)
    rep["envelope_refusals"] = {"capacity": envelope.refusals, "service": envelope.service_refusals}
    peak = cgroup_state().get("memory.peak")
    rep["memory_peak_bytes"] = int(peak) if peak and peak.isdigit() else None
    ok["peak_below_ceiling"] = rep["memory_peak_bytes"] is None or rep["memory_peak_bytes"] < ceiling
    rep["service_pid_alive"] = os.getpid()
    rep["ok"] = all(ok.values())
    stage("done")
    rep["reg039_trace"] = TRACE
    return rep


if __name__ == "__main__":
    report = anyio.run(main, Path(sys.argv[1] if len(sys.argv) > 1 else "/corpus"))
    print(json.dumps(report, indent=2, default=str))
    sys.exit(0 if report["ok"] else 1)
