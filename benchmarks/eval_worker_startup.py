"""Worker start-up decomposition within one job (V05-RC §16).

Earlier cold-start figures (424, 495, 664, 736 ms) came from different CI runs and cannot be
compared as a controlled experiment. This script measures every phase repeatedly in one process,
interleaved so that runner drift affects all phases alike:

- ``interpreter``: ``python -I -B -c pass`` (process creation and interpreter start);
- ``import_trafilatura``, ``import_pypdf``, ``import_dre_extraction``: the same plus one import;
- ``worker_process`` / ``worker_strict``: a full ``WorkerPool`` start to the ready handshake
  (sandbox set-up and warm-up included), ``process`` and ``strict`` profiles;
- ``warm_roundtrip``: one small extraction on an already started worker (IPC plus parse).

The first iteration is reported separately (``first``): it includes a cold file cache when the
job starts fresh, which later iterations do not.

    python benchmarks/eval_worker_startup.py --reps 10 --out benchmarks/reports/ci/worker_startup
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.isolation.pool import IsolationUnavailable, WorkerPool  # noqa: E402

PY = [sys.executable, "-I", "-B", "-c"]
SNIPPETS = {
    "interpreter": "pass",
    "import_trafilatura": "import trafilatura",
    "import_pypdf": "import pypdf",
    "import_dre_extraction": "from dre.evidence import documents, extraction, office",
}
HTML = (
    "<html><body><article><h1>T</h1><p>"
    + "Quillon 4.2 was released on 3 June 2025. " * 20
    + "</p></article></body></html>"
)


def _proc_ms(code: str) -> float:
    t0 = time.perf_counter()
    subprocess.run([*PY, code], check=True, capture_output=True, cwd="/")
    return (time.perf_counter() - t0) * 1000


async def _worker_ms(strict: bool) -> tuple[float, float] | None:
    pool = WorkerPool(size=1, strict=strict)
    try:
        t0 = time.perf_counter()
        await pool.start(1)
        start = (time.perf_counter() - t0) * 1000
        t1 = time.perf_counter()
        await pool.run(
            "html",
            {"html": HTML, "url": "https://x.example/", "max_tree_size": 50_000},
            cpu_s=2.0,
            wall_s=10.0,
            queue_s=10.0,
        )
        return start, (time.perf_counter() - t1) * 1000
    except IsolationUnavailable:
        return None
    finally:
        await pool.aclose()


def _stats(xs: list[float]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    rest = xs[1:] or xs
    return {
        "n": len(xs),
        "first": round(xs[0], 1),
        "min": round(min(rest), 1),
        "median": round(statistics.median(rest), 1),
        "max": round(max(rest), 1),
        "stdev": round(statistics.pstdev(rest), 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    samples: dict[str, list[float]] = {
        k: []
        for k in [
            *SNIPPETS,
            "worker_process",
            "worker_strict",
            "warm_roundtrip_process",
            "warm_roundtrip_strict",
        ]
    }
    for _ in range(args.reps):
        for name, code in SNIPPETS.items():
            samples[name].append(_proc_ms(code))
        for strict in (False, True):
            r = anyio.run(_worker_ms, strict)
            if r is not None:
                key = "strict" if strict else "process"
                samples[f"worker_{key}"].append(r[0])
                samples[f"warm_roundtrip_{key}"].append(r[1])
    stats = {k: _stats(v) for k, v in samples.items()}
    med = {k: v.get("median", 0.0) for k, v in stats.items()}
    derived = {
        "trafilatura_import_ms": round(med["import_trafilatura"] - med["interpreter"], 1),
        "pypdf_import_ms": round(med["import_pypdf"] - med["interpreter"], 1),
        "dre_extraction_import_ms": round(med["import_dre_extraction"] - med["interpreter"], 1),
        "worker_beyond_imports_ms": round(med["worker_process"] - med["import_dre_extraction"], 1),
        "strict_overhead_ms": round(med["worker_strict"] - med["worker_process"], 1)
        if stats["worker_strict"]["n"]
        else None,
    }
    report = {
        "benchmark": "worker_startup",
        "platform": f"{platform.system()} {platform.machine()} py{platform.python_version()}",
        "reps": args.reps,
        "stats_ms": stats,
        "derived_median_ms": derived,
    }
    lines = [
        "### Worker start-up decomposition (V05-RC §16; one job, interleaved)",
        "",
        f"Platform: {report['platform']}; {args.reps} repetitions.",
        "",
        "| Phase | first | min | median | max | stdev |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, s in stats.items():
        if s["n"]:
            lines.append(f"| {k} | {s['first']} | {s['min']} | {s['median']} | {s['max']} | {s['stdev']} |")
    lines += ["", "Derived (medians, ms): " + ", ".join(f"{k} {v}" for k, v in derived.items())]
    md = "\n".join(lines) + "\n"
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        (args.out / "report.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
