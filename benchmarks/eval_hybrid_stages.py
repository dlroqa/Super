"""Opt-in hybrid stage workers against the default architecture (ADR-0034, defect resolution §10).

Real DRE stage inputs:

- **fixture_v1** (the scored fixture suite): canonical and compact packets of the default
  (``process``) engine and the hybrid engine must be identical (evidence, citations, sources,
  coverage, status, limitations; timing metrics excluded). Latency per request, both engines.
- **worst case** (``eval_inprocess_cpu.py``: deep mode, 20 pages of 2,000,000 characters, 20
  facts): service-thread CPU (``time.thread_time``) default vs hybrid, the CPU charged to stage
  workers, wall time; then the same request at CPU allowances of 0.5, 1, 2 and 4 s: CPU charged
  minus allowance (overshoot) and the status.
  The same request is also run at 90 % and 97 % of the unbounded hybrid request's CPU. There,
  scoring finishes within the allowance and the cooperative stages after it remain (§9).
  Final integration directive §6/§9 (2026-12-09): overshoot is the **whole request**: the CPU
  ledger total ``cpu_ms_request`` (stage workers, parser workers, cooperative service CPU and
  finalization) minus the allowance. The historical figure, ``cpu_ms_charged`` minus the
  allowance, left finalization out (REG-047) and is kept as ``overshoot_charged_ms``.
  Further allowances: just below and just above the ledger value at which passage scoring
  completed in the unbounded request, and 25 / 50 / 75 % of the way from there to the request's
  total, so the allowance runs out during deduplication and finalization. Each allowance runs
  ``--repeat`` times; the worst overshoot is reported, not the best.
- **concurrency:** 4 worst-case requests at once, 1 s allowance each.
- **stage worker mechanics:** cold start, warm round trip (a 1-passage scoring stage), a 1 MB
  scoring stage (1,000 passages: scoring compute plus IPC, not IPC alone), cancellation to
  reaped during execution and during worker start-up, and process cleanup after close.

Single run per configuration; a diagnostic, not a pass/fail gate except for equivalence and
cleanup, which must hold.

    python benchmarks/eval_hybrid_stages.py --out benchmarks/reports/hybrid_stages
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from unittest import mock

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO / "benchmarks")]

import eval_inprocess_cpu as worst  # noqa: E402

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import Settings, load_settings  # noqa: E402
from dre.orchestration import engine as engine_mod  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

CORPUS = REPO / "tests" / "fixtures" / "corpus"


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


def _comparable(p: Any, compact: bool) -> Any:
    """Retrieval timestamps and timing metrics differ between any two runs; nothing else may."""
    return _strip(json.loads(p.to_compact_json()) if compact else p.model_dump(mode="json"))


def _engine(settings: Settings, fixture_dir: Path) -> Any:
    return create_engine(
        settings,
        backend="fixture",
        fixture_dir=fixture_dir,
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )


def _alive(pids: list[int]) -> list[int]:
    out = []
    for pid in pids:
        try:
            os.kill(pid, 0)
            out.append(pid)
        except OSError:
            pass
    return out


def _children() -> list[str]:
    """Child processes of this benchmark still present, zombies included (Linux; else [])."""
    out = []
    me = str(os.getpid())
    for d in Path("/proc").glob("[0-9]*") if sys.platform == "linux" else []:
        try:
            st = (d / "stat").read_text()
        except OSError:
            continue
        fields = st.rsplit(")", 1)[1].split()
        if fields[1] == me:
            out.append(f"{d.name}:{fields[0]}")
    return out


async def equivalence(settings: Settings) -> dict[str, Any]:
    cases = [
        json.loads(x)
        for x in (REPO / "benchmarks/datasets/fixture_v1.jsonl").read_text().splitlines()
        if x.strip()
    ]
    base = _engine(_iso(settings, mode="process"), CORPUS)
    hyb = _engine(_iso(settings, mode="process", stage_workers="on"), CORPUS)
    same = {"canonical": 0, "compact": 0}
    diffs: list[str] = []
    lat: dict[str, list[float]] = {"default": [], "hybrid": []}
    try:
        for c in cases:
            t = time.perf_counter()
            a = await base.research(c["request"])
            lat["default"].append((time.perf_counter() - t) * 1000)
            t = time.perf_counter()
            b = await hyb.research(c["request"])
            lat["hybrid"].append((time.perf_counter() - t) * 1000)
            for rep, compact in (("canonical", False), ("compact", True)):
                if _comparable(a, compact) == _comparable(b, compact):
                    same[rep] += 1
                else:
                    diffs.append(f"{c['id']}/{rep}")
        pids = hyb.stage_pool.live_pids
        stats = dict(hyb.stage_pool.stats)
    finally:
        await base.aclose()
        await hyb.aclose()
    lat_s = {k: sorted(v) for k, v in lat.items()}
    return {
        "cases": len(cases),
        "identical": same,
        "differences": diffs,
        "latency_ms_p50": {k: round(v[len(v) // 2], 1) for k, v in lat_s.items()},
        "latency_ms_max": {k: round(v[-1], 1) for k, v in lat_s.items()},
        "stage_pool_stats": stats,
        "stage_workers_alive_after_close": _alive(pids),
    }


async def worst_case(settings: Settings, repeat: int = 1) -> dict[str, Any]:
    deep = settings.budgets.profiles["deep"]
    settings.budgets.profiles["deep"] = deep.model_copy(update={"target_sources_max": deep.page_fetches})
    out: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        extracted = worst.build_corpus(root, settings.security.max_parse_chars)

        async def fake_extract(raw: str, *, url: str, **_: Any) -> Any:
            await anyio.lowlevel.checkpoint()
            return extracted[url.split("#", 1)[0]]

        req = {
            "objective": worst._objective(),
            "mode": "deep",
            "required_facts": worst.FACTS,
            "max_evidence_tokens": settings.budgets.admin_ceilings.max_evidence_tokens,
        }

        scored_at: list[float] = []  # ledger CPU when each round's passage scoring returned
        orig_extract = engine_mod.ResearchEngine._extract_evidence

        async def extract_probe(self: Any, run: Any) -> None:
            await orig_extract(self, run)
            scored_at.append(run.budget.cpu_used_ms)

        async def one(eng: Any, cpu_ms: int | None) -> dict[str, Any]:
            if cpu_ms is not None:
                prof = eng.settings.budgets.profiles["deep"]
                eng.settings.budgets.profiles["deep"] = prof.model_copy(update={"cpu_ms": cpu_ms})
            diag: dict[str, Any] = {}
            scored_at.clear()
            t_cpu, t_wall = time.thread_time(), time.perf_counter()
            p = await eng.research(req, diagnostics=diag)
            service = (time.thread_time() - t_cpu) * 1000
            p.model_dump_json()
            allowance = eng.settings.budgets.profiles["deep"].cpu_ms
            total = diag.get("cpu_ms_request")
            worker = diag.get("cpu_ms_stage_workers")  # candidate builds only
            return {
                "allowance_ms": allowance,
                "cpu_ms_request": total,
                "overshoot_ms": round((total or 0) - allowance, 1),
                "cpu_ms_charged": diag.get("cpu_ms_charged"),
                "overshoot_charged_ms": round((diag.get("cpu_ms_charged") or 0) - allowance, 1),
                "service_thread_cpu_ms": round(service, 1),
                "stage_worker_cpu_ms": worker,
                "stage_wait_cpu_ms": diag.get("cpu_ms_stage_wait"),
                "ledger_at_last_scoring_ms": round(scored_at[-1], 1) if scored_at else None,
                "wall_ms": round((time.perf_counter() - t_wall) * 1000, 1),
                "status": str(p.status.value),
                "evidence": len(p.evidence),
                "stop": {
                    k: v
                    for k, v in diag.items()
                    if str(k).startswith(("stage_failed", "stage_refused", "stage_fallback"))
                },
            }

        with (
            mock.patch.object(engine_mod, "extract_document", fake_extract),
            mock.patch.object(engine_mod.ResearchEngine, "_extract_evidence", extract_probe),
        ):
            for name, upd in (
                ("default", {"mode": "process"}),
                ("hybrid", {"mode": "process", "stage_workers": "on"}),
            ):
                s = _iso(settings.model_copy(deep=True), **upd)
                s.budgets.profiles["deep"] = s.budgets.profiles["deep"].model_copy(update={"cpu_ms": 600_000})
                eng = _engine(s, root)
                try:
                    out[f"{name}_unbounded"] = await one(eng, None)
                finally:
                    await eng.aclose()
            rows = []
            # final consolidation §9: the four historical allowances, plus two just below the
            # unbounded hybrid request's own CPU. There, scoring completes within the allowance and
            # the cooperative stages after it (dedup, finalization) can still overshoot
            hu = out["hybrid_unbounded"]
            full = int(hu["cpu_ms_request"] or 0)
            scored = int(hu["ledger_at_last_scoring_ms"] or 0)
            labelled: dict[int, str] = {a: "fixed" for a in (500, 1000, 2000, 4000)}
            for a, why in (
                (int(full * 0.9), "90% of request"),
                (int(full * 0.97), "97% of request"),
                (int(scored * 0.97), "just before scoring completes"),
                (int(scored * 1.03), "just after scoring completes"),
                *(
                    (int(scored + f * (full - scored)), f"{int(f * 100)}% into dedup/finalization")
                    for f in (0.25, 0.5, 0.75)
                ),
            ):
                if a > 0:
                    labelled.setdefault(a, why)
            for allowance in sorted(labelled):
                runs = []
                for _ in range(max(1, repeat)):
                    s = _iso(settings.model_copy(deep=True), mode="process", stage_workers="on")
                    eng = _engine(s, root)
                    try:
                        runs.append(await one(eng, allowance))
                    finally:
                        await eng.aclose()
                worst_run = max(runs, key=lambda r: r["overshoot_ms"])
                worst_run["why"] = labelled[allowance]
                worst_run["overshoot_ms_all_runs"] = [r["overshoot_ms"] for r in runs]
                rows.append(worst_run)
            out["hybrid_allowances"] = rows
            out["max_overshoot_ms"] = max(r["overshoot_ms"] for r in rows)
            # concurrency: 4 requests at once, 1 s each
            s = _iso(settings.model_copy(deep=True), mode="process", stage_workers="on")
            s.budgets.profiles["deep"] = s.budgets.profiles["deep"].model_copy(update={"cpu_ms": 1000})
            eng = _engine(s, root)
            conc: list[dict[str, Any]] = []
            try:

                async def go() -> None:
                    conc.append(await one(eng, None))

                async with anyio.create_task_group() as tg:
                    for _ in range(4):
                        tg.start_soon(go)
                pids = eng.stage_pool.live_pids
            finally:
                await eng.aclose()
            out["hybrid_concurrent_4x1s"] = {
                "max_overshoot_ms": round(max(r["overshoot_ms"] for r in conc), 1),
                "max_overshoot_charged_ms": round(max(r["overshoot_charged_ms"] for r in conc), 1),
                "statuses": sorted(r["status"] for r in conc),
                "stage_workers_alive_after_close": _alive(pids),
            }
    return out


async def mechanics(settings: Settings) -> dict[str, Any]:
    eng = _engine(_iso(settings, mode="process", stage_workers="on"), CORPUS)
    pool = eng.stage_pool
    from dre.orchestration.engine import _validate_scores

    out: dict[str, Any] = {}
    try:
        row = [["Quillon 4.2 was released on 3 June 2025.", "Quillon", 1.0, False]]
        base = {
            "stage": "score_passages",
            "query_terms": ["quillon"],
            "aliases": [],
            "facts": [],
            "objective": "q",
            "wanted_ids": [],
        }
        t = time.perf_counter()
        await pool.run(
            "stage",
            {**base, "passages": row},
            cpu_s=5,
            wall_s=30,
            queue_s=30,
            validate=_validate_scores(1),
            structured=True,
        )
        out["cold_first_call_ms"] = round((time.perf_counter() - t) * 1000, 1)
        out["worker_start_ms"] = round(pool.last_start_ms or 0, 1)
        warm = []
        for _ in range(50):
            t = time.perf_counter()
            await pool.run(
                "stage",
                {**base, "passages": row},
                cpu_s=5,
                wall_s=30,
                queue_s=30,
                validate=_validate_scores(1),
                structured=True,
            )
            warm.append((time.perf_counter() - t) * 1000)
        warm.sort()
        out["warm_round_trip_ms_p50"] = round(warm[25], 3)
        big = [["word " * 200 + str(i), "ctx", 0.0, False] for i in range(1000)]  # ~1 MB of text
        payload = json.dumps(big)
        t = time.perf_counter()
        await pool.run(
            "stage",
            {**base, "passages": big},
            cpu_s=30,
            wall_s=60,
            queue_s=30,
            validate=_validate_scores(1000),
            structured=True,
        )
        out["one_mb_scoring_stage_ms_compute_and_ipc"] = round((time.perf_counter() - t) * 1000, 1)
        out["one_mb_payload_bytes"] = len(payload)
        # cancellation of a long stage (10,000 passages), cancel after 0.2 s
        huge = [["word " * 400 + str(i), "ctx", 0.0, False] for i in range(10_000)]
        t = time.perf_counter()
        with anyio.move_on_after(0.2):
            await pool.run(
                "stage",
                {**base, "passages": huge},
                cpu_s=60,
                wall_s=60,
                queue_s=30,
                validate=_validate_scores(10_000),
                structured=True,
            )
        out["cancel_to_reaped_ms"] = round((time.perf_counter() - t) * 1000 - 200, 1)
        out["live_after_cancel"] = len(pool.live_pids)
        pids = pool.live_pids
    finally:
        await eng.aclose()
    out["alive_after_close"] = _alive(pids)
    # cancellation during worker start-up: a cold pool, cancelled 50 ms into the first call
    eng = _engine(_iso(settings, mode="process", stage_workers="on"), CORPUS)
    pool = eng.stage_pool
    try:
        t = time.perf_counter()
        with anyio.move_on_after(0.05):
            await pool.run(
                "stage",
                {**base, "passages": row},
                cpu_s=5,
                wall_s=30,
                queue_s=30,
                validate=_validate_scores(1),
                structured=True,
            )
        out["startup_cancel_to_return_ms"] = round((time.perf_counter() - t) * 1000 - 50, 1)
        out["live_after_startup_cancel"] = len(pool.live_pids)
    finally:
        await eng.aclose()
    out["alive_after_startup_cancel_close"] = _children()
    out["children_after_all_closed"] = _children()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--skip-worst", action="store_true")
    ap.add_argument("--repeat", type=int, default=1, help="runs per worst-case allowance (worst reported)")
    a = ap.parse_args()
    settings = load_settings(REPO / "config", cache__enabled=False)
    rep: dict[str, Any] = {
        "benchmark": "hybrid_stages",
        "python": sys.version.split()[0],
        "platform": sys.platform,
    }
    rep["equivalence"] = anyio.run(equivalence, settings)
    rep["mechanics"] = anyio.run(mechanics, settings)
    if not a.skip_worst:
        rep["worst_case"] = anyio.run(
            worst_case, load_settings(REPO / "config", cache__enabled=False), a.repeat
        )
    eq = rep["equivalence"]
    rep["ok"] = (
        not eq["differences"]
        and not eq["stage_workers_alive_after_close"]
        and not rep["mechanics"]["alive_after_close"]
        and rep["mechanics"]["live_after_cancel"] == 0
        and rep["mechanics"]["live_after_startup_cancel"] == 0
        and not rep["mechanics"]["alive_after_startup_cancel_close"]
        and not rep.get("worst_case", {})
        .get("hybrid_concurrent_4x1s", {})
        .get("stage_workers_alive_after_close")
    )
    text = json.dumps(rep, indent=1, default=str)
    print(text)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "report.json").write_text(text)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
