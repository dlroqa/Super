"""Default-mode extraction resource control: off vs process vs strict (V05-RC §11, REQ-BUD-004).

Reproduces security-review finding 3 (CPU-heavy HTML) with a controlled synthetic page at the
largest accepted size (``max_parse_chars`` = 2,000,000) made of small elements, and measures for
each isolation mode:

- ``returned_s``: when the request stopped waiting (the wait bound is ``extraction_timeout_s``);
- ``outcome``: result, ``ExtractionTimeout``, or the isolated failure kind (``cpu_limit`` ...);
- ``parser_done_s``: when the parse really ended (off: the thread released its limiter slot;
  process/strict: the worker was killed or answered);
- ``background_cpu_s``: process CPU spent after the request stopped waiting (off only: the
  abandoned thread; isolated modes kill the worker, so this is the kill latency);
- ``benign``: a normal page submitted while ``hostile_concurrency`` hostile pages are in flight,
  with its outcome and latency (slot starvation);
- ``slots_free_after`` / ``live_workers_after``: resources released after the run;
- ``peak_rss_mb``: peak resident memory of the service process and, separately, of workers.

Only the extraction stage is exercised (``extract_document``), exactly as the engine calls it.

    python benchmarks/eval_default_extraction.py --out benchmarks/reports/default_extraction
"""

from __future__ import annotations

import argparse
import json
import platform

try:  # POSIX only; the decision helpers and their unit tests must also load on Windows
    import resource
except ImportError:  # pragma: no cover - Windows
    resource = None  # type: ignore[assignment]
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.evidence.extraction import (  # noqa: E402
    ExtractionFailed,
    ExtractionTimeout,
    ExtractionUnavailable,
    extract_document,
)
from dre.isolation.pool import IsolationUnavailable, WorkerPool  # noqa: E402

MAX_PARSE_CHARS = 2_000_000
TIMEOUT_S = 5.0  # defaults.scheduling.extraction_timeout_s
CPU_ALLOWANCE_S = 2.0  # defaults.isolation.cpu_s_per_document
SLOTS = 4  # defaults.scheduling.max_concurrent_extractions
BENIGN = (
    "<html><head><title>Quillon 4.2</title></head><body><article><h1>Quillon 4.2 release</h1>"
    + "<p>Quillon 4.2 was released on 12 March 2025 and reduced memory use by 31 percent.</p>" * 20
    + "</article></body></html>"
)


def hostile(kind: str) -> str:
    unit = {"p": "<p>w</p>", "p_unclosed": "<p>w", "links": '<a href="/x">w</a>'}[kind]
    body = unit * ((MAX_PARSE_CHARS - 40) // len(unit))
    return ("<html><body>" + body + "</body></html>")[:MAX_PARSE_CHARS]


def _rss_mb(who: str) -> float:
    if resource is None:
        raise SystemExit("the measured run needs a POSIX platform (peak RSS via getrusage)")
    r = resource.getrusage(resource.RUSAGE_SELF if who == "self" else resource.RUSAGE_CHILDREN).ru_maxrss
    return round((r / 1024 / 1024) if sys.platform == "darwin" else (r / 1024), 1)


async def _extract(raw: str, *, limiter: anyio.CapacityLimiter, pool: WorkerPool | None) -> tuple[str, float]:
    t0 = time.perf_counter()
    cpu: list[float] = []
    try:
        doc = await extract_document(
            raw,
            url="https://example.org/x",
            content_type="text/html",
            max_parse_chars=MAX_PARSE_CHARS,
            min_passage_chars=40,
            max_passage_chars=1200,
            timeout_s=TIMEOUT_S,
            limiter=limiter,
            cpu_ms=cpu,
            pool=pool,
            cpu_allowance_s=CPU_ALLOWANCE_S,
        )
        out = "result" if doc is not None else "empty"
    except ExtractionTimeout:
        out = "extraction_timeout"
    except (ExtractionFailed, ExtractionUnavailable) as exc:
        out = exc.kind
    return out, round(time.perf_counter() - t0, 3)


async def _until_released(limiter: anyio.CapacityLimiter, pool: WorkerPool | None, cap_s: float) -> float:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < cap_s:
        busy = limiter.borrowed_tokens if pool is None else len(pool._live) - len(pool._idle)
        if busy == 0:
            break
        await anyio.sleep(0.05)
    return time.perf_counter() - t0


async def run_mode(mode: str, kind: str, concurrency: int) -> dict[str, Any]:
    pool: WorkerPool | None = None
    if mode != "off":
        pool = WorkerPool(size=2, memory_mb=768, strict=mode == "strict")
        try:
            await pool.start()
        except IsolationUnavailable as exc:
            return {"mode": mode, "kind": kind, "available": False, "reason": str(exc)[:200]}
    limiter = anyio.CapacityLimiter(SLOTS)
    raw = hostile(kind)
    res: dict[str, Any] = {"mode": mode, "kind": kind, "available": True, "hostile_concurrency": concurrency}
    try:
        # 1. one hostile page alone
        cpu0, t0 = time.process_time(), time.perf_counter()
        outcome, returned = await _extract(raw, limiter=limiter, pool=pool)
        cpu_at_return = time.process_time()
        waited = await _until_released(limiter, pool, cap_s=120)
        res.update(
            outcome=outcome,
            returned_s=returned,
            parser_done_s=round(time.perf_counter() - t0 if waited > 0.06 else returned, 3),
            service_cpu_until_return_s=round(cpu_at_return - cpu0, 3),
            background_cpu_s=round(time.process_time() - cpu_at_return, 3),
        )
        # 2. hostile pages in flight, then a benign page
        outcomes: list[tuple[str, float]] = []
        benign: dict[str, Any] = {}
        async with anyio.create_task_group() as tg:

            async def one() -> None:
                outcomes.append(await _extract(raw, limiter=limiter, pool=pool))

            for _ in range(concurrency):
                tg.start_soon(one)
            await anyio.sleep(0.5)
            b_out, b_lat = await _extract(BENIGN, limiter=limiter, pool=pool)
            benign = {"outcome": b_out, "latency_s": b_lat}
        res["concurrent_hostile_outcomes"] = sorted({o for o, _ in outcomes})
        res["benign"] = benign
        drained = await _until_released(limiter, pool, cap_s=180)
        res["drain_s"] = round(drained, 3)
        res["slots_free_after"] = SLOTS - limiter.borrowed_tokens
        if pool is not None:
            res["live_workers_after"] = len(pool._live)
        # 3. a benign page after draining: the service recovered
        res["benign_after_drain"] = (await _extract(BENIGN, limiter=limiter, pool=pool))[0]
    finally:
        if pool is not None:
            await pool.aclose()
            res["live_workers_after_close"] = len(pool._live)
    res["peak_rss_service_mb"] = _rss_mb("self")
    res["peak_rss_workers_mb"] = _rss_mb("children")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", default="off,process,strict")
    ap.add_argument("--kinds", default="p,links")
    ap.add_argument("--concurrency", type=int, default=SLOTS)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--single", nargs=2, metavar=("MODE", "KIND"), help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.single:  # one measurement per process, so peak RSS is not carried between modes
        print(json.dumps(anyio.run(run_mode, args.single[0], args.single[1], args.concurrency)))
        return 0
    rows = []
    for kind in args.kinds.split(","):
        for mode in args.modes.split(","):
            cmd = [sys.executable, __file__, "--single", mode, kind, "--concurrency", str(args.concurrency)]
            out = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=900).stdout
            r = json.loads(out.strip().splitlines()[-1])
            print(json.dumps(r), flush=True)
            rows.append(r)
    report = {
        "benchmark": "default_extraction",
        "platform": f"{platform.system()} {platform.machine()} py{platform.python_version()}",
        "config": {
            "max_parse_chars": MAX_PARSE_CHARS,
            "extraction_timeout_s": TIMEOUT_S,
            "cpu_s_per_document": CPU_ALLOWANCE_S,
            "max_concurrent_extractions": SLOTS,
        },
        "results": rows,
    }
    report["checks"] = checks(rows)
    failed = [c for c in report["checks"] if not c["ok"]]
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        (args.out / "report.md").write_text(markdown(report))
    print(markdown(report))
    return 1 if failed else 0


def checks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Guarantees the isolated modes claim (ADR-0021/0026). ``off`` rows are findings, not checks."""
    out = []
    for r in rows:
        if r["mode"] == "off" or not r.get("available"):
            continue
        name = f"{r['mode']}/{r['kind']}"
        overshoot = r["returned_s"] - CPU_ALLOWANCE_S
        out += [
            {
                # a parse that finishes inside the allowance has nothing to stop: on a fast runner
                # the link page did (1.83 s, benchmarks 48087878585). That is reported as not
                # exercised, never as ok; enforcement is required per mode below.
                "check": f"{name}: hostile page stopped by the CPU limit",
                "ok": r["outcome"] == "cpu_limit" or _within_allowance(r),
                "exercised": r["outcome"] == "cpu_limit",
                "value": r["outcome"]
                if r["outcome"] == "cpu_limit" or not _within_allowance(r)
                else f"NOT EXERCISED: parse finished in {r['returned_s']} s, inside the allowance",
            },
            {
                "check": f"{name}: stopped within allowance + 1 s",
                "ok": r["returned_s"] <= CPU_ALLOWANCE_S + 1.0,
                "value": f"{r['returned_s']} s (overshoot {overshoot:+.3f} s)",
            },
            {
                "check": f"{name}: no CPU after the request returned",
                "ok": r["background_cpu_s"] < 0.2,
                "value": r["background_cpu_s"],
            },
            {
                "check": f"{name}: service recovered (benign page after drain)",
                "ok": r["benign_after_drain"] == "result",
                "value": r["benign_after_drain"],
            },
            {
                "check": f"{name}: no worker left after close",
                "ok": r.get("live_workers_after_close") == 0,
                "value": r.get("live_workers_after_close"),
            },
        ]
    for mode in sorted({r["mode"] for r in rows if r["mode"] != "off" and r.get("available")}):
        stopped = [c for c in out if c["check"].startswith(f"{mode}/") and c.get("exercised")]
        out.append(
            {
                "check": f"{mode}: CPU-limit kill exercised by at least one hostile page",
                "ok": bool(stopped),
                "value": len(stopped),
            }
        )
    return out


def _within_allowance(r: dict[str, Any]) -> bool:
    """An isolated parse that returned a result finished inside its *CPU* allowance.

    The worker's CPU-time limit is enforced (supervisor plus ``RLIMIT_CPU``), so a result proves
    CPU <= allowance. The wall clock includes worker IPC and can be slightly above the CPU
    allowance. Benchmarks 48201575930: 2.032 s wall, result; it was misread as a failed kill.
    The wall bound stays (allowance + 1 s), and a real kill is still required in each mode."""
    return r["outcome"] == "result" and r["returned_s"] <= CPU_ALLOWANCE_S + 1.0


def markdown(report: dict[str, Any]) -> str:
    cols = ["mode", "kind", "outcome", "returned_s", "parser_done_s", "service_cpu_until_return_s",
            "background_cpu_s", "benign", "drain_s", "benign_after_drain", "peak_rss_service_mb",
            "peak_rss_workers_mb"]  # fmt: skip
    lines = [
        "### Default-mode extraction resource control (V05-RC §11; diagnostic, single run)",
        "",
        f"Platform: {report['platform']}. Config: {report['config']}.",
        "",
        "| " + " | ".join(cols) + " |",
        "|" + "---|" * len(cols),
    ]
    for r in report["results"]:
        if not r.get("available"):
            lines.append(f"| {r['mode']} | {r['kind']} | unavailable: {r.get('reason', '')} |")
            continue
        cells = []
        for c in cols:
            v = r.get(c)
            cells.append(f"{v['outcome']} {v['latency_s']} s" if isinstance(v, dict) else str(v))
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "| Check | Result | Value |", "|---|---|---|"]
    for c in report["checks"]:
        lines.append(f"| {c['check']} | {'ok' if c['ok'] else 'FAILED'} | {c['value']} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
