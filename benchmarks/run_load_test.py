"""Bounded load and reliability test of the REST transport (REQ-TST-007, V03 §22).

Starts the real server (``python -m dre serve``) as a subprocess on loopback, with the
**fixture** backend: no public search service or website is contacted. The test is sized for a
GitHub-hosted runner. Phases:

* ``throughput``: concurrent research calls from several authenticated clients (warm + cold).
* ``memory``: rounds of distinct cold objectives; server RSS after each round.
* ``auth``: missing and wrong tokens are refused.
* ``isolation``: a warm result for one client is not replayed for another (search-cache scope).
* ``per_client_concurrency``, ``rate_limit``, ``quota``: per-client limits enforced with 429.
* ``admission``: the global concurrency cap refuses excess calls ("server busy").
* ``disconnect``: an aborted call releases its per-client slot.
* ``shutdown``: SIGTERM with calls in flight; the server drains and exits.

Client tokens are random per run and never written to the report. Throughput figures describe this
workload on this runner only; they are **not** a production capacity estimate.

    python benchmarks/run_load_test.py --out benchmarks/reports/load
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio
import httpx

REPO = Path(__file__).resolve().parents[1]
DATASET = REPO / "benchmarks" / "datasets" / "fixture_v1.jsonl"
CORPUS = REPO / "tests" / "fixtures" / "corpus"
LOAD_VERSION = "1"
# every check the harness runs; benchmarks/validity_spec.json ("load") requires each of them
CHECKS = (
    "auth_refused",
    "isolation_scoped_search_cache",
    "throughput_no_errors",
    "memory_rounds_ok",
    "per_client_concurrency_enforced",
    "disconnect_releases_slot",
    "rate_limit_enforced",
    "quota_enforced",
    "shutdown_graceful",
    "global_cap_enforced",
    "no_server_tracebacks",
)


# --------------------------------------------------------------------------- server process
def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _proc_stats(pid: int) -> dict[str, float | None]:
    """CPU seconds and RSS of the server process (Linux /proc; None elsewhere)."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        tick = os.sysconf("SC_CLK_TCK")
        cpu = (int(stat[11]) + int(stat[12])) / tick
        status = Path(f"/proc/{pid}/status").read_text()
        kb = {
            ln.split(":")[0]: int(ln.split()[1])
            for ln in status.splitlines()
            if ln.startswith(("VmRSS", "VmHWM"))
        }
        return {
            "cpu_s": round(cpu, 3),
            "rss_mb": round(kb["VmRSS"] / 1024, 1),
            "peak_rss_mb": round(kb["VmHWM"] / 1024, 1),
        }
    except (OSError, IndexError, KeyError, ValueError):
        return {"cpu_s": None, "rss_mb": None, "peak_rss_mb": None}


@dataclass
class Server:
    clients: dict[str, dict[str, Any]]  # id -> limits
    max_concurrent_total: int
    tmp: Path
    tokens: dict[str, str] = field(default_factory=dict)
    proc: subprocess.Popen[bytes] | None = None
    port: int = 0
    log: Path = Path(os.devnull)

    def start(self) -> None:
        cfg = self.tmp / f"config-{self.max_concurrent_total}"
        shutil.copytree(REPO / "config", cfg)
        sec = (cfg / "security.yaml").read_text()
        sec = sec.replace("max_concurrent_total: 8", f"max_concurrent_total: {self.max_concurrent_total}", 1)
        (cfg / "security.yaml").write_text(sec)
        entries = []
        for cid, lim in self.clients.items():
            tok = secrets.token_urlsafe(32)
            self.tokens[cid] = tok
            entries.append({"id": cid, "token_sha256": hashlib.sha256(tok.encode()).hexdigest(), **lim})
        clients_file = cfg / "clients.json"
        clients_file.write_text(json.dumps({"clients": entries}))
        clients_file.chmod(0o600)
        self.port = _free_port()
        env = {
            **os.environ,
            "DRE_CONFIG_DIR": str(cfg),
            "DRE_CLIENTS_FILE": str(clients_file),
            "DRE_CACHE_PATH": str(cfg / "cache.sqlite3"),
            "DRE_AUDIT_LOG": str(cfg / "audit.jsonl"),
        }
        env.pop("DRE_AUTH_TOKEN", None)
        cmd = [sys.executable, "-m", "dre", "serve", "--backend", "fixture", "--fixture-dir", str(CORPUS)]
        cmd += ["--host", "127.0.0.1", "--port", str(self.port)]
        # stderr to a file, never an unread pipe: a full pipe buffer blocks the server's event loop
        self.log = cfg / "server.log"
        with self.log.open("wb") as log:
            self.proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=log)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("server exited: " + self.log.read_text(errors="replace")[-2000:])
            try:
                if httpx.get(f"{self.url}/healthz", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        raise RuntimeError("server did not become healthy in 30 s")

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def stats(self) -> dict[str, float | None]:
        assert self.proc is not None
        return _proc_stats(self.proc.pid)

    def headers(self, cid: str | None) -> dict[str, str]:
        return {"authorization": f"Bearer {self.tokens[cid]}"} if cid else {}

    def stop(self) -> int | None:
        if self.proc is None or self.proc.poll() is not None:
            return self.proc.returncode if self.proc else None
        self.proc.send_signal(signal.SIGTERM)
        try:
            return self.proc.wait(15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(5)
            return None


# --------------------------------------------------------------------------- calls
@dataclass
class Result:
    code: int  # HTTP status; 0 = connection error / client timeout
    ms: float
    reason: str = ""
    status: str = ""  # packet status
    queries: int = -1
    cache_hits: int = -1


async def call(
    http: httpx.AsyncClient, srv: Server, cid: str | None, body: dict[str, Any], *, read_timeout_s: float = 30
) -> Result:
    t0 = time.perf_counter()
    try:
        r = await http.post(
            f"{srv.url}/api/v1/research", json=body, headers=srv.headers(cid), timeout=read_timeout_s
        )
    except httpx.HTTPError as exc:
        return Result(0, (time.perf_counter() - t0) * 1000, type(exc).__name__)
    ms = (time.perf_counter() - t0) * 1000
    if r.status_code != 200:
        try:
            reason = str(r.json().get("error", ""))
        except ValueError:
            reason = r.text[:80]
        return Result(r.status_code, ms, reason)
    p = r.json()
    m = p.get("metrics", {})
    return Result(200, ms, "", p.get("status", ""), m.get("queries_executed", -1), m.get("cache_hits", -1))


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, round(q * (len(s) - 1)))], 1)


def latency(results: list[Result]) -> dict[str, Any]:
    ok = [r.ms for r in results if r.code == 200]
    codes: dict[str, int] = {}
    for r in results:
        codes[str(r.code)] = codes.get(str(r.code), 0) + 1
    return {
        "requests": len(results),
        "codes": codes,
        "p50_ms": pct(ok, 0.5),
        "p95_ms": pct(ok, 0.95),
        "p99_ms": pct(ok, 0.99),
        "max_ms": round(max(ok), 1) if ok else None,
        "mean_ms": round(statistics.fmean(ok), 1) if ok else None,
    }


def objectives() -> list[dict[str, Any]]:
    return [json.loads(ln)["request"] for ln in DATASET.read_text().splitlines() if ln.strip()]


async def burst(http: httpx.AsyncClient, srv: Server, cid: str, bodies: list[dict[str, Any]]) -> list[Result]:
    out: list[Result] = []

    async def one(b: dict[str, Any]) -> None:
        out.append(await call(http, srv, cid, b))

    async with anyio.create_task_group() as tg:
        for b in bodies:
            tg.start_soon(one, b)
    return out


def cold(i: int, base: dict[str, Any]) -> dict[str, Any]:
    """A distinct (uncached) variant of a fixture objective."""
    return {**base, "objective": f"{base['objective']} (load variant {i})"}


# --------------------------------------------------------------------------- phases
async def run(args: argparse.Namespace, tmp: Path) -> dict[str, Any]:
    objs = objectives()
    phases: dict[str, Any] = {}
    checks: dict[str, bool] = {}
    generous = {"rate_per_minute": 100000, "burst": 100000, "max_concurrent": 64, "daily_quota": 1000000}
    main = Server(
        {
            "c1": generous,
            "c2": generous,
            "c3": generous,
            "solo": {**generous, "max_concurrent": 1},
            "rl": {**generous, "rate_per_minute": 6, "burst": 3},
            "quota": {**generous, "daily_quota": 4},
        },
        max_concurrent_total=args.concurrency,
        tmp=tmp,
    )
    main.start()
    limits = httpx.Limits(max_connections=64, max_keepalive_connections=32)
    try:
        async with httpx.AsyncClient(limits=limits) as http:
            # ---- auth
            no_tok = await call(http, main, None, objs[0])
            bad = await http.post(
                f"{main.url}/api/v1/research", json=objs[0], headers={"authorization": "Bearer wrong"}
            )
            phases["auth"] = {"missing_token": no_tok.code, "wrong_token": bad.status_code}
            checks["auth_refused"] = no_tok.code == 401 and bad.status_code == 401

            # ---- isolation (search-cache scope per client)
            probe = cold(10_000, objs[1])
            a1 = await call(http, main, "c1", probe)
            a2 = await call(http, main, "c1", probe)
            b1 = await call(http, main, "c2", probe)
            phases["isolation"] = {
                "c1_cold": {"queries": a1.queries, "cache_hits": a1.cache_hits},
                "c1_warm": {"queries": a2.queries, "cache_hits": a2.cache_hits},
                "c2_first": {"queries": b1.queries, "cache_hits": b1.cache_hits},
            }
            # queries_executed counts queries even when served from cache; the search cache is scoped
            # per client, the document cache is shared (public pages). So c1's warm call hits the
            # search entries as well as the documents, and c2's first call hits only the documents.
            checks["isolation_scoped_search_cache"] = (
                a1.code == a2.code == b1.code == 200
                and a1.cache_hits == 0
                and b1.cache_hits < a2.cache_hits
                and a2.cache_hits - b1.cache_hits == a1.queries
            )

            # ---- throughput
            s0, t0 = main.stats(), time.perf_counter()
            work = [
                (f"c{1 + i % 3}", objs[i % len(objs)] if i % 4 else cold(i, objs[i % len(objs)]))
                for i in range(args.requests)
            ]
            results: list[Result] = []
            idx = 0

            async def worker() -> None:
                nonlocal idx
                while idx < len(work):
                    cid, body = work[idx]
                    idx += 1
                    results.append(await call(http, main, cid, body))

            async with anyio.create_task_group() as tg:
                for _ in range(args.concurrency):
                    tg.start_soon(worker)
            wall = time.perf_counter() - t0
            s1 = main.stats()
            phases["throughput"] = {
                "concurrency": args.concurrency,
                "clients": 3,
                "cold_share": 0.25,
                "wall_s": round(wall, 2),
                "throughput_rps": round(len(results) / wall, 1),
                **latency(results),
                "error_rate": round(sum(r.code != 200 for r in results) / len(results), 4),
                "failed_packets": sum(r.status == "FAILED" for r in results),
                "server_cpu_s": round(s1["cpu_s"] - s0["cpu_s"], 2)
                if s1["cpu_s"] is not None and s0["cpu_s"] is not None
                else None,
                "server_rss_mb": s1["rss_mb"],
            }
            checks["throughput_no_errors"] = all(r.code == 200 and r.status != "FAILED" for r in results)

            # ---- memory growth (distinct cold objectives each round)
            rss: list[float | None] = [main.stats()["rss_mb"]]
            n = 0
            for _ in range(args.memory_rounds):
                bodies = []
                for _ in range(args.memory_round_size):
                    bodies.append(cold(20_000 + n, objs[n % len(objs)]))
                    n += 1
                for chunk in range(0, len(bodies), args.concurrency):
                    res = await burst(http, main, "c1", bodies[chunk : chunk + args.concurrency])
                    checks.setdefault("memory_rounds_ok", True)
                    checks["memory_rounds_ok"] &= all(r.code == 200 for r in res)
                rss.append(main.stats()["rss_mb"])
            known = [x for x in rss if x is not None]
            phases["memory"] = {
                "rounds": args.memory_rounds,
                "requests_per_round": args.memory_round_size,
                "rss_mb_after_each_round": rss,
                "growth_mb_first_to_last_round": round(known[-1] - known[1], 1) if len(known) > 2 else None,
                "peak_rss_mb": main.stats()["peak_rss_mb"],
            }

            # ---- per-client concurrency
            res = await burst(http, main, "solo", [cold(30_000 + i, objs[i % len(objs)]) for i in range(6)])
            reasons = [r.reason for r in res if r.code == 429]
            phases["per_client_concurrency"] = {
                "max_concurrent": 1,
                "sent": 6,
                "ok": sum(r.code == 200 for r in res),
                "refused": reasons,
            }
            checks["per_client_concurrency_enforced"] = (
                sum(r.code == 200 for r in res) >= 1
                and "too many concurrent requests" in reasons
                and all(r.code in (200, 429) for r in res)
            )

            # ---- disconnect releases the slot
            aborted = await call(http, main, "solo", cold(40_000, objs[2]), read_timeout_s=0.005)
            after: Result | None = None
            t_after = time.perf_counter()
            while time.perf_counter() - t_after < 10:
                after = await call(http, main, "solo", objs[2])
                if after.code == 200:
                    break
                await anyio.sleep(0.1)
            phases["disconnect"] = {
                "aborted_call": aborted.reason or aborted.code,
                "slot_free_after_ms": round((time.perf_counter() - t_after) * 1000),
                "next_call": after.code if after else None,
            }
            checks["disconnect_releases_slot"] = after is not None and after.code == 200

            # ---- rate limit (burst 3, 6/min)
            rl = [await call(http, main, "rl", objs[i % len(objs)]) for i in range(6)]
            phases["rate_limit"] = {
                "burst": 3,
                "codes": [r.code for r in rl],
                "reasons": sorted({r.reason for r in rl if r.reason}),
            }
            checks["rate_limit_enforced"] = [r.code for r in rl[:3]] == [200] * 3 and all(
                r.code == 429 and r.reason == "rate limit exceeded" for r in rl[3:]
            )

            # ---- daily quota (4)
            qt = [await call(http, main, "quota", objs[i % len(objs)]) for i in range(6)]
            phases["quota"] = {"daily_quota": 4, "codes": [r.code for r in qt]}
            checks["quota_enforced"] = [r.code for r in qt] == [200] * 4 + [429] * 2 and all(
                r.reason == "daily quota exhausted" for r in qt[4:]
            )

            # ---- graceful shutdown with calls in flight
            bodies = [cold(50_000 + i, objs[i % len(objs)]) for i in range(args.concurrency)]
            inflight: list[Result] = []

            async def fire(b: dict[str, Any]) -> None:
                inflight.append(await call(http, main, "c3", b))

            t_sd = time.perf_counter()
            async with anyio.create_task_group() as tg:
                for b in bodies:
                    tg.start_soon(fire, b)
                await anyio.sleep(0.05)
                assert main.proc is not None
                main.proc.send_signal(signal.SIGTERM)
                rc = await anyio.to_thread.run_sync(lambda: main.proc.wait(20) if main.proc else None)
            phases["shutdown"] = {
                "in_flight": len(bodies),
                "completed_200": sum(r.code == 200 for r in inflight),
                "connection_errors": sum(r.code == 0 for r in inflight),
                "other": sum(r.code not in (0, 200) for r in inflight),
                "exit_code": rc,
                "exit_after_ms": round((time.perf_counter() - t_sd) * 1000),
            }
            checks["shutdown_graceful"] = rc == 0 and all(r.code in (0, 200) for r in inflight)
    finally:
        main.stop()
        phases["server_log_tracebacks"] = main.log.read_text(errors="replace").count("Traceback")

    # ---- global admission cap on a second server (max_concurrent_total=2)
    small = Server({"c1": generous}, max_concurrent_total=2, tmp=tmp)
    small.start()
    try:
        async with httpx.AsyncClient(limits=limits) as http:
            res = await burst(http, small, "c1", [cold(60_000 + i, objs[i % len(objs)]) for i in range(12)])
        phases["admission"] = {
            "max_concurrent_total": 2,
            "sent": 12,
            "ok": sum(r.code == 200 for r in res),
            "busy": sum(r.reason == "server busy" for r in res),
            "other": sum(r.code not in (200, 429) for r in res),
        }
        checks["global_cap_enforced"] = (
            phases["admission"]["busy"] >= 1
            and phases["admission"]["ok"] >= 2
            and phases["admission"]["other"] == 0
        )
    finally:
        small.stop()
        phases["server_log_tracebacks"] += small.log.read_text(errors="replace").count("Traceback")

    checks["no_server_tracebacks"] = phases["server_log_tracebacks"] == 0
    return {"phases": phases, "checks": checks}


def commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="benchmarks/reports/load")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--requests", type=int, default=160)
    ap.add_argument("--memory-rounds", type=int, default=4)
    ap.add_argument("--memory-round-size", type=int, default=40)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dre-load-") as tmp:
        res = anyio.run(run, args, Path(tmp))
    t = res["phases"].get("throughput", {})
    report = {
        "benchmark": "load",
        "load_version": LOAD_VERSION,
        "commit": commit(),
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "cpus": os.cpu_count(),
        },
        "backend": "fixture (no network)",
        "summary": {
            "checks_passed": sum(res["checks"].values()),
            "checks_total": len(res["checks"]),
            "throughput_rps": t.get("throughput_rps"),
            "p50_ms": t.get("p50_ms"),
            "p95_ms": t.get("p95_ms"),
            "p99_ms": t.get("p99_ms"),
            "error_rate": t.get("error_rate"),
            "requests": t.get("requests"),
            "memory_growth_mb": res["phases"].get("memory", {}).get("growth_mb_first_to_last_round"),
        },
        "checks": res["checks"],
        # one case per check, so the validity gate (ADR-0014) sees a missing or failed check
        "cases": [{"objective": k, "status": "OK" if v else "FAILED"} for k, v in res["checks"].items()],
        "phases": res["phases"],
        "disclaimer": "Bounded fixture workload on one runner; not a production capacity estimate.",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = [
        "## Load test (fixture backend, REST, loopback)",
        "",
        f"commit `{report['commit']}`; {report['environment']['cpus']} CPUs; "
        f"Python {report['environment']['python']}",
        "",
        "| Check | Result |",
        "|---|---|",
        *[f"| {k} | {'pass' if v else '**FAIL**'} |" for k, v in res["checks"].items()],
        "",
        "| Throughput metric | Value |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in report["summary"].items()],
        "",
        f"_{report['disclaimer']}_",
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if all(res["checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
