"""Process-isolated vs in-process HTML extraction (ADR-0021; V04 §21 and §27).

Uses every HTML document of the fixture corpora (`tests/fixtures/corpus*`,
`benchmarks/datasets/discovery_v1/corpus`) and measures, on one runner:

- parity: extracted text, title, date and canonical identical to the thread path (hash per doc);
- cold worker start-up (spawn to ready, includes the parser import);
- warm per-document latency, thread path vs isolated path (p50/p95), and the difference (queue
  plus IPC plus framing overhead);
- CPU per document (worker-reported, clamped to wall time);
- worker peak RSS (Linux: /proc VmHWM) and parent RSS;
- cancellation latency (cancel a running CPU burn until the worker is gone) and replacement
  latency (first successful extraction after a kill);
- concurrent throughput with `workers` processes.

Usage: python benchmarks/eval_isolation.py [--reps N] [--workers N] [--out DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import git_commit, max_rss_mb, pct  # noqa: E402

from dre import __version__  # noqa: E402
from dre.evidence.extraction import _extract_sync_meta  # noqa: E402
from dre.isolation.limits import capabilities  # noqa: E402
from dre.isolation.pool import IsolationError, WorkerPool  # noqa: E402

CORPORA = [
    REPO / "tests/fixtures/corpus",
    REPO / "tests/fixtures/corpus_primary",
    REPO / "tests/fixtures/corpus_reg015",
    REPO / "benchmarks/datasets/discovery_v1/corpus",
]


def documents() -> list[tuple[str, str]]:
    out = []
    for root in CORPORA:
        idx = json.loads((root / "index.json").read_text(encoding="utf-8"))
        for d in idx["documents"]:
            if d.get("content_type", "text/html") == "text/html":
                out.append((d["url"], (root / d["file"]).read_text(encoding="utf-8")))
    return out


def _h(t: tuple[Any, ...]) -> str:
    return hashlib.sha256(json.dumps(t, ensure_ascii=False).encode()).hexdigest()


def _vmhwm_kb(pid: int) -> int | None:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except OSError:
        return None
    return None


async def run(reps: int, workers: int) -> dict[str, Any]:
    docs = documents()
    cases: list[dict[str, Any]] = []
    # thread path (in-process, as v0.3 runs it on a worker thread)
    thread_ms: list[float] = []
    ref: dict[int, str] = {}  # by document index: the same URL occurs in several corpora
    for _ in range(reps):
        for i, (url, html) in enumerate(docs):
            t0 = time.perf_counter()
            out = await anyio.to_thread.run_sync(_extract_sync_meta, html, url, 50_000)
            thread_ms.append((time.perf_counter() - t0) * 1000)
            ref[i] = _h(out)
    pool = WorkerPool(size=workers, test_hooks=True, max_docs_per_worker=10_000)
    t0 = time.perf_counter()
    await pool.start(1)
    cold_ms = (time.perf_counter() - t0) * 1000
    await pool.start(workers)
    iso_ms: list[float] = []
    cpu_ms: list[float] = []
    mismatches: set[int] = set()
    for _ in range(reps):
        for i, (url, html) in enumerate(docs):
            t1 = time.perf_counter()
            res, c = await pool.run("html", {"html": html, "url": url}, cpu_s=5, wall_s=30, queue_s=30)
            iso_ms.append((time.perf_counter() - t1) * 1000)
            cpu_ms.append(c)
            if _h((res["text"], res["title"], res["date"], res["canonical"])) != ref[i]:
                mismatches.add(i)
    for i, (url, _) in enumerate(docs):
        cases.append({"objective": f"{i}:{url}", "status": "OK" if i not in mismatches else "FAILED"})
    worker_hwm = [k for k in (_vmhwm_kb(p) for p in pool.live_pids) if k]
    # concurrent throughput
    n_conc = len(docs) * reps

    async def one(i: int) -> None:
        url, html = docs[i % len(docs)]
        await pool.run("html", {"html": html, "url": url}, cpu_s=5, wall_s=30, queue_s=60)

    t2 = time.perf_counter()
    async with anyio.create_task_group() as tg:
        for i in range(n_conc):
            tg.start_soon(one, i)
    throughput = n_conc / (time.perf_counter() - t2)
    # cancellation and replacement
    cancel_ms: list[float] = []
    replace_ms: list[float] = []
    for _ in range(3):
        pids_before = set(pool.live_pids)
        t3 = time.perf_counter()
        with anyio.move_on_after(0.3):  # cancellation requested at t3 + 300 ms
            await pool.run("_burn", {"seconds": 60}, cpu_s=30, wall_s=60, queue_s=5)
        gone = pids_before - set(pool.live_pids)
        # time from the cancel request until run() returned with the worker killed and reaped
        cancel_ms.append((time.perf_counter() - t3) * 1000 - 300 if gone else float("nan"))
        url, html = docs[0]
        t4 = time.perf_counter()
        await pool.run("html", {"html": html, "url": url}, cpu_s=5, wall_s=30, queue_s=30)
        replace_ms.append((time.perf_counter() - t4) * 1000)
    # hard CPU kill latency
    t5 = time.perf_counter()
    try:
        await pool.run("_burn", {"seconds": 60}, cpu_s=1, wall_s=30, queue_s=5)
        cpu_kill = "not killed"
    except IsolationError as exc:
        cpu_kill = exc.kind
    cpu_kill_ms = (time.perf_counter() - t5) * 1000
    stats = dict(pool.stats)
    await pool.aclose()
    p50t, p50i = pct(thread_ms, 0.5), pct(iso_ms, 0.5)
    caps = capabilities().to_dict()
    return {
        "benchmark": "isolation_v1",
        "commit": git_commit(),
        "dre_version": __version__,
        "runner": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpus": __import__("os").cpu_count(),
        },
        "capabilities": caps,
        "documents": len(docs),
        "reps": reps,
        "workers": workers,
        "summary": {
            "parity_mismatches": len(mismatches),
            "cold_start_ms": round(cold_ms, 1),
            "thread_ms_p50": round(p50t, 3),
            "thread_ms_p95": round(pct(thread_ms, 0.95), 3),
            "isolated_ms_p50": round(p50i, 3),
            "isolated_ms_p95": round(pct(iso_ms, 0.95), 3),
            "overhead_ms_p50": round(p50i - p50t, 3),
            "worker_cpu_ms_p50": round(pct(cpu_ms, 0.5), 3),
            "worker_peak_rss_mb_max": round(max(worker_hwm) / 1024, 1) if worker_hwm else "NOT MEASURED",
            "parent_peak_rss_mb": max_rss_mb(),
            "concurrent_docs_per_s": round(throughput, 1),
            "cancel_to_worker_gone_ms_max": round(max(cancel_ms), 1),
            "replacement_first_doc_ms_p50": round(statistics.median(replace_ms), 1),
            "hard_cpu_kill": cpu_kill,
            "hard_cpu_kill_ok": int(cpu_kill == "cpu_limit") if capabilities().hard_cpu else "NOT CLAIMED",
            "hard_cpu_kill_ms": round(cpu_kill_ms, 1),
        },
        "pool_stats": stats,
        "cases": cases,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    lines = [
        "# Isolated extraction benchmark (ADR-0021)",
        "",
        f"commit `{rep['commit']}`; {rep['runner']['platform']}, Python {rep['runner']['python']}, "
        f"{rep['runner']['cpus']} CPUs; {rep['documents']} HTML documents x {rep['reps']} reps; "
        f"{rep['workers']} workers.",
        f"Capabilities: `{json.dumps(rep['capabilities'])}`",
        "",
        "| Metric | Value |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in rep["summary"].items()],
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=REPO / "benchmarks/reports/local/isolation")
    a = ap.parse_args()
    rep = anyio.run(run, a.reps, a.workers)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    (a.out / "report.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
