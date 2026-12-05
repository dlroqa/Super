"""Fixture benchmark (Baseline B: deterministic DRE) on recorded fixtures.

Measures backend-only behaviour: latency (cold = empty cache, warm = populated cache),
serialized result tokens (conservative estimate), evidence recall against expected
substrings, citation correctness (every passage verbatim in its cited source document and
every source_id resolvable), numeric integrity, and duplicate-query elimination.

NOT measured here (reported as NOT MEASURED): live web latency, Baseline A (host-controlled
agentic loop) and Baseline C (auxiliary models), real host inference rounds/costs.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre import __version__  # noqa: E402
from dre.cache.store import Cache  # noqa: E402
from dre.compression.extractive import estimate_tokens  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.providers.fixture import FixtureProvider  # noqa: E402

CORPUS = REPO / "tests" / "fixtures" / "corpus"
DATASET = REPO / "benchmarks" / "datasets" / "fixture_v1.jsonl"


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO, check=False
        )
    except OSError:
        return "unknown"
    return out.stdout.strip() or "unknown"


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(q * (len(s) - 1))))
    return s[k]


def citation_ok(packet: Any, engine: Any) -> bool:
    ids = {s.id: s for s in packet.sources}
    for e in packet.evidence:
        src = ids.get(e.source_id)
        if src is None:
            return False
        if e.snippet_only:
            continue
        doc = next((d for d in engine.fetcher.corpus.docs if d.url == src.url), None)
        if doc is None:
            return False
        from dre.compression.extractive import verify_integrity
        from dre.evidence.extraction import _extract_sync

        text, _, _ = _extract_sync(doc.path.read_text(encoding="utf-8"), doc.url, 50_000)
        if not verify_integrity(e.passage, text):
            return False
    return True


async def run(reps: int) -> dict[str, Any]:
    cases = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    settings = load_settings(REPO / "config")
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in cases:
            cache = Cache(sqlite_path=Path(tmp) / f"{case['id']}.sqlite3")
            engine = create_engine(settings, backend="fixture", fixture_dir=CORPUS, cache=cache)
            t0 = time.perf_counter()
            cold = await engine.research(case["request"])
            cold_ms = (time.perf_counter() - t0) * 1000
            warm_ms = []
            for _ in range(reps):
                t1 = time.perf_counter()
                warm = await engine.research(case["request"])
                warm_ms.append((time.perf_counter() - t1) * 1000)
            text = cold.to_compact_json()
            passages = " ".join(e.passage for e in cold.evidence)
            exp = case.get("expected", [])
            recall = (sum(x in passages for x in exp) / len(exp)) if exp else None
            numerics = case.get("numerics", [])
            num_ok = all(
                n in passages
                for n in numerics
                if any(n in d.path.read_text() for d in engine.fetcher.corpus.docs)
            )
            provider = engine.provider
            assert isinstance(provider, FixtureProvider)
            r = {
                "id": case["id"],
                "category": case["category"],
                "status": cold.status.value,
                "expected_status_ok": cold.status.value == case.get("expected_status", cold.status.value),
                "cold_ms": round(cold_ms, 2),
                "warm_ms_p50": round(pct(warm_ms, 0.5), 2),
                "warm_ms_p95": round(pct(warm_ms, 0.95), 2),
                "result_tokens_est": estimate_tokens(text),
                "evidence_items": len(cold.evidence),
                "sources": len(cold.sources),
                "pages_fetched_cold": cold.metrics.pages_fetched,
                "pages_fetched_warm": warm.metrics.pages_fetched,
                "cache_hits_warm": warm.metrics.cache_hits,
                "provider_calls_cold": len(set(provider.calls)),
                "evidence_recall": recall,
                "citation_correct": citation_ok(cold, engine),
                "numeric_integrity": num_ok,
                "forbidden_absent": all(f not in text.casefold() for f in case.get("forbidden", [])),
            }
            if "expected_executed_queries" in case:
                r["duplicate_queries_eliminated"] = (
                    cold.metrics.queries_executed == case["expected_executed_queries"]
                )
            results.append(r)
            await engine.aclose()
    recalls = [r["evidence_recall"] for r in results if r["evidence_recall"] is not None]
    return {
        "benchmark": "fixture_v1",
        "baseline": "B (deterministic DRE, fixture backend)",
        "date": datetime.now(UTC).isoformat(),
        "commit": git_commit(),
        "dre_version": __version__,
        "config_fingerprint": settings.fingerprint(),
        "runner": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "machine": platform.machine(),
        },
        "repetitions_warm": reps,
        "summary": {
            "cases": len(results),
            "mean_evidence_recall": round(statistics.mean(recalls), 4) if recalls else None,
            "citation_correctness": sum(r["citation_correct"] for r in results) / len(results),
            "numeric_integrity": sum(r["numeric_integrity"] for r in results) / len(results),
            "cold_ms_p50": round(pct([r["cold_ms"] for r in results], 0.5), 2),
            "cold_ms_p95": round(pct([r["cold_ms"] for r in results], 0.95), 2),
            "warm_ms_p50": round(pct([r["warm_ms_p50"] for r in results], 0.5), 2),
            "warm_ms_p95": round(pct([r["warm_ms_p95"] for r in results], 0.95), 2),
            "max_result_tokens_est": max(r["result_tokens_est"] for r in results),
        },
        "not_measured": [
            "live web latency",
            "Baseline A (host-controlled agentic loop)",
            "Baseline C (auxiliary models)",
            "host inference rounds/tokens/cost",
            "CPU and peak memory",
        ],
        "cases": results,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# Fixture benchmark {rep['benchmark']}",
        "",
        f"- Date: {rep['date']}  ",
        f"- Commit: `{rep['commit']}`  ",
        f"- Config fingerprint: `{rep['config_fingerprint']}`  ",
        f"- Runner: {rep['runner']['platform']}, Python {rep['runner']['python']}  ",
        f"- Baseline: {rep['baseline']}; backend-only on recorded fixtures",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in s.items()]
    lines += ["", "Not measured: " + "; ".join(rep["not_measured"]) + "."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repetitions", type=int, default=5)
    ap.add_argument("--out", default="benchmarks/reports/local")
    args = ap.parse_args()
    rep = anyio.run(run, args.repetitions)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
