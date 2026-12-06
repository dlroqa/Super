"""Fixture benchmark (Baseline B: deterministic DRE) on recorded fixtures.

Measures backend-only behaviour: latency (cold = empty cache, warm = populated cache),
serialized result tokens (conservative estimate), evidence recall against expected
substrings, citation correctness (every passage verbatim in its cited source document and
every source_id resolvable), numeric integrity, and duplicate-query elimination.

Also measured: CPU time per cold request (process time), peak Python heap during a cold
request (tracemalloc, separate run so it does not distort latency), process max RSS,
search/fetch counts, duplicate documents/passages eliminated, compression ratio, context
reduction (serialized result vs extracted document text) and - when ``tiktoken`` is
installed (``--group bench``) - actual BPE token counts of the serialized result vs the
conservative bytes/3 estimate.

NOT measured here (reported as NOT MEASURED): live web latency (see run_live_benchmark.py),
Baseline A (host-controlled agentic loop) and Baseline C (auxiliary models), real host
inference rounds/costs.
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
import tracemalloc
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


def tokenizer_counts(text: str) -> dict[str, int] | None:
    """Actual BPE token counts with OpenAI tokenizers, if installed. No Claude/Gemini
    tokenizer is available offline; those are NOT MEASURED."""
    try:
        import tiktoken
    except ImportError:
        return None
    return {enc: len(tiktoken.get_encoding(enc).encode(text)) for enc in ("o200k_base", "cl100k_base")}


def max_rss_mb() -> float | None:
    try:
        import resource
    except ImportError:  # Windows
        return None
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(rss / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(q * (len(s) - 1))))
    return s[k]


_NUM = __import__("re").compile(r"\d[\d,.]*\d|\d")


def numbers_preserved(packet: Any, engine: Any) -> bool:
    """Numeric integrity: every number in every returned passage occurs in its cited source."""
    from dre.evidence.extraction import _extract_sync

    ids = {s.id: s for s in packet.sources}
    for e in packet.evidence:
        src = ids.get(e.source_id)
        doc = next((d for d in engine.fetcher.corpus.docs if src and d.url == src.url), None)
        if doc is None:
            if e.snippet_only:
                continue
            return False
        text, _, _ = _extract_sync(doc.path.read_text(encoding="utf-8"), doc.url, 50_000)
        ref = text + " " + doc.snippet
        if not set(_NUM.findall(e.passage)) <= set(_NUM.findall(ref)):
            return False
    return True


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
            diag: dict[str, int] = {}
            c0 = time.process_time()
            t0 = time.perf_counter()
            cold = await engine.research(case["request"], diagnostics=diag)
            cold_ms = (time.perf_counter() - t0) * 1000
            cold_cpu_ms = (time.process_time() - c0) * 1000
            warm_ms = []
            warm_cpu_ms = []
            for _ in range(reps):
                c1 = time.process_time()
                t1 = time.perf_counter()
                warm = await engine.research(case["request"])
                warm_ms.append((time.perf_counter() - t1) * 1000)
                warm_cpu_ms.append((time.process_time() - c1) * 1000)
            # peak Python heap of one cold request, in a separate run with an empty cache
            mem_engine = create_engine(
                settings,
                backend="fixture",
                fixture_dir=CORPUS,
                cache=Cache(sqlite_path=None, l1_max_entries=0),
            )
            tracemalloc.start()
            await mem_engine.research(case["request"])
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            await mem_engine.aclose()
            text = cold.to_compact_json()
            toks = tokenizer_counts(text)
            cb, ca = diag.get("compressed_chars_before", 0), diag.get("compressed_chars_after", 0)
            passages = " ".join(e.passage for e in cold.evidence)
            exp = case.get("expected", [])
            recall = (sum(x in passages for x in exp) / len(exp)) if exp else None
            numerics = case.get("numerics", [])
            num_recall = all(
                n in passages
                for n in numerics
                if any(n in d.path.read_text() for d in engine.fetcher.corpus.docs)
            )
            # numeric evaluation v2 (V03 §20; the v1 `numeric_recall` above is kept unchanged):
            # relevant = numbers that are part of an expected answer; irrelevant = labelled
            # numerics that are not. Only relevant recall is a quality target.
            relevant = [x for x in exp if any(ch.isdigit() for ch in x)]
            irrelevant = [n for n in numerics if not any(n in x for x in exp)]
            num_recall_v2 = (sum(x in passages for x in relevant) / len(relevant)) if relevant else None
            irrelevant_kept = sum(n in passages for n in irrelevant)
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
                "cpu_ms_cold": round(cold_cpu_ms, 2),
                "cpu_ms_warm_p50": round(pct(warm_cpu_ms, 0.5), 2),
                "peak_heap_kb_cold": round(peak / 1024, 1),
                "result_tokens_est": estimate_tokens(text),
                "result_tokens_tiktoken": toks,
                "serialized_bytes": len(text.encode("utf-8")),
                "searches_cold": diag.get("search_attempts", 0),
                "queries_deduplicated": diag.get("queries_deduplicated", 0),
                "documents": diag.get("documents", 0),
                "duplicate_documents": diag.get("duplicate_documents", 0),
                "passages_before_dedup": diag.get("passages_before_dedup", 0),
                "passages_after_dedup": diag.get("passages_after_dedup", 0),
                "conflicts_kept": diag.get("conflicts_kept", 0),
                "compression_ratio": round(ca / cb, 4) if cb else None,
                # share of fetched document text NOT passed on as evidence passages (excludes
                # packet metadata, which dominates on these short fixture documents)
                "evidence_text_reduction": (
                    round(1 - diag["evidence_chars"] / diag["document_chars"], 4)
                    if diag.get("document_chars")
                    else None
                ),
                "evidence_items": len(cold.evidence),
                "sources": len(cold.sources),
                "pages_fetched_cold": cold.metrics.pages_fetched,
                "pages_fetched_warm": warm.metrics.pages_fetched,
                "cache_hits_warm": warm.metrics.cache_hits,
                "provider_calls_cold": len(set(provider.calls)),
                "evidence_recall": recall,
                "citation_correct": citation_ok(cold, engine),
                "numeric_recall": num_recall,
                "numeric_recall_relevant_v2": num_recall_v2,
                "irrelevant_numerics": len(irrelevant),
                "irrelevant_numerics_retained": irrelevant_kept,
                "numeric_integrity": numbers_preserved(cold, engine),
                "forbidden_absent": all(f not in text.casefold() for f in case.get("forbidden", [])),
            }
            if "expected_executed_queries" in case:
                r["duplicate_queries_eliminated"] = (
                    cold.metrics.queries_executed == case["expected_executed_queries"]
                )
            results.append(r)
            await engine.aclose()
    recalls = [r["evidence_recall"] for r in results if r["evidence_recall"] is not None]
    ratios = [r["compression_ratio"] for r in results if r["compression_ratio"] is not None]
    reductions = [r["evidence_text_reduction"] for r in results if r["evidence_text_reduction"] is not None]
    calib = [
        r["result_tokens_est"] / r["result_tokens_tiktoken"]["o200k_base"]
        for r in results
        if r["result_tokens_tiktoken"] and r["result_tokens_tiktoken"]["o200k_base"]
    ]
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
            "numeric_recall": sum(r["numeric_recall"] for r in results) / len(results),
            "numeric_recall_relevant_v2": (
                round(statistics.mean(v2), 4)
                if (
                    v2 := [
                        r["numeric_recall_relevant_v2"]
                        for r in results
                        if r["numeric_recall_relevant_v2"] is not None
                    ]
                )
                else None
            ),
            "irrelevant_numerics_retained_v2": (
                f"{sum(r['irrelevant_numerics_retained'] for r in results)}/"
                f"{sum(r['irrelevant_numerics'] for r in results)}"
            ),
            "cold_ms_p50": round(pct([r["cold_ms"] for r in results], 0.5), 2),
            "cold_ms_p95": round(pct([r["cold_ms"] for r in results], 0.95), 2),
            "warm_ms_p50": round(pct([r["warm_ms_p50"] for r in results], 0.5), 2),
            "warm_ms_p95": round(pct([r["warm_ms_p95"] for r in results], 0.95), 2),
            "max_result_tokens_est": max(r["result_tokens_est"] for r in results),
            "cpu_ms_cold_p50": round(pct([r["cpu_ms_cold"] for r in results], 0.5), 2),
            "cpu_ms_warm_p50": round(pct([r["cpu_ms_warm_p50"] for r in results], 0.5), 2),
            "peak_heap_kb_cold_max": max(r["peak_heap_kb_cold"] for r in results),
            "process_max_rss_mb": max_rss_mb(),
            "searches_total_cold": sum(r["searches_cold"] for r in results),
            "pages_fetched_total_cold": sum(r["pages_fetched_cold"] for r in results),
            "duplicate_documents_total": sum(r["duplicate_documents"] for r in results),
            "passages_removed_by_dedup": sum(
                r["passages_before_dedup"] - r["passages_after_dedup"] for r in results
            ),
            "conflicts_kept_total": sum(r["conflicts_kept"] for r in results),
            "mean_compression_ratio": round(statistics.mean(ratios), 4) if ratios else None,
            "compressed_cases": len(ratios),
            "mean_evidence_text_reduction": round(statistics.mean(reductions), 4) if reductions else None,
            "token_estimate_over_o200k_mean": round(statistics.mean(calib), 3) if calib else "NOT MEASURED",
        },
        "not_measured": [
            "live web latency",
            "Baseline A (host-controlled agentic loop)",
            "Baseline C (auxiliary models)",
            "host inference rounds/tokens/cost",
            "Claude/Gemini tokenizer counts (no offline tokenizer; OpenAI BPE only)",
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
