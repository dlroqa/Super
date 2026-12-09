"""EXPERIMENTAL BUD-004 prototype: supervised execution of non-parser stages (closure §11-§12).

NOT production code, NOT on the default path, NOT imported by ``src/dre``. It answers one
question with synthetic controlled workloads: can a supervised worker process bound the
*cumulative* CPU of a request's in-process stages (ranking, deduplication, serialization), and
terminate the work reliably on overrun, cancellation and shutdown?

Mechanism (option 4 of ADR-0032, "minimal hybrid"):

- One **request ledger** per request: a finite CPU-time allowance (seconds of CPU, not a CPU
  bandwidth share). Every stage the request runs is charged against it.
- Stages run in a **stage worker** (a separate process in its own process group). The
  supervisor reads the worker's CPU time from ``/proc/<pid>/stat`` every ``POLL_S`` and kills the
  whole process group when the request's CPU would exceed its allowance. ``RLIMIT_CPU`` (whole
  seconds) is a kernel backstop if the supervisor stalls; ``RLIMIT_AS`` bounds the worker's
  virtual address space (not its resident memory).
- A stage that would start with the allowance already spent is refused without running.
- Cancellation and shutdown kill the process group; cleanup is verified by scanning ``/proc``.

What it does NOT show: a kernel guarantee (the bound is measured supervisor latency), Windows or
macOS behaviour (``/proc`` is Linux-only), aggregate service memory (needs a cgroup), or the cost
of moving DRE's real stage state across IPC.

    python benchmarks/proto_bud004/supervised_stage.py --out benchmarks/reports/ci/bud004_proto
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import select
import signal
import statistics
import struct
import subprocess  # nosec B404 - spawns only this module with a fixed argv
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
POLL_S = 0.01
TICK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
MEMORY_LIMIT_MB = 512


# ============================================================================ worker side
def _frame_write(fd: int, obj: dict[str, Any]) -> None:
    data = json.dumps(obj).encode()
    os.write(fd, struct.pack(">I", len(data)) + data)


def _read_exact(fd: int, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = os.read(fd, n - len(buf))
        if not chunk:
            raise EOFError
        buf += chunk
    return buf


def _frame_read(fd: int) -> dict[str, Any]:
    (n,) = struct.unpack(">I", _read_exact(fd, 4))
    return json.loads(_read_exact(fd, n))


def _passages(n: int, seed: int) -> list[str]:
    words = (
        "cache budget evidence ranking source passage query extract parser worker limit token "
        "release version metric coverage citation document section header value"
    ).split()
    out, x = [], seed or 1
    for _ in range(n):
        ws = []
        for _ in range(40):
            x = (x * 1103515245 + 12345) & 0x7FFFFFFF
            ws.append(words[x % len(words)])
        out.append(" ".join(ws))
    return out


def stage(op: str, p: dict[str, Any]) -> dict[str, Any]:
    """Synthetic stand-ins for DRE's in-process stages (and two hostile ones)."""
    if op == "noop":
        return {"ok": True}
    if op == "echo":  # IPC payload round trip
        return {"len": len(p["blob"])}
    if op == "rank":  # BM25 over synthetic passages, as RANK_CANDIDATES / passage ranking do
        sys.path.insert(0, str(REPO / "src"))
        from dre.ranking.bm25 import BM25

        docs = [d.split() for d in _passages(p["n"], 7)]
        bm = BM25(docs)
        scores = [bm.score(["cache", "budget", "evidence"], i) for i in range(len(docs))]
        return {"top": max(scores)}
    if op == "dedup":  # pairwise Jaccard, as near-duplicate passage removal does (quadratic)
        sets = [set(t.split()) for t in _passages(p["n"], 11)]
        dup = 0
        for i in range(len(sets)):
            for j in range(i):
                if len(sets[i] & sets[j]) / len(sets[i] | sets[j]) > 0.9:
                    dup += 1
        return {"dup": dup}
    if op == "serialize":
        return {"bytes": len(json.dumps({"evidence": _passages(p["n"], 3)}))}
    if op == "burn":  # hostile: unbounded CPU
        x = 0
        while True:
            x += 1
    if op == "alloc":  # hostile: memory growth
        blocks = [bytearray(1024 * 1024) for _ in range(p["mb"])]
        return {"mb": len(blocks)}
    if op == "sleep":
        time.sleep(p["s"])
        return {"ok": True}
    return {"error": f"unknown op {op}"}


def worker_main() -> int:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_MB * 1024 * 1024,) * 2)
    _frame_write(1, {"ready": True})
    while True:
        try:
            job = _frame_read(0)
        except EOFError:
            return 0
        used = time.process_time()
        soft = int(used + job.get("cpu_backstop_s", 60)) + 1
        resource.setrlimit(resource.RLIMIT_CPU, (soft, soft + 1))  # kernel backstop (whole seconds)
        try:
            res = stage(job["op"], job.get("p", {}))
        except MemoryError:
            res = {"error": "memory_limit"}
        _frame_write(1, {"result": res})


# ============================================================================ supervisor side
def proc_cpu_s(pid: int) -> float | None:
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            fields = f.read().rsplit(b")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / TICK
    except (OSError, IndexError, ValueError):
        return None


def proc_rss_mb(pid: int) -> float:
    try:
        with open(f"/proc/{pid}/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    except (OSError, IndexError, ValueError):
        return 0.0


def group_pids(pgid: int) -> list[int]:
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat", "rb") as f:
                    if int(f.read().rsplit(b")", 1)[1].split()[2]) == pgid:
                        out.append(int(d))
            except (OSError, IndexError, ValueError):
                continue
    return out


class StageWorker:
    def __init__(self) -> None:
        t0 = time.perf_counter()
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"}
        self.p = subprocess.Popen(  # nosec B603 - fixed argv, no shell
            [sys.executable, "-I", __file__, "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            start_new_session=True,
            env=env,
        )
        assert self.p.stdin and self.p.stdout
        self.wfd, self.rfd = self.p.stdin.fileno(), self.p.stdout.fileno()
        _frame_read(self.rfd)
        self.startup_s = time.perf_counter() - t0
        self.alive = True
        self.total_cpu_s = 0.0

    def kill(self) -> float:
        """SIGKILL the whole process group and reap it; returns seconds until reaped.

        ``self.total_cpu_s`` is then the kernel's exact lifetime CPU of the worker (rusage)."""
        t0 = time.perf_counter()
        if self.alive:
            with __import__("contextlib").suppress(ProcessLookupError):
                os.killpg(self.p.pid, signal.SIGKILL)
            _pid, status, ru = os.wait4(self.p.pid, 0)
            self.p.returncode = os.waitstatus_to_exitcode(status)
            self.total_cpu_s = ru.ru_utime + ru.ru_stime
            self.alive = False
        return time.perf_counter() - t0

    def close(self) -> None:
        if self.alive:
            assert self.p.stdin
            self.p.stdin.close()
            try:
                self.p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.kill()
            self.alive = False


class Request:
    """One request's finite CPU-time ledger, charged by every stage it runs."""

    def __init__(self, allowance_s: float) -> None:
        self.allowance_s = allowance_s
        self.used_s = 0.0
        self.cancel = threading.Event()
        self.log: list[dict[str, Any]] = []

    def run(self, w: StageWorker, op: str, p: dict[str, Any] | None = None) -> dict[str, Any]:
        left = self.allowance_s - self.used_s
        if left <= 0:
            rec = {"op": op, "outcome": "refused_budget_spent", "cpu_s": 0.0}
            self.log.append(rec)
            return rec
        base = proc_cpu_s(w.p.pid) or 0.0
        t0 = time.perf_counter()
        _frame_write(w.wfd, {"op": op, "p": p or {}, "cpu_backstop_s": left + 1})
        peak_rss, outcome, result, kill_s = 0.0, "", None, 0.0
        while True:
            r, _, _ = select.select([w.rfd], [], [], POLL_S)
            cpu = (proc_cpu_s(w.p.pid) or base) - base
            peak_rss = max(peak_rss, proc_rss_mb(w.p.pid))
            if r:
                try:
                    result = _frame_read(w.rfd)["result"]
                    outcome = "memory_limit" if result.get("error") == "memory_limit" else "done"
                except EOFError:
                    outcome = "worker_died"
                break
            if self.used_s + cpu >= self.allowance_s:
                outcome = "killed_cpu_allowance"
                break
            if self.cancel.is_set():
                outcome = "cancelled"
                break
        if outcome in ("killed_cpu_allowance", "cancelled", "worker_died"):
            kill_s = w.kill()
            # the reaped child's exact lifetime CPU (rusage) minus its CPU before this stage
            cpu = w.total_cpu_s - base
        else:
            cpu = (proc_cpu_s(w.p.pid) or base) - base
        self.used_s += cpu
        rec = {
            "op": op,
            "outcome": outcome,
            "cpu_s": round(cpu, 4),
            "wall_s": round(time.perf_counter() - t0, 4),
            "kill_s": round(kill_s, 4),
            "peak_rss_mb": round(peak_rss, 1),
            "result": result,
        }
        self.log.append(rec)
        return rec


# ============================================================================ experiments
def exp_startup(n: int) -> dict[str, Any]:
    starts, warm, echo_1mb, inproc = [], [], [], []
    for _ in range(n):
        w = StageWorker()
        starts.append(w.startup_s)
        req = Request(5.0)
        for _ in range(20):
            t = time.perf_counter()
            req.run(w, "noop")
            warm.append(time.perf_counter() - t)
        blob = "x" * 1_000_000
        t = time.perf_counter()
        req.run(w, "echo", {"blob": blob})
        echo_1mb.append(time.perf_counter() - t)
        t = time.perf_counter()
        stage("noop", {})
        inproc.append(time.perf_counter() - t)
        w.close()
    ms = lambda v: round(statistics.median(v) * 1000, 3)  # noqa: E731
    return {
        "cold_start_ms_p50": ms(starts),
        "cold_start_ms_max": round(max(starts) * 1000, 1),
        "warm_noop_roundtrip_ms_p50": ms(warm),
        "inprocess_noop_ms_p50": ms(inproc),
        "ipc_1mb_roundtrip_ms_p50": ms(echo_1mb),
        "samples": n,
    }


def exp_enforcement(allowances: list[float]) -> list[dict[str, Any]]:
    out = []
    for a in allowances:
        w = StageWorker()
        req = Request(a)
        rec = req.run(w, "burn")
        out.append(
            {
                "allowance_s": a,
                "outcome": rec["outcome"],
                "cpu_charged_s": rec["cpu_s"],
                "overshoot_s": round(rec["cpu_s"] - a, 4),
                "wall_to_termination_s": rec["wall_s"],
                "kill_to_reaped_s": rec["kill_s"],
                "group_left": len(group_pids(w.p.pid)),
            }
        )
    return out


def exp_cumulative() -> dict[str, Any]:
    """A request whose realistic stages together need more CPU than its allowance."""
    probe = Request(60.0)
    w = StageWorker()
    for op, p in (("rank", {"n": 4000}), ("dedup", {"n": 900}), ("serialize", {"n": 20000})):
        probe.run(w, op, p)
    w.close()
    need = probe.used_s
    allowance = round(need * 0.6, 3)
    w = StageWorker()
    req = Request(allowance)
    plan = [("rank", {"n": 4000}), ("dedup", {"n": 900}), ("serialize", {"n": 20000}), ("rank", {"n": 4000})]
    for op, p in plan:
        if not w.alive:
            w = StageWorker()  # a killed worker is replaced; the ledger carries over
        req.run(w, op, p)
    w.close()
    return {
        "stages_cpu_needed_s": round(need, 3),
        "allowance_s": allowance,
        "cpu_charged_s": round(req.used_s, 4),
        "overshoot_s": round(req.used_s - allowance, 4),
        "stages": [{k: r[k] for k in ("op", "outcome", "cpu_s")} for r in req.log],
    }


def exp_memory() -> dict[str, Any]:
    w = StageWorker()
    rec = Request(10.0).run(w, "alloc", {"mb": MEMORY_LIMIT_MB * 2})
    alive_after = w.alive and w.p.poll() is None
    w.close()
    return {
        "rlimit_as_mb": MEMORY_LIMIT_MB,
        "requested_mb": MEMORY_LIMIT_MB * 2,
        "outcome": rec["outcome"],
        "peak_rss_sampled_mb": rec["peak_rss_mb"],
        "worker_survived": alive_after,
        "note": "RLIMIT_AS limits per-process virtual address space; resident memory sampled, not limited",
    }


def exp_cancel(delays: list[float]) -> list[dict[str, Any]]:
    out = []
    for d in delays:
        w = StageWorker()
        req = Request(30.0)
        threading.Timer(d, req.cancel.set).start()
        t0 = time.perf_counter()
        rec = req.run(w, "burn")
        out.append(
            {
                "cancel_after_s": d,
                "outcome": rec["outcome"],
                "cancel_to_reaped_s": round(time.perf_counter() - t0 - d, 4),
                "group_left": len(group_pids(w.p.pid)),
            }
        )
    return out


def exp_concurrency(k: int, allowance: float) -> dict[str, Any]:
    recs: list[dict[str, Any]] = []
    workers: list[StageWorker] = []
    lock = threading.Lock()

    def one() -> None:
        w = StageWorker()
        with lock:
            workers.append(w)
        r = Request(allowance).run(w, "burn")
        with lock:
            recs.append(r)

    t0 = time.perf_counter()
    ts = [threading.Thread(target=one) for _ in range(k)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    over = [r["cpu_s"] - allowance for r in recs]
    return {
        "concurrent_requests": k,
        "cpus": os.cpu_count(),
        "allowance_s": allowance,
        "all_killed": all(r["outcome"] == "killed_cpu_allowance" for r in recs),
        "overshoot_s_max": round(max(over), 4),
        "overshoot_s_p50": round(statistics.median(over), 4),
        "wall_max_s": round(max(r["wall_s"] for r in recs), 3),
        "wall_total_s": round(time.perf_counter() - t0, 3),
        "processes_left": sum(len(group_pids(w.p.pid)) for w in workers),
    }


def cgroup_probe() -> dict[str, Any]:
    """Whether a cgroup v2 subtree is writable here (option 3); nothing is created."""
    try:
        rel = Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1]
        base = Path("/sys/fs/cgroup") / rel.lstrip("/")
        ctrl = (Path("/sys/fs/cgroup") / "cgroup.controllers").read_text().split()
        return {
            "cgroup_v2": True,
            "self": rel,
            "controllers": ctrl,
            "self_writable": os.access(base, os.W_OK),
            "note": "creating request cgroups needs a writable delegated subtree (root or systemd Delegate=)",
        }
    except (OSError, IndexError):
        return {"cgroup_v2": False}


def main() -> int:
    if "--worker" in sys.argv:
        return worker_main()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--reps", type=int, default=10)
    a = ap.parse_args()
    if not sys.platform.startswith("linux"):
        print("prototype measures Linux only (/proc); not run on", sys.platform)
        return 0
    rep = {
        "prototype": "EXPERIMENTAL BUD-004 supervised stage worker (ADR-0032 option 4); not production",
        "platform": f"{platform.system()} {platform.release()} {platform.machine()} "
        f"py{platform.python_version()}",
        "poll_s": POLL_S,
        "startup_and_ipc": exp_startup(a.reps),
        "enforcement": exp_enforcement([0.1, 0.25, 0.5, 1.0, 2.0]),
        "cumulative_request": exp_cumulative(),
        "memory": exp_memory(),
        "cancellation": exp_cancel([0.05, 0.2, 0.5]),
        "concurrency": [exp_concurrency(k, 0.5) for k in (2, 4, 8)],
        "cgroup": cgroup_probe(),
    }
    checks = {
        "every_burn_killed": all(e["outcome"] == "killed_cpu_allowance" for e in rep["enforcement"]),
        "max_overshoot_s": max(e["overshoot_s"] for e in rep["enforcement"]),
        "cumulative_within_allowance_plus_overshoot": rep["cumulative_request"]["overshoot_s"] <= 0.1,
        "later_stage_refused_or_killed": any(
            s["outcome"] != "done" for s in rep["cumulative_request"]["stages"]
        ),
        "memory_contained": rep["memory"]["outcome"] in ("memory_limit", "worker_died"),
        "cancel_max_s": max(c["cancel_to_reaped_s"] for c in rep["cancellation"]),
        "no_processes_left": all(e["group_left"] == 0 for e in rep["enforcement"] + rep["cancellation"])
        and all(c["processes_left"] == 0 for c in rep["concurrency"]),
        "concurrency_max_overshoot_s": max(c["overshoot_s_max"] for c in rep["concurrency"]),
    }
    rep["checks"] = checks
    text = json.dumps(rep, indent=1)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "report.json").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
