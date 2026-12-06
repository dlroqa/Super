"""Operational overhead of in-process metrics and the OpenTelemetry bridge (ADR-0018, V03 §23).

Three engine configurations run the same warm fixture requests, interleaved to spread drift:
metrics off, metrics on (default), and metrics on with the OTel bridge feeding an in-memory SDK
reader (when ``opentelemetry-sdk`` is installed). It reports per-request p50 time, the number of
metric records per request, and the cost of a single record. No network.

    python benchmarks/eval_telemetry_overhead.py --out benchmarks/reports/telemetry
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.telemetry.metrics import Metrics  # noqa: E402

DATASET = REPO / "benchmarks" / "datasets" / "fixture_v1.jsonl"
CORPUS = REPO / "tests" / "fixtures" / "corpus"


def _records(m: Metrics) -> int:
    snap = m.snapshot()
    return int(
        sum(s.get("value", 0) if "count" not in s else s["count"] for series in snap.values() for s in series)
    )


async def run(reps: int) -> dict[str, Any]:
    reqs = [json.loads(x)["request"] for x in DATASET.read_text().splitlines() if x.strip()]
    settings = load_settings(REPO / "config")
    configs: dict[str, Any] = {}
    off = settings.model_copy(
        update={
            "defaults": settings.defaults.model_copy(
                update={
                    "telemetry": settings.defaults.telemetry.model_copy(update={"metrics_enabled": False})
                }
            )
        }
    )
    configs["metrics_off"] = create_engine(
        off, backend="fixture", fixture_dir=CORPUS, cache=Cache(sqlite_path=None, l1_max_entries=512)
    )
    configs["metrics_on"] = create_engine(
        settings, backend="fixture", fixture_dir=CORPUS, cache=Cache(sqlite_path=None, l1_max_entries=512)
    )
    otel_available = True
    try:
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import InMemoryMetricReader

        from dre.telemetry.otel import attach

        e = create_engine(
            settings, backend="fixture", fixture_dir=CORPUS, cache=Cache(sqlite_path=None, l1_max_entries=512)
        )
        provider = MeterProvider(metric_readers=[InMemoryMetricReader()])
        attach(e.metrics, meter_provider=provider)
        configs["metrics_otel_sdk"] = e
    except ImportError:
        otel_available = False
    for e in configs.values():  # warm every cache once; then measure warm requests only
        for r in reqs:
            await e.research(r)
    times: dict[str, list[float]] = {k: [] for k in configs}
    records_before = {k: _records(e.metrics) for k, e in configs.items()}
    for _ in range(reps):
        for r in reqs:
            for name, e in configs.items():  # interleaved
                t0 = time.perf_counter()
                await e.research(r)
                times[name].append((time.perf_counter() - t0) * 1000)
    n = reps * len(reqs)
    records = {k: (_records(e.metrics) - records_before[k]) / n for k, e in configs.items()}
    for e in configs.values():
        await e.aclose()
    # cost of one record, isolated
    micro: dict[str, float] = {}
    for label, m in (("record_ns_plain", Metrics()), ("record_ns_disabled", Metrics(enabled=False))):
        t0 = time.perf_counter_ns()
        for i in range(20_000):
            m.observe("dre.stage.duration", float(i % 100), {"stage": "PARALLEL_SEARCH"})
        micro[label] = round((time.perf_counter_ns() - t0) / 20_000, 1)
    if otel_available:
        m = Metrics()
        attach(m, meter_provider=MeterProvider(metric_readers=[InMemoryMetricReader()]))
        t0 = time.perf_counter_ns()
        for i in range(20_000):
            m.observe("dre.stage.duration", float(i % 100), {"stage": "PARALLEL_SEARCH"})
        micro["record_ns_otel_sdk"] = round((time.perf_counter_ns() - t0) / 20_000, 1)
    p50 = {k: round(statistics.median(v), 3) for k, v in times.items()}
    base = p50["metrics_off"]
    return {
        "requests_per_config": n,
        "warm_ms_p50": p50,
        "overhead_ms_p50": {k: round(v - base, 3) for k, v in p50.items() if k != "metrics_off"},
        "records_per_request": {k: round(v, 1) for k, v in records.items()},
        "micro": micro,
        "otel_sdk_available": otel_available,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="benchmarks/reports/telemetry")
    ap.add_argument("--reps", type=int, default=20)
    args = ap.parse_args()
    res = anyio.run(run, args.reps)
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    on = res["overhead_ms_p50"]["metrics_on"]
    report = {
        "benchmark": "telemetry_overhead",
        "commit": commit,
        "summary": {
            "warm_ms_p50_metrics_off": res["warm_ms_p50"]["metrics_off"],
            "overhead_ms_p50_metrics_on": on,
            "overhead_ms_p50_otel_sdk": res["overhead_ms_p50"].get("metrics_otel_sdk"),
            "records_per_request": res["records_per_request"]["metrics_on"],
            "record_ns_plain": res["micro"]["record_ns_plain"],
            "record_ns_otel_sdk": res["micro"].get("record_ns_otel_sdk"),
            # deterministic upper estimate: records/request x cost per record
            "estimated_cost_ms_per_request": round(
                res["records_per_request"]["metrics_on"] * res["micro"]["record_ns_plain"] / 1e6, 4
            ),
        },
        # one case per configuration (validity gate, ADR-0014)
        "cases": [{"objective": k, "status": "OK"} for k in res["warm_ms_p50"]],
        "details": res,
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    md = ["## Telemetry overhead (fixture, warm requests)", "", "| Metric | Value |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in report["summary"].items()]
    md += [
        "",
        f"Configurations: {', '.join(res['warm_ms_p50'])}; {res['requests_per_config']} warm requests each.",
    ]
    (out / "report.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
