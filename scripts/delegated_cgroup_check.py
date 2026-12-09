#!/usr/bin/env python3
"""Real-kernel check of the delegated worker cgroup (ADR-0035, final consolidation §6).

Run by the CI ``delegated-cgroup`` job on an ephemeral GitHub-hosted runner. Before this script
starts, the job acts as the **operator** (it is never done by DRE):

    /sys/fs/cgroup/dre-ci            memory.max 4G, +memory in subtree_control   (root-owned)
    /sys/fs/cgroup/dre-ci/dre        D: delegated to the runner user (dir, cgroup.procs,
                                     cgroup.subtree_control, cgroup.threads), +memory enabled
    /sys/fs/cgroup/dre-ci/dre/service  the leaf this process runs in
    /sys/fs/cgroup/dre-ci/nomem      delegated, but memory not enabled (refusal check)
    /sys/fs/cgroup/dre-ci/rootowned  not delegated (refusal check)

    DRE_CG_DELEGATED=/sys/fs/cgroup/dre-ci/dre python scripts/delegated_cgroup_check.py tests/fixtures/corpus

Checks (each a key of ``checks``; the script exits non-zero if any fails):

1. Refusals on the real kernel: missing delegation, a subtree not owned by the service, memory
   not enabled, a group above the ancestor ceiling, ``process`` mode.
2. A strict engine with the delegated group starts, completes a fixture research request, and
   its workers (parser and stage) are in the group, confirmed from ``/proc/<pid>/cgroup``.
3. Escape prevention: a worker cannot write the delegated root's or the service's
   ``cgroup.procs`` or its group's ``memory.max``; it is still in the group afterwards.
4. Worker memory exhaustion below ``RLIMIT_AS`` but above the group: the kernel's OOM killer acts
   inside the group (``memory_limit``), and the service's cgroup records no OOM kill.
5. Concurrent memory-intensive workers: same, repeated.
6. Cancellation under memory pressure: workers killed and reaped, reservations released, the
   group empty.
7. Replacement: the pool serves afterwards; reservations are released after close.
8. Start-up failure: a worker that cannot join is a start failure; nothing is left running.
9. The original REG-039 workload (two workers allocating 4x the ceiling) under the delegated
   configuration: every allocation ends as ``memory_limit``. The zero-filled pages are resident,
   so the group's ``memory.max`` (512 MiB) binds before ``RLIMIT_AS`` (1536 MiB): the kernel
   kills the worker inside the group. There is no OOM kill of the service.
10. Shutdown: ``engine.aclose`` removes the group; a group closed with a worker still inside
    kills it (``cgroup.kill``) and is removed.

It records the configured and ancestor ceilings, group and service memory, OOM counters, exit
kinds, remaining processes and start-up and request overhead with and without the group.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import anyio

from dre.config.settings import IsolationConfig, load_settings
from dre.isolation.cgroup import WorkerCgroup, proc_cgroup_path, read_events
from dre.isolation.envelope import MIB, process_rss_bytes, read_memory_scope
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool
from dre.orchestration.factory import create_engine

ROOT = Path("/sys/fs/cgroup")
D = os.environ.get("DRE_CG_DELEGATED", "/sys/fs/cgroup/dre-ci/dre")
NOMEM = os.environ.get("DRE_CG_NOMEM", "/sys/fs/cgroup/dre-ci/nomem")
ROOTOWNED = os.environ.get("DRE_CG_ROOTOWNED", "/sys/fs/cgroup/dre-ci/rootowned")
WORKER_MB = 1536  # RLIMIT_AS (address space) per parser worker: above the group, so the group binds
GROUP_MB = 512  # the worker group's memory.max (resident memory of all workers)
RESERVE_MB = 384
ROUNDS = 3
Q = {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]}


def _settings(**iso: Any) -> Any:
    s = load_settings(cache__enabled=False)
    d = s.defaults
    base = {"mode": "strict", "service_reserve_mb": RESERVE_MB, "workers": 2, "memory_mb": WORKER_MB}
    return s.model_copy(
        update={
            "defaults": d.model_copy(update={"isolation": d.isolation.model_copy(update={**base, **iso})})
        }
    )


def _delegated(**iso: Any) -> Any:
    base = {"worker_cgroup": "delegated", "worker_cgroup_path": D, "worker_cgroup_memory_mb": GROUP_MB}
    return _settings(**{**base, **iso})


def _own_dir() -> str:
    return str(ROOT / (proc_cgroup_path() or "/").lstrip("/"))


def _children() -> list[int]:
    """Live processes whose parent is this process (remaining-process check)."""
    me, out = os.getpid(), []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            raw = (p / "stat").read_bytes()
            fields = raw[raw.rfind(b")") + 2 :].split()
            if int(fields[1]) == me and fields[0] != b"Z":
                out.append(int(p.name))
        except (OSError, IndexError, ValueError):
            continue
    return out


def _gone(path: str) -> bool:
    return not os.path.exists(path)


def _groups_left() -> list[str]:
    return [n for n in os.listdir(D) if n.startswith("dre-workers-")]


def _read(path: str) -> str | None:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


async def _refused(settings: Any, corpus: Path) -> str:
    try:
        e = create_engine(settings, backend="fixture", fixture_dir=corpus)
    except (IsolationUnavailable, ValueError) as exc:
        return str(exc)[:400]
    await e.aclose()
    return "admitted"


async def main(corpus: Path) -> dict[str, Any]:
    rep: dict[str, Any] = {"checks": {}}
    ok = rep["checks"]
    own = _own_dir()
    scope = read_memory_scope()
    rep["setup"] = {
        "service_cgroup": own,
        "delegated": D,
        "delegated_subtree_control": _read(f"{D}/cgroup.subtree_control"),
        "ancestor_memory_max": scope.levels,
        "effective_ceiling_mib": scope.ceiling and scope.ceiling // MIB,
        "worker_rlimit_as_mib": WORKER_MB,
        "group_memory_max_mib": GROUP_MB,
        "kernel": os.uname().release,
    }
    svc_ev0 = read_events(own)

    # 1. refusals on the real kernel
    from pydantic import ValidationError

    refusals = {
        "missing_delegation": await _refused(_delegated(worker_cgroup_path=D + "-absent"), corpus),
        "not_owned": await _refused(_delegated(worker_cgroup_path=ROOTOWNED), corpus),
        "memory_not_enabled": await _refused(_delegated(worker_cgroup_path=NOMEM), corpus),
        "above_ancestor_ceiling": await _refused(
            _delegated(worker_cgroup_memory_mb=(scope.ceiling or 0) // MIB + 1024), corpus
        ),
    }
    # configuration validation, and the engine's own re-check for unvalidated settings
    try:
        IsolationConfig(
            mode="process", worker_cgroup="delegated", worker_cgroup_path=D, worker_cgroup_memory_mb=GROUP_MB
        )
        refusals["process_mode_config"] = "admitted"
    except ValidationError as exc:
        refusals["process_mode_config"] = str(exc).splitlines()[0][:200]
    refusals["process_mode_engine"] = await _refused(_delegated(mode="process"), corpus)
    rep["refusals"] = refusals
    ok["refusals_explicit"] = all(v != "admitted" for v in refusals.values())
    ok["no_group_left_by_refusals"] = not _groups_left()

    # 2. strict engine with the delegated group (parser and stage workers), and overhead
    timing: dict[str, Any] = {}
    for label, settings in (
        ("strict", _settings(memory_mb=512, stage_workers="on", stage_memory_mb=384)),
        ("strict_delegated", _delegated(memory_mb=512, stage_workers="on", stage_memory_mb=384)),
    ):
        t0 = time.perf_counter()
        eng = create_engine(settings, backend="fixture", fixture_dir=corpus)
        t_start = (time.perf_counter() - t0) * 1000
        lat = []
        try:
            for _ in range(3):
                t1 = time.perf_counter()
                p = await eng.research(Q)
                lat.append(round((time.perf_counter() - t1) * 1000, 1))
            timing[label] = {
                "engine_start_ms": round(t_start, 1),
                "request_ms_cold_then_warm": lat,
                "parser_worker_start_ms": eng.pool and eng.pool.last_start_ms,
                "stage_worker_start_ms": eng.stage_pool and eng.stage_pool.last_start_ms,
                "status": str(p.status),
            }
            if label == "strict_delegated":
                g = eng.worker_cgroup
                assert g is not None
                pids = (eng.pool.live_pids if eng.pool else []) + (
                    eng.stage_pool.live_pids if eng.stage_pool else []
                )
                rep["engine_group"] = {
                    "path": g.path,
                    "memory.max": _read(f"{g.path}/memory.max"),
                    "memory.swap.max": _read(f"{g.path}/memory.swap.max"),
                    "worker_pids": pids,
                    "group_pids": g.pids(),
                    "usage": g.usage(),
                }
                ok["research_complete_in_group"] = str(p.status).endswith("COMPLETE") and bool(p.evidence)
                ok["workers_confirmed_in_group"] = bool(pids) and all(g.contains(x) for x in pids)
                ok["stage_workers_in_group"] = bool(eng.stage_pool and eng.stage_pool.live_pids) and all(
                    g.contains(x) for x in (eng.stage_pool.live_pids if eng.stage_pool else [])
                )
                ok["service_outside_group"] = not g.contains(os.getpid())
                group_path = g.path
        finally:
            await eng.aclose()
    rep["overhead"] = timing
    ok["engine_close_removes_group"] = _gone(group_path)

    # 3-9 on one engine's group, with test-hook pools sharing its envelope
    eng = create_engine(_delegated(), backend="fixture", fixture_dir=corpus)
    g = eng.worker_cgroup
    env = eng.memory_envelope
    assert g is not None and env is not None
    rep["memory_plan"] = eng.memory_plan
    pool = WorkerPool(
        test_hooks=True, size=2, memory_mb=WORKER_MB, strict=True, envelope=env, cgroup=g, max_restarts=64
    )
    kinds: list[str] = []

    async def run(kind: str, payload: dict[str, Any], wall_s: float = 120) -> str:
        try:
            res, _ = await pool.run(kind, payload, cpu_s=60, wall_s=wall_s, queue_s=60)
            return str(res.get("text"))
        except IsolationError as exc:
            return f"error:{exc.kind}"

    async def hog(mb: int, hold_s: float = 0.0) -> None:
        r = await run("_alloc", {"mb": mb, "hold_s": hold_s})
        kinds.append("ok" if not r.startswith("error:") else r[6:])

    try:
        # 3. escape prevention
        probes = {
            "join_delegated_root": await run("_probe", {"what": "cgroup_write", "path": f"{D}/cgroup.procs"}),
            "join_service_leaf": await run("_probe", {"what": "cgroup_write", "path": f"{own}/cgroup.procs"}),
            "raise_group_memory_max": await run(
                "_probe", {"what": "cgroup_write", "path": f"{g.path}/memory.max", "value": "max"}
            ),
        }
        rep["escape_probes"] = probes
        ok["escape_denied"] = all(v.startswith("denied:") for v in probes.values())
        ok["still_in_group_after_probes"] = bool(pool.live_pids) and all(
            g.contains(x) for x in pool.live_pids
        )
        ok["group_limit_unchanged"] = _read(f"{g.path}/memory.max") == str(GROUP_MB * MIB)

        # 4. one worker above the group, below RLIMIT_AS
        ev0 = g.events()
        kinds.clear()
        await hog(GROUP_MB + 128)
        ev1 = g.events()
        rep["single_exhaustion"] = {"kinds": list(kinds), "group_events": ev1}
        ok["group_oom_contains_worker"] = kinds == ["memory_limit"] and ev1.get("oom_kill", 0) > ev0.get(
            "oom_kill", 0
        )

        # 5. concurrent memory-intensive workers, repeated
        kinds.clear()
        for _ in range(ROUNDS):
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog, int(GROUP_MB * 0.7))
                tg.start_soon(hog, int(GROUP_MB * 0.7))
        rep["concurrent_kinds"] = list(kinds)
        ok["concurrent_contained"] = set(kinds) <= {"ok", "memory_limit"} and "memory_limit" in kinds

        # 6. cancellation under memory pressure
        kinds.clear()
        with anyio.move_on_after(3.0):
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog, int(GROUP_MB * 0.3), 60.0)  # held below the group limit
                tg.start_soon(hog, int(GROUP_MB * 0.3), 60.0)
        t_c = time.monotonic()
        while g.pids() and time.monotonic() - t_c < 5:  # noqa: ASYNC110 - polling a kernel file
            await anyio.sleep(0.02)
        rep["after_cancel"] = {"live": pool.live_pids, "group_pids": g.pids(), "reserved": env.reserved}
        ok["cancel_reaps_and_releases"] = pool.live_pids == [] and env.reserved == 0 and g.pids() == []

        # 7. replacement
        ok["pool_serves_after_pressure"] = "PATH" in await run("_probe", {"what": "env"})

        # 9. the original REG-039 workload under the delegated configuration
        big = (scope.ceiling or 0) // MIB * 4
        kinds.clear()
        for _ in range(ROUNDS):
            async with anyio.create_task_group() as tg:
                tg.start_soon(hog, big)
                tg.start_soon(hog, big)
        rep["reg039_kinds"] = list(kinds)
        # memory_limit from RLIMIT_AS or, as the zero-filled allocation is resident and the group
        # (512 MiB) is below RLIMIT_AS (1536 MiB), from the group's OOM killer; never the service
        ok["reg039_workload_memory_limit"] = kinds == ["memory_limit"] * (2 * ROUNDS)
        rep["pool_stats"] = dict(pool.stats)
        rep["group_usage"] = g.usage()
        rep["group_events_after"] = g.events()
    finally:
        await pool.aclose()
    ok["reservations_released"] = env.reserved == 0

    # 8. start-up failure: a worker that cannot join
    g2 = WorkerCgroup.prepare(D, memory_max_bytes=256 * MIB, worker_budget_bytes=None)
    os.chmod(g2.procs_path, 0o444)
    bad = WorkerPool(size=1, memory_mb=512, strict=True, envelope=env, cgroup=g2)
    try:
        r = "ok"
        try:
            await bad.run(
                "html", {"html": "<p>x</p>", "url": "https://a.example/"}, cpu_s=2, wall_s=30, queue_s=10
            )
        except IsolationError as exc:
            r = exc.kind
    finally:
        await bad.aclose()
        os.chmod(g2.procs_path, 0o644)
    ok["join_failure_is_start_failure"] = r == "start_failed" and env.reserved == 0 and g2.pids() == []
    ok["group2_removed"] = g2.close() == [] and _gone(g2.path)

    # 10. shutdown: a group closed with a worker inside kills it and is removed
    straggler = WorkerPool(test_hooks=True, size=1, memory_mb=512, strict=True, cgroup=g)
    await straggler.start(1)
    inside = list(g.pids())
    left = g.close()
    await straggler.aclose()
    await eng.aclose()
    ok["close_kills_stragglers"] = bool(inside) and left == [] and _gone(g.path)

    svc_ev1 = read_events(own)
    rep["service_events_before"], rep["service_events_after"] = svc_ev0, svc_ev1
    ok["service_never_oom_killed"] = svc_ev1.get("oom_kill", 0) == svc_ev0.get("oom_kill", 0)
    rep["service_rss_mib"] = (process_rss_bytes() or 0) // MIB
    rep["remaining_children"] = _children()
    ok["no_remaining_processes"] = rep["remaining_children"] == []
    ok["no_group_left"] = not _groups_left()
    rep["ok"] = all(ok.values())
    return rep


if __name__ == "__main__":
    report = anyio.run(main, Path(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures/corpus"))
    print(json.dumps(report, indent=2, default=str))
    sys.exit(0 if report["ok"] else 1)
