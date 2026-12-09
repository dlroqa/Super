#!/usr/bin/env python3
"""End-to-end strict-profile check inside a memory-limited container (REQ-BUD-004, ADR-0026).

Run by the CI ``container`` job inside the real image, which has a cgroup v2 ``memory.max`` set
by ``docker run --memory``:

    docker run --memory 768m --memory-swap 768m -e DRE_ISOLATION=strict \\
        -v "$PWD/scripts:/check:ro" -v "$PWD/tests/fixtures/corpus:/corpus:ro" \\
        --entrypoint python dre-mcp:ci /check/container_strict_check.py /corpus

It checks four things:

1. The service ceiling is detected from the container's cgroup, and every strict protection is
   available: hard CPU, hard memory, and the system-call filter.
2. A strict engine starts and completes a fixture research request.
3. A worker whose ``RLIMIT_AS`` is below the ceiling fails with ``memory_limit``.
4. A worker allowed more than the ceiling is the process the kernel OOM killer picks
   (``oom_score_adj`` 1000). The request sees ``killed``, this service process survives, and
   the pool serves again.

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
from dre.isolation.limits import capabilities, service_memory_ceiling
from dre.isolation.pool import IsolationError, WorkerPool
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


async def main(corpus: Path) -> dict[str, Any]:
    stage("start")
    rep: dict[str, Any] = {"checks": {}}
    ok = rep["checks"]
    ceiling = service_memory_ceiling()
    caps = capabilities()
    rep["ceiling_bytes"] = ceiling
    rep["capabilities"] = {
        "hard_cpu": caps.hard_cpu,
        "hard_memory": caps.hard_memory,
        "syscall_filter": caps.syscall_filter,
    }
    ok["ceiling_detected"] = ceiling is not None and ceiling > 0
    ok["strict_available"] = bool(caps.strict_available)

    settings = load_settings()  # bundled config; DRE_ISOLATION=strict from the environment
    ok["strict_configured"] = settings.defaults.isolation.mode == "strict"
    stage("2 strict research")
    eng = create_engine(settings, backend="fixture", fixture_dir=corpus)
    try:
        packet = await eng.research(
            {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]}
        )
        rep["strict_status"] = packet.status
        ok["strict_research_complete"] = packet.status == "COMPLETE" and bool(packet.evidence)
    finally:
        await eng.aclose()

    # 3. per-worker address-space limit below the service ceiling
    stage("3 RLIMIT_AS worker")
    small = WorkerPool(test_hooks=True, size=1, memory_mb=256)
    try:
        try:
            await small.run("_alloc", {"mb": 2048}, cpu_s=10, wall_s=60, queue_s=10)
            rep["rlimit_kind"] = "none"
        except IsolationError as exc:
            rep["rlimit_kind"] = exc.kind
        ok["rlimit_as_memory_limit"] = rep["rlimit_kind"] == "memory_limit"
    finally:
        await small.aclose()

    # 4. worker allowed more than the ceiling: the cgroup OOM killer must choose the worker
    assert ceiling is not None
    big_mb = int(ceiling / (1024 * 1024)) * 4
    stage(f"4 OOM worker ({big_mb} MB against a {ceiling} byte ceiling)")
    big = WorkerPool(test_hooks=True, size=1, memory_mb=big_mb)
    try:
        try:
            await big.run("_alloc", {"mb": big_mb}, cpu_s=30, wall_s=120, queue_s=10)
            rep["oom_kind"] = "none"
        except IsolationError as exc:
            rep["oom_kind"] = exc.kind
        ok["oom_killed_worker_not_service"] = rep["oom_kind"] == "killed"  # SIGKILL from the OOM killer
        stage(f"4 OOM outcome: {rep['oom_kind']}")
        res, _ = await big.run("_probe", {"what": "env"}, cpu_s=5, wall_s=30, queue_s=10)
        ok["pool_serves_after_oom"] = "PATH" in res["text"]
    finally:
        await big.aclose()
    rep["service_pid_alive"] = os.getpid()
    rep["ok"] = all(ok.values())
    stage("done")
    rep["reg039_trace"] = TRACE
    return rep


if __name__ == "__main__":
    report = anyio.run(main, Path(sys.argv[1] if len(sys.argv) > 1 else "/corpus"))
    print(json.dumps(report, indent=2, default=str))
    sys.exit(0 if report["ok"] else 1)
