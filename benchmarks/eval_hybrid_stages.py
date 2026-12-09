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
- **concurrency:** 4 worst-case requests at once, 1 s allowance each.
- **stage worker mechanics:** cold start, warm round trip (a 1-passage scoring stage), a 1 MB
  scoring stage (1,000 passages: scoring compute plus IPC, not IPC alone), cancellation to
  reaped, and process cleanup after close.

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


async def worst_case(settings: Settings) -> dict[str, Any]:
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

        async def one(eng: Any, cpu_ms: int | None) -> dict[str, Any]:
            if cpu_ms is not None:
                prof = eng.settings.budgets.profiles["deep"]
                eng.settings.budgets.profiles["deep"] = prof.model_copy(update={"cpu_ms": cpu_ms})
            diag: dict[str, Any] = {}
            t_cpu, t_wall = time.thread_time(), time.perf_counter()
            p = await eng.research(req, diagnostics=diag)
            p.model_dump_json()
            return {
                "allowance_ms": eng.settings.budgets.profiles["deep"].cpu_ms,
                "service_thread_cpu_ms": round((time.thread_time() - t_cpu) * 1000, 1),
                "wall_ms": round((time.perf_counter() - t_wall) * 1000, 1),
                "cpu_ms_charged": diag.get("cpu_ms_charged"),
                "status": str(p.status.value),
                "evidence": len(p.evidence),
                "stage_failures": {
                    k: v for k, v in diag.items() if str(k).startswith(("stage_failed", "stage_refused"))
                },
            }

        with mock.patch.object(engine_mod, "extract_document", fake_extract):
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
            full = int(out["hybrid_unbounded"]["cpu_ms_charged"] or 0)
            fixed = (500, 1000, 2000, 4000)
            near = [a for a in (int(full * 0.9), int(full * 0.97)) if a > 0 and a not in fixed]
            for allowance in sorted({*fixed, *near}):
                s = _iso(settings.model_copy(deep=True), mode="process", stage_workers="on")
                eng = _engine(s, root)
                try:
                    r = await one(eng, allowance)
                    r["overshoot_ms"] = round((r["cpu_ms_charged"] or 0) - allowance, 1)
                    rows.append(r)
                finally:
                    await eng.aclose()
            out["hybrid_allowances"] = rows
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
                "max_overshoot_ms": round(max((r["cpu_ms_charged"] or 0) - 1000 for r in conc), 1),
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
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--skip-worst", action="store_true")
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
        rep["worst_case"] = anyio.run(worst_case, load_settings(REPO / "config", cache__enabled=False))
    eq = rep["equivalence"]
    rep["ok"] = (
        not eq["differences"]
        and not eq["stage_workers_alive_after_close"]
        and not rep["mechanics"]["alive_after_close"]
        and rep["mechanics"]["live_after_cancel"] == 0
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
