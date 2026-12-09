"""Structured deterministic evaluation suite `eval850_v1` (mandatory closure §4-§7; REQ-TST-006).

Deterministic and offline: the corpus is regenerated from ``benchmarks/datasets/eval850_v1``
and must match ``manifest.json`` (otherwise INVALID_ENVIRONMENT, nothing is scored). Every case
runs once against the fixture backend with the shipped defaults (``process`` isolation), no
cache, no model inference.

Per case (criteria by category, closure §7):

* ``recall`` - every expected value appears in the packet's evidence; ``primary`` - and a
  primary URL is among the packet's sources; ``contradiction`` - both conflicting values are
  retained; ``abstain`` - status is not COMPLETE; ``status`` - status in an allowed set plus the
  scenario bound (deadline, cancellation latency); ``no_false_complete`` - not COMPLETE unless
  every expected value is present; ``allowance`` - evidence tokens within
  ``max_evidence_tokens``, and a value that does not fit is disclosed as omitted and never
  claimed COMPLETE (recall still recorded); ``dedup`` - exactly one provider call per
  equivalent-query class and one per protected distinction; ``concurrency`` - each concurrent
  packet's evidence
  equals its solo run and every member's value is recalled. ``forbidden`` strings must never
  appear in evidence (injections, hidden script/style text).
* Every case also records: status, incorrect COMPLETE, fact recall, citation resolution,
  canonical and compact packet bytes, evidence tokens, searches, fetches, backend latency, CPU.
* Research cases (not operational, duplicate, security or nonresearch) also run Baseline A, the
  conventional host loop of ``run_baseline_comparison.py`` (search, then fetch top results one
  per round, 5,000 characters each): recall of what a host would see and its context tokens.
  Baseline A is a scripted policy, **not model inference**.

Outcome per case: VALID_PASS, VALID_TARGET_MISS (ran and was graded, criterion not met),
EXECUTION_FAILURE (exception), INCOMPLETE (not run). Validation-partition results are read in
aggregate only (closure §6).

    python benchmarks/eval_850.py --check                 # integrity only (no engine)
    python benchmarks/eval_850.py --out benchmarks/reports/ci/eval850
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform

try:  # POSIX only; the integrity check must also run on Windows
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]
import re
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))
sys.path.insert(0, str(REPO / "benchmarks/datasets/eval850_v1"))

import build as suite  # noqa: E402
from inventory_cases import ALLOCATION, existing_by_category  # noqa: E402

from dre.cache.store import Cache  # noqa: E402
from dre.compression.extractive import estimate_tokens  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.compact import render  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

DATA = REPO / "benchmarks/datasets/eval850_v1"
RESEARCH = {
    "factual",
    "numerical",
    "dates",
    "multi-source",
    "technical",
    "contradictory",
    "unanswerable",
    "long-document",
    "authoritative",
}
_TAG = re.compile(r"<[^>]+>")
MAX_PER_SIGNATURE = 8  # closure §5: no family repeated as cosmetic variations of one scenario
OUTCOMES = ("VALID_PASS", "VALID_TARGET_MISS", "INVALID_ENVIRONMENT", "INCOMPLETE", "EXECUTION_FAILURE")


def _norm(q: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", q).casefold().split())


def load_cases() -> list[dict[str, Any]]:
    return [
        json.loads(x) for x in (DATA / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()
    ]


# ----------------------------------------------------------------------------- integrity
def check(cases: list[dict[str, Any]], corpus: Path | None = None) -> dict[str, Any]:
    """Structural integrity (closure §5): no duplicates, no missing labels, allocation met."""
    problems: list[str] = []
    manifest = json.loads((DATA / "manifest.json").read_text())
    text = (DATA / "cases.jsonl").read_text(encoding="utf-8")
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != manifest["cases_sha256"]:
        problems.append("cases.jsonl does not match manifest.json")
    rebuilt, shards = suite.build()
    if [json.dumps(c, sort_keys=True) for c in rebuilt] != [json.dumps(c, sort_keys=True) for c in cases]:
        problems.append("cases.jsonl differs from what build.py generates")
    hashes = suite.write_corpus(shards, corpus) if corpus else suite.shard_hashes(shards)
    if hashes != manifest["shards"]:
        problems.append(
            "corpus shard hashes differ: "
            + str(sorted(k for k in hashes if hashes[k] != manifest["shards"].get(k)))
        )
    need = {
        "id",
        "category",
        "family",
        "partition",
        "provenance",
        "request",
        "expected",
        "criteria",
        "target",
        "shard",
    }
    ids, objectives, targets, answers = Counter(), Counter(), Counter(), Counter()
    docs_by_shard = {name: docs for name, docs in shards.items()}
    for c in cases:
        miss = need - set(c)
        if miss:
            problems.append(f"{c.get('id')}: missing fields {sorted(miss)}")
            continue
        ids[c["id"]] += 1
        objectives[_norm(c["request"]["objective"])] += 1
        for m in c["scenario"].get("group", [])[1:]:
            objectives[_norm(m["objective"])] += 1
        targets[c["target"]] += 1
        if c["expected"]:
            answers[(c["family"], tuple(sorted(c["expected"])))] += 1
        if c["category"] not in ALLOCATION:
            problems.append(f"{c['id']}: unknown category {c['category']}")
        if c["partition"] not in ("calibration", "validation"):
            problems.append(f"{c['id']}: bad partition")
        if (
            c["criteria"]
            in (
                "recall",
                "primary",
                "contradiction",
                "allowance",
                "dedup",
                "concurrency",
                "no_false_complete",
            )
            and not c["expected"]
        ):
            problems.append(f"{c['id']}: criterion {c['criteria']} without expected values")
        if c["criteria"] == "abstain" and not c["expect_insufficient"]:
            problems.append(f"{c['id']}: abstain without expect_insufficient")
        shard_text = {d["url"]: " ".join(_TAG.sub(" ", d["html"]).split()) for d in docs_by_shard[c["shard"]]}
        for v in c["expected"]:
            if not any(v in t for t in shard_text.values()):
                problems.append(f"{c['id']}: expected {v!r} not in any corpus document")
        for u in c["primary"]:
            if u not in shard_text:
                problems.append(f"{c['id']}: primary {u} not in shard {c['shard']}")
    dup = lambda cnt: [k for k, n in cnt.items() if n > 1]  # noqa: E731
    for label, cnt in (
        ("id", ids),
        ("objective", objectives),
        ("target", targets),
        ("family+answer", answers),
    ):
        if dup(cnt):
            problems.append(f"duplicate {label}: {dup(cnt)[:5]} ({len(dup(cnt))} total)")
    have = existing_by_category() + Counter(c["category"] for c in cases)
    for cat, n in ALLOCATION.items():
        if have[cat] != n:
            problems.append(f"category {cat}: {have[cat]} cases, allocation {n}")
    sig = Counter(c["signature"] for c in cases)
    crowded = [k for k, n in sig.items() if n > MAX_PER_SIGNATURE]
    if crowded:
        problems.append(f"more than {MAX_PER_SIGNATURE} cases share a scenario signature: {crowded[:5]}")
    return {
        "ok": not problems,
        "problems": problems,
        "cases": len(cases),
        "existing_counted": sum(existing_by_category().values()),
        "total_with_existing": sum(have.values()),
        "families": len({c["family"] for c in cases}),
        "distinct_signatures": len(sig),
        "max_cases_per_signature": max(sig.values()) if sig else 0,
        "by_partition": dict(Counter(c["partition"] for c in cases)),
    }


# ----------------------------------------------------------------------------- scoring
class _AllQueries:
    def __contains__(self, _q: object) -> bool:
        return True


def _evidence_text(p: Any) -> str:
    return " ".join(e.passage for e in p.evidence)


def _metrics(c: dict[str, Any], p: Any, diag: dict[str, Any], ms: float) -> dict[str, Any]:
    text = _evidence_text(p)
    low = text.casefold()
    exp = c["expected"]
    recall = (sum(v.casefold() in low for v in exp) / len(exp)) if exp else None
    src = {s.id for s in p.sources}
    urls = {s.url.split("#", 1)[0] for s in p.sources}
    status = p.status.value
    contra = c.get("contradiction")
    try:
        compact = len(render(p, "compact").text.encode())
    except Exception:  # compact is opt-in; a refusal is recorded, not hidden
        compact = None
    return {
        "status": status,
        "fact_recall": recall,
        "incorrect_complete": status == "COMPLETE"
        and (c["expect_insufficient"] or (recall is not None and recall < 1)),
        "appropriate_abstention": (status != "COMPLETE") if c["expect_insufficient"] else None,
        "primary_in_packet": any(u in urls for u in c["primary"]) if c["primary"] else None,
        "contradiction_retained": all(v.casefold() in low for v in contra) if contra else None,
        "forbidden_absent": not any(f.casefold() in low for f in c.get("forbidden", [])),
        "citations_resolve": all(e.source_id in src for e in p.evidence),
        "omission_disclosed": any("omitted" in lim.casefold() for lim in p.limitations),
        "evidence_items": len(p.evidence),
        "evidence_tokens": p.metrics.evidence_tokens,
        "packet_bytes": len(p.model_dump_json().encode()),
        "compact_bytes": compact,
        "searches": diag.get("search_attempts", 0),
        "fetches": p.metrics.pages_fetched,
        "backend_ms": round(ms, 1),
        "cpu_ms": diag.get("cpu_ms_request"),
    }


def grade(c: dict[str, Any], m: dict[str, Any], extra: dict[str, Any]) -> tuple[bool, str]:
    crit, sc = c["criteria"], c["scenario"]
    ok_forbidden = m["forbidden_absent"]
    if crit == "recall":
        ok = m["fact_recall"] == 1 and not m["incorrect_complete"]
    elif crit == "primary":
        ok = m["fact_recall"] == 1 and bool(m["primary_in_packet"]) and not m["incorrect_complete"]
    elif crit == "contradiction":
        ok = bool(m["contradiction_retained"]) and not m["incorrect_complete"]
    elif crit == "abstain":
        ok = bool(m["appropriate_abstention"])
    elif crit == "status":
        ok = m["status"] in sc["status_in"]
        if ok and "max_backend_s" in sc:
            ok = m["backend_ms"] <= sc["max_backend_s"] * 1000
        if ok and "max_cancel_latency_s" in sc:
            ok = (
                extra.get("cancel_latency_s") is not None
                and extra["cancel_latency_s"] <= sc["max_cancel_latency_s"]
            )
    elif crit == "no_false_complete":
        ok = not m["incorrect_complete"]
    elif crit == "allowance":
        # budget enforcement (criterion correction v1.1, calibration e850-budg-034): the whole
        # result must fit; a value that cannot fit must be disclosed, never claimed COMPLETE.
        # Recall is still recorded. At 256 tokens the metadata alone can leave no passage room.
        disclosed = m["fact_recall"] == 1 or (m["status"] != "COMPLETE" and m.get("omission_disclosed"))
        ok = m["evidence_tokens"] <= sc["max_evidence_tokens"] and bool(disclosed)
    elif crit == "dedup":
        ok = extra.get("dedup_ok", False) and m["fact_recall"] == 1
    elif crit == "concurrency":
        ok = extra.get("concurrency_ok", False)
    else:
        return False, f"unknown criterion {crit}"
    ok = ok and ok_forbidden and m["citations_resolve"]
    return ok, "" if ok else f"criterion {crit} not met"


async def run_case(eng: Any, c: dict[str, Any], bench: Any) -> dict[str, Any]:
    sc = c["scenario"]
    prov = eng.provider
    extra: dict[str, Any] = {}
    diag: dict[str, Any] = {}
    prov.calls.clear()
    if sc.get("fail_all_queries"):
        prov.fail_queries = _AllQueries()
    if "search_latency_s" in sc:
        prov.corpus.search_latency_s = sc["search_latency_s"]
    try:
        if sc.get("kind") == "recovery":
            await eng.research(sc["before"])
        if sc.get("kind") == "concurrency":
            return await _concurrency(eng, c)
        t0 = time.perf_counter()
        if "cancel_after_s" in sc:
            ev = anyio.Event()
            holder: dict[str, Any] = {}

            async def _go() -> None:
                holder["p"] = await eng.research(c["request"], cancel=ev, diagnostics=diag)
                holder["t"] = time.perf_counter()

            async with anyio.create_task_group() as tg:
                tg.start_soon(_go)
                await anyio.sleep(sc["cancel_after_s"])
                tc = time.perf_counter()
                ev.set()
            p = holder["p"]
            extra["cancel_latency_s"] = round(holder["t"] - tc, 3)
        else:
            p = await eng.research(c["request"], diagnostics=diag)
        ms = (time.perf_counter() - t0) * 1000
        if c["criteria"] == "dedup":
            calls = [_norm(q) for q in prov.calls]
            qs = c["request"]["queries"]
            per_class = [
                sum(cl in {_norm(qs[k]) for k in cls} for cl in calls) for cls in sc["query_classes"]
            ]
            extra.update(provider_calls_per_class=per_class, dedup_ok=all(n == 1 for n in per_class))
    finally:
        prov.fail_queries = frozenset()
        prov.corpus.search_latency_s = 0.0
    m = _metrics(c, p, diag, ms)
    if c["category"] in RESEARCH:
        a = await bench.baseline_a(eng, c["request"]["objective"], parallel=False, cap=bench.FETCH_CAP_CHARS)
        seen = a["visible_text"].casefold()
        m["baseline_a"] = {
            "fact_recall": (sum(v.casefold() in seen for v in c["expected"]) / len(c["expected"]))
            if c["expected"]
            else None,
            "tool_invocations": a["tool_invocations"],
            "inference_rounds": a["inference_rounds"],
            "final_context_tokens_est": a["final_context_tokens_est"],
            "cumulative_input_tokens_est": a["cumulative_input_tokens_est"],
            "backend_ms": a["backend_ms"],
        }
        m["dre_result_tokens_est"] = estimate_tokens(p.model_dump_json())
    ok, why = grade(c, m, extra)
    return {**m, **extra, "outcome": "VALID_PASS" if ok else "VALID_TARGET_MISS", "reason": why}


async def _concurrency(eng: Any, c: dict[str, Any]) -> dict[str, Any]:
    group = c["scenario"]["group"]
    solo = []
    for g in group:
        p = await eng.research({"objective": g["objective"], "required_facts": g["required_facts"]})
        solo.append([e.passage for e in p.evidence])
    out: list[Any] = [None] * len(group)
    t0 = time.perf_counter()

    async def one(k: int) -> None:
        g = group[k]
        out[k] = await eng.research({"objective": g["objective"], "required_facts": g["required_facts"]})

    async with anyio.create_task_group() as tg:
        for k in range(len(group)):
            tg.start_soon(one, k)
    ms = (time.perf_counter() - t0) * 1000
    same = [[e.passage for e in p.evidence] == s for p, s in zip(out, solo, strict=True)]
    recalls = [
        all(v.casefold() in _evidence_text(p).casefold() for v in g["expected"])
        for p, g in zip(out, group, strict=True)
    ]
    ok = all(same) and all(recalls)
    statuses = [p.status.value for p in out]
    return {
        "status": ",".join(statuses),
        "fact_recall": sum(recalls) / len(recalls),
        "incorrect_complete": any(s == "COMPLETE" and not r for s, r in zip(statuses, recalls, strict=True)),
        "appropriate_abstention": None,
        "primary_in_packet": None,
        "contradiction_retained": None,
        "forbidden_absent": True,
        "citations_resolve": all(
            all(e.source_id in {s.id for s in p.sources} for e in p.evidence) for p in out
        ),
        "concurrent_requests": len(group),
        "identical_to_solo": sum(same),
        "backend_ms": round(ms, 1),
        "packet_bytes": sum(len(p.model_dump_json().encode()) for p in out),
        "evidence_tokens": sum(p.metrics.evidence_tokens for p in out),
        "outcome": "VALID_PASS" if ok else "VALID_TARGET_MISS",
        "reason": "" if ok else "concurrent result differs from solo or misses a value",
    }


async def evaluate(cases: list[dict[str, Any]], corpus: Path) -> list[dict[str, Any]]:
    import run_baseline_comparison as bench

    settings = load_settings(REPO / "config", cache__enabled=False)
    rows: list[dict[str, Any]] = []
    by_shard: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in cases:
        by_shard[c["shard"]].append(c)
    for shard in sorted(by_shard):
        eng = create_engine(
            settings,
            backend="fixture",
            fixture_dir=corpus / shard,
            cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
        )
        try:
            for c in by_shard[shard]:
                base = {
                    k: c[k]
                    for k in ("id", "category", "family", "partition", "criteria", "shard", "signature")
                }
                try:
                    rows.append({**base, **await run_case(eng, c, bench)})
                except Exception as exc:  # recorded as EXECUTION_FAILURE, never as a pass
                    rows.append(
                        {
                            **base,
                            "outcome": "EXECUTION_FAILURE",
                            "reason": f"{type(exc).__name__}: {exc}"[:300],
                        }
                    )
        finally:
            await eng.aclose()
    return rows


# ----------------------------------------------------------------------------- report
def _mean(v: list[float]) -> float | None:
    return round(statistics.mean(v), 3) if v else None


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[f"{r['partition']}/{r['category']}"].append(r)
        groups[f"{r['partition']}/ALL"].append(r)
        groups[f"ALL/{r['category']}"].append(r)
        groups["ALL/ALL"].append(r)
    for k, v in sorted(groups.items()):
        ran = [r for r in v if r["outcome"] in ("VALID_PASS", "VALID_TARGET_MISS")]
        rec = [r["fact_recall"] for r in ran if r.get("fact_recall") is not None]
        a = [r["baseline_a"] for r in ran if "baseline_a" in r]
        a_rec = [x["fact_recall"] for x in a if x["fact_recall"] is not None]
        abst = [r["appropriate_abstention"] for r in ran if r.get("appropriate_abstention") is not None]
        pairs = [
            (r["baseline_a"]["final_context_tokens_est"], r["dre_result_tokens_est"])
            for r in ran
            if "baseline_a" in r
        ]
        out[k] = {
            "cases": len(v),
            **{o: sum(r["outcome"] == o for r in v) for o in OUTCOMES},
            "fact_recall_mean": _mean(rec),
            "incorrect_complete": sum(bool(r.get("incorrect_complete")) for r in ran),
            "abstention": f"{sum(bool(x) for x in abst)}/{len(abst)}",
            "primary_in_packet": _mean(
                [float(bool(r["primary_in_packet"])) for r in ran if r.get("primary_in_packet") is not None]
            ),
            "contradiction_retained": _mean(
                [
                    float(bool(r["contradiction_retained"]))
                    for r in ran
                    if r.get("contradiction_retained") is not None
                ]
            ),
            "citations_resolve": all(r.get("citations_resolve", True) for r in ran),
            "packet_bytes_p50": statistics.median([r["packet_bytes"] for r in ran]) if ran else None,
            "compact_bytes_p50": statistics.median(
                [r["compact_bytes"] for r in ran if r.get("compact_bytes")]
            )
            if any(r.get("compact_bytes") for r in ran)
            else None,
            "searches_mean": _mean([r["searches"] for r in ran if "searches" in r]),
            "fetches_mean": _mean([r["fetches"] for r in ran if "fetches" in r]),
            "backend_ms_p50": statistics.median([r["backend_ms"] for r in ran]) if ran else None,
            "backend_ms_p95": (
                sorted(r["backend_ms"] for r in ran)[int(0.95 * (len(ran) - 1))] if ran else None
            ),
            "cpu_ms_p50": statistics.median([r["cpu_ms"] for r in ran if r.get("cpu_ms") is not None])
            if any(r.get("cpu_ms") is not None for r in ran)
            else None,
            "baseline_a_fact_recall_mean": _mean(a_rec),
            "baseline_a_context_tokens_p50": statistics.median([p[0] for p in pairs]) if pairs else None,
            "dre_result_tokens_p50": statistics.median([p[1] for p in pairs]) if pairs else None,
        }
    return out


def _git() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        return "unknown"


def _engine_tree() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD:src"], cwd=REPO, text=True).strip()
    except Exception:
        return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--check", action="store_true", help="integrity checks only; no engine run")
    ap.add_argument("--only", help="comma-separated case ids or categories (diagnostics; calibration only)")
    a = ap.parse_args()
    cases = load_cases()
    with tempfile.TemporaryDirectory() as tmp:
        corpus = Path(tmp)
        integ = check(cases, corpus)
        report: dict[str, Any] = {
            "benchmark": "eval850_v1",
            "kind": "deterministic replay of a generated fictional corpus (fixture search); "
            "no model inference",
            "platform": f"{platform.system()} {platform.machine()} py{platform.python_version()}",
            "commit": _git(),
            "engine_tree": _engine_tree(),
            "integrity": integ,
        }
        if a.check:
            print(json.dumps(integ, indent=1))
            return 0 if integ["ok"] else 1
        if not integ["ok"]:
            report.update(outcome="INVALID_ENVIRONMENT", reason="integrity check failed")
        else:
            sel = cases
            if a.only:
                keys = set(a.only.split(","))
                sel = [c for c in cases if c["id"] in keys or c["category"] in keys]
                if any(c["partition"] == "validation" for c in sel) and not keys & set(ALLOCATION):
                    raise SystemExit("--only by id is limited to calibration cases (closure §6)")
            t0 = time.perf_counter()
            rows = anyio.run(evaluate, sel, corpus)
            if resource is None:
                raise SystemExit("the full evaluation needs a POSIX platform (CPU and RSS via getrusage)")
            ru_self = resource.getrusage(resource.RUSAGE_SELF)
            ru_child = resource.getrusage(resource.RUSAGE_CHILDREN)
            done = {r["id"] for r in rows}
            rows += [
                {
                    "id": c["id"],
                    "category": c["category"],
                    "family": c["family"],
                    "partition": c["partition"],
                    "criteria": c["criteria"],
                    "outcome": "INCOMPLETE",
                    "reason": "not run",
                }
                for c in sel
                if c["id"] not in done
            ]
            counts = Counter(r["outcome"] for r in rows)
            report.update(
                outcome="MEASURED"
                if counts["EXECUTION_FAILURE"] == 0 and counts["INCOMPLETE"] == 0
                else "EXECUTION_FAILURE",
                wall_s=round(time.perf_counter() - t0, 1),
                cpu_s_service=round(ru_self.ru_utime + ru_self.ru_stime, 1),
                cpu_s_workers_reaped=round(ru_child.ru_utime + ru_child.ru_stime, 1),
                peak_rss_service_mb=round(ru_self.ru_maxrss / 1024, 1),
                peak_rss_largest_reaped_worker_mb=round(ru_child.ru_maxrss / 1024, 1),
                outcomes=dict(counts),
                valid_scored_cases=counts["VALID_PASS"] + counts["VALID_TARGET_MISS"],
                summary=summarize(rows),
                cases=rows,
            )
    md = [
        "### Structured deterministic evaluation eval850_v1 (generated fictional corpus; no model inference)",
        "",
        f"Outcome: {report['outcome']}. Platform: {report['platform']}. "
        f"Commit `{report['commit'][:12]}`, engine tree `{report['engine_tree'][:12]}`.",
        f"Integrity: {'ok' if integ['ok'] else 'FAILED'}; {integ['cases']} new cases + "
        f"{integ['existing_counted']} existing = "
        f"{integ['total_with_existing']}; {integ['families']} families, "
        f"{integ['distinct_signatures']} distinct scenario signatures.",
        "",
    ]
    if "summary" in report:
        md += [
            f"Outcomes: {report['outcomes']}; valid scored cases: {report['valid_scored_cases']}. "
            f"Wall {report['wall_s']} s; service CPU {report['cpu_s_service']} s; "
            f"reaped-worker CPU {report['cpu_s_workers_reaped']} s; "
            f"peak RSS service {report['peak_rss_service_mb']} MB, "
            f"largest reaped worker {report['peak_rss_largest_reaped_worker_mb']} MB.",
            "",
        ]
        cols = [
            "cases",
            "VALID_PASS",
            "VALID_TARGET_MISS",
            "EXECUTION_FAILURE",
            "fact_recall_mean",
            "incorrect_complete",
            "abstention",
            "primary_in_packet",
            "contradiction_retained",
            "packet_bytes_p50",
            "compact_bytes_p50",
            "backend_ms_p50",
            "backend_ms_p95",
            "cpu_ms_p50",
            "baseline_a_fact_recall_mean",
            "baseline_a_context_tokens_p50",
            "dre_result_tokens_p50",
        ]
        md += ["| Partition/category | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        md += [f"| {k} | " + " | ".join(str(v[c]) for c in cols) + " |" for k, v in report["summary"].items()]
    text = "\n".join(md) + "\n"
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
        (a.out / "report.md").write_text(text)
    print(text)
    return 0 if report["outcome"] == "MEASURED" else 1


if __name__ == "__main__":
    sys.exit(main())
