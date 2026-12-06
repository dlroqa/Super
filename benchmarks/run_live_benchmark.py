"""Live backend benchmark (Baseline B, deterministic DRE, live SearXNG + live web).

Bounded workload: a fixed list of objectives, ``standard`` profile, one cold run (empty
cache) and ``--warm`` warm runs each. Measures backend latency (cold/warm), CPU time,
process max RSS, searches and page fetches, serialized result size, estimated tokens and
(when ``tiktoken`` is installed) actual BPE token counts, duplicate elimination,
compression, and recall of a small set of well-known expected facts.

Live web results are not reproducible: numbers describe this run only. No primary LLM
is involved, so host inference rounds/tokens/cost and "inference savings" are NOT
MEASURED. Requires ``DRE_SEARXNG_URL``.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import git_commit, max_rss_mb, pct, tokenizer_counts  # noqa: E402

from dre import __version__  # noqa: E402
from dre.cache.store import Cache  # noqa: E402
from dre.compression.extractive import estimate_tokens  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.retrieval.hints import SourceHints  # noqa: E402

# (objective, expected substrings - any one counts, case-insensitive)
WORKLOAD: list[tuple[str, list[str]]] = [
    ("What does HTTP status code 429 mean?", ["too many requests"]),
    ("Who created the Model Context Protocol?", ["anthropic"]),
    ("What is the boiling point of water at sea level in Celsius?", ["100"]),
    ("What port does HTTPS use by default?", ["443"]),
    ("What is the chemical symbol for gold?", ["au"]),
    ("In what year was the Python programming language first released?", ["1991"]),
    ("What does the acronym SSRF stand for in web security?", ["server-side request forgery"]),
    ("What is the speed of light in vacuum in metres per second?", ["299,792,458", "299792458"]),
]


# Evaluation labels only (never read by the engine): domains a careful reader would treat as a
# primary source for the question, for the "primary source in packet" metric. None = no label.
PRIMARY_LABELS: dict[str, list[str] | None] = {
    "What does HTTP status code 429 mean?": [
        "developer.mozilla.org",
        "rfc-editor.org",
        "datatracker.ietf.org",
        "ietf.org",
        "httpwg.org",
    ],
    "Who created the Model Context Protocol?": ["anthropic.com", "modelcontextprotocol.io"],
    "What is the boiling point of water at sea level in Celsius?": None,
    "What port does HTTPS use by default?": [
        "rfc-editor.org",
        "datatracker.ietf.org",
        "ietf.org",
        "iana.org",
    ],
    "What is the chemical symbol for gold?": None,
    "In what year was the Python programming language first released?": ["python.org"],
    "What does the acronym SSRF stand for in web security?": ["owasp.org", "cwe.mitre.org"],
    "What is the speed of light in vacuum in metres per second?": ["bipm.org", "nist.gov"],
}


# ADR-0020 live conditions. HOST-KNOWLEDGE hints: what a capable host model plausibly knows
# before searching (written by the benchmark author, not derived from search results). They
# OVERLAP the evaluation labels above, so S1/S2 results measure "the host knew the right source",
# not discovery. They are never read by the engine except through `experimental_hints`.
HOST_HINTS: dict[str, dict[str, list[str]]] = {
    "What does HTTP status code 429 mean?": {
        "domains": ["rfc-editor.org"],
        "urls": ["https://www.rfc-editor.org/rfc/rfc6585"],
    },
    "Who created the Model Context Protocol?": {
        "domains": ["anthropic.com"],
        "urls": ["https://www.anthropic.com/news/model-context-protocol"],
    },
    "What port does HTTPS use by default?": {
        "domains": ["rfc-editor.org"],
        "urls": ["https://www.rfc-editor.org/rfc/rfc2818"],
    },
    "In what year was the Python programming language first released?": {
        "domains": ["python.org"],
        "urls": ["https://docs.python.org/3/license.html"],
    },
    "What does the acronym SSRF stand for in web security?": {
        "domains": ["owasp.org"],
        "urls": ["https://owasp.org/www-community/attacks/Server_Side_Request_Forgery"],
    },
    "What is the speed of light in vacuum in metres per second?": {
        "domains": ["nist.gov"],
        "urls": ["https://physics.nist.gov/cgi-bin/cuu/Value?c"],
    },
}
CONDITIONS = {
    "S0": (None, False),
    "S1": ("domains", False),
    "S2": ("urls", False),
    "S3": (None, True),
    "S1+S3": ("domains", True),
}


def _on(host: str, domains: list[str]) -> bool:
    host = host.casefold()
    return any(host == d or host.endswith("." + d) for d in domains)


WARM_DIAG = ("negative_cache_hits", "fetch_failed_", "fetches_cut_by_deadline")


async def run(
    warm_reps: int,
    mode: str,
    replay: bool = True,
    sizing: bool = True,
    primary: bool = True,
    condition: str = "S0",
) -> dict[str, Any]:
    # replay=False reproduces the pre-ADR-0009 warm behaviour for an A/B comparison in one job;
    # sizing=False the pre-ADR-0012 packing (fill the allowance)
    sizing_cfg = load_settings(REPO / "config").defaults.adaptive_sizing.model_dump()
    settings = load_settings(
        REPO / "config",
        cache__enabled=True,
        cache__replay_cached_attempt_cost=replay,
        defaults__adaptive_sizing={**sizing_cfg, "enabled": sizing},
        ranking__primary_source_signal=primary,
        ranking__authoritative_discovery=CONDITIONS[condition][1],
    )
    hint_kind = CONDITIONS[condition][0]
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        cache = Cache(sqlite_path=Path(tmp) / "live.sqlite3")
        engine = create_engine(settings, backend="searxng", cache=cache)
        for objective, expected in WORKLOAD:
            req = {"objective": objective, "mode": mode}
            diag: dict[str, int] = {}
            hint_vals = (HOST_HINTS.get(objective) or {}).get(hint_kind or "", [])
            hints = SourceHints(**{hint_kind: tuple(hint_vals)}) if hint_kind and hint_vals else None
            cands: list[str] = []
            c0, t0 = time.process_time(), time.perf_counter()
            cold = await engine.research(
                req, diagnostics=diag, experimental_hints=hints, candidates_out=cands
            )
            cold_ms, cold_cpu = (time.perf_counter() - t0) * 1000, (time.process_time() - c0) * 1000
            warm_ms: list[float] = []
            warm_hits: list[int] = []
            warm_fetched: list[int] = []
            warm_diag: list[dict[str, int]] = []
            for _ in range(warm_reps):
                wd: dict[str, int] = {}
                t1 = time.perf_counter()
                w = await engine.research(req, diagnostics=wd, experimental_hints=hints)
                warm_ms.append((time.perf_counter() - t1) * 1000)
                warm_hits.append(w.metrics.cache_hits)
                warm_fetched.append(w.metrics.pages_fetched)
                warm_diag.append({k: v for k, v in wd.items() if k.startswith(WARM_DIAG)})
            text = cold.to_compact_json()
            passages = " ".join(e.passage for e in cold.evidence).casefold()
            cb, ca = diag.get("compressed_chars_before", 0), diag.get("compressed_chars_after", 0)
            rows.append(
                {
                    "objective": objective,
                    "status": cold.status.value,
                    "cold_ms": round(cold_ms, 1),
                    "cpu_ms_cold": round(cold_cpu, 1),
                    "warm_ms": [round(x, 1) for x in warm_ms],
                    "warm_cache_hits": warm_hits,
                    "warm_pages_fetched": warm_fetched,
                    "warm_diagnostics": warm_diag,
                    "cold_fetch_outcomes": {k: v for k, v in diag.items() if k.startswith(WARM_DIAG)},
                    "searches": diag.get("search_attempts", 0),
                    "search_failures": diag.get("search_failures", 0),
                    "search_results": diag.get("search_results", 0),
                    "pages_fetched": cold.metrics.pages_fetched,
                    "documents": diag.get("documents", 0),
                    "duplicate_documents": diag.get("duplicate_documents", 0),
                    "passages_before_dedup": diag.get("passages_before_dedup", 0),
                    "passages_after_dedup": diag.get("passages_after_dedup", 0),
                    "conflicts_kept": diag.get("conflicts_kept", 0),
                    "integrity_failures": diag.get("integrity_failures", 0),
                    "evidence_items": len(cold.evidence),
                    "fetched_items": sum(not e.snippet_only for e in cold.evidence),
                    "serialized_bytes": len(text.encode("utf-8")),
                    "evidence_tokens_est": estimate_tokens(text),
                    "evidence_tokens_tiktoken": tokenizer_counts(text),
                    "compression_ratio": round(ca / cb, 4) if cb else None,
                    "evidence_text_reduction": (
                        round(1 - diag["evidence_chars"] / diag["document_chars"], 4)
                        if diag.get("document_chars")
                        else None
                    ),
                    "expected_fact_found": any(x in passages for x in expected),
                    "source_domains": [urlsplit(s.url).hostname or "" for s in cold.sources],
                    "evidence_scores": [e.relevance_score for e in cold.evidence],
                    # where the answer sits: relevance of passages containing an expected string
                    "answer_scores": [
                        e.relevance_score
                        for e in cold.evidence
                        if any(x in e.passage.casefold() for x in expected)
                    ],
                    "selection_diagnostics": {
                        k: v
                        for k, v in diag.items()
                        if k.startswith(("sizing_kept_", "omitted_", "primary_"))
                    },
                    "hints_provided": len(hint_vals) if hints else 0,
                    "hint_limitations": [x for x in cold.limitations if "hint" in x],
                    "primary_in_candidates": (
                        None
                        if not PRIMARY_LABELS.get(objective)
                        else any(
                            _on(urlsplit(u).hostname or "", PRIMARY_LABELS[objective] or []) for u in cands
                        )
                    ),
                    "cited_candidates_added": diag.get("cited_candidates_added", 0),
                    "primary_source_in_packet": (
                        None
                        if not PRIMARY_LABELS.get(objective)
                        else any(
                            _on(urlsplit(s.url).hostname or "", PRIMARY_LABELS[objective] or [])
                            for s in cold.sources
                        )
                    ),
                }
            )
        await engine.aclose()
        cache.close()
    cold_all = [r["cold_ms"] for r in rows]
    warm_all = [x for r in rows for x in r["warm_ms"]]
    calib = [
        r["evidence_tokens_est"] / r["evidence_tokens_tiktoken"]["o200k_base"]
        for r in rows
        if r["evidence_tokens_tiktoken"] and r["evidence_tokens_tiktoken"]["o200k_base"]
    ]
    reductions = [r["evidence_text_reduction"] for r in rows if r["evidence_text_reduction"] is not None]
    labelled = [r for r in rows if r["primary_source_in_packet"] is not None]
    return {
        "benchmark": "live_v1",
        "baseline": "B (deterministic DRE, live SearXNG + live web)",
        "date": datetime.now(UTC).isoformat(),
        "commit": git_commit(),
        "dre_version": __version__,
        "config_fingerprint": settings.fingerprint(),
        "discovery_condition": condition,
        "hint_class": "host-knowledge (author-written; overlaps evaluation labels)" if hint_kind else None,
        "mode": mode,
        "replay_cached_attempt_cost": replay,
        "adaptive_sizing": sizing,
        "primary_source_signal": primary,
        "runner": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "cpus": os.cpu_count(),
        },
        "summary": {
            "objectives": len(rows),
            "statuses": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})},
            "cold_ms_p50": round(pct(cold_all, 0.5), 1),
            "cold_ms_p95": round(pct(cold_all, 0.95), 1),
            "warm_ms_p50": round(pct(warm_all, 0.5), 1),
            "warm_ms_p95": round(pct(warm_all, 0.95), 1),
            "warm_pages_fetched_total": sum(sum(r["warm_pages_fetched"]) for r in rows),
            "warm_runs_without_network_fetch": sum(x == 0 for r in rows for x in r["warm_pages_fetched"]),
            "cpu_ms_cold_p50": round(pct([r["cpu_ms_cold"] for r in rows], 0.5), 1),
            "process_max_rss_mb": max_rss_mb(),
            "searches_total": sum(r["searches"] for r in rows),
            "search_failures_total": sum(r["search_failures"] for r in rows),
            "search_results_total": sum(r["search_results"] for r in rows),
            "pages_fetched_total": sum(r["pages_fetched"] for r in rows),
            "duplicate_documents_total": sum(r["duplicate_documents"] for r in rows),
            "passages_removed_by_dedup": sum(
                r["passages_before_dedup"] - r["passages_after_dedup"] for r in rows
            ),
            "conflicts_kept_total": sum(r["conflicts_kept"] for r in rows),
            "integrity_failures_total": sum(r["integrity_failures"] for r in rows),
            "evidence_tokens_est_p50": pct([float(r["evidence_tokens_est"]) for r in rows], 0.5),
            "evidence_tokens_est_max": max(r["evidence_tokens_est"] for r in rows),
            "token_estimate_over_o200k_mean": round(statistics.mean(calib), 3) if calib else "NOT MEASURED",
            "mean_evidence_text_reduction": round(statistics.mean(reductions), 4) if reductions else None,
            "expected_fact_recall": round(sum(r["expected_fact_found"] for r in rows) / len(rows), 3),
            "primary_source_in_packet": (
                f"{sum(bool(r['primary_source_in_packet']) for r in labelled)}/{len(labelled)}"
            ),
            "primary_in_candidates": (
                f"{sum(bool(r['primary_in_candidates']) for r in labelled)}/{len(labelled)}"
            ),
        },
        "not_measured": [
            "Baseline A (host-controlled agentic loop) and host inference rounds/tokens/cost",
            "Baseline C (auxiliary models)",
            "verified inference savings",
            "citation correctness against ground truth (live pages change; integrity is checked in-pipeline)",
            "Claude/Gemini tokenizer counts",
        ],
        "cases": rows,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# Live benchmark {rep['benchmark']}",
        "",
        f"- Date: {rep['date']}  ",
        f"- Commit: `{rep['commit']}`  ",
        f"- Config fingerprint: `{rep['config_fingerprint']}`; mode `{rep['mode']}`; "
        f"replay_cached_attempt_cost `{rep['replay_cached_attempt_cost']}`; "
        f"adaptive_sizing `{rep.get('adaptive_sizing', True)}`; "
        f"primary_source_signal `{rep.get('primary_source_signal', True)}`  ",
        f"- Discovery condition (ADR-0020): `{rep.get('discovery_condition', 'S0')}`"
        f"{'; hints: ' + rep['hint_class'] if rep.get('hint_class') else ''}  ",
        f"- Runner: {rep['runner']['platform']}, Python {rep['runner']['python']}, "
        f"{rep['runner']['cpus']} CPUs  ",
        f"- Baseline: {rep['baseline']}. Live web: not reproducible; describes this run only.",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in s.items()]
    lines += ["", "Not measured: " + "; ".join(rep["not_measured"]) + "."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--warm", type=int, default=2)
    ap.add_argument("--mode", default="standard", choices=["quick", "standard", "deep"])
    ap.add_argument("--out", default="benchmarks/reports/live")
    ap.add_argument("--no-replay", action="store_true", help="disable cached-attempt replay (ADR-0009)")
    ap.add_argument("--no-adaptive-sizing", action="store_true", help="fill the allowance (pre-ADR-0012)")
    ap.add_argument(
        "--no-primary-signal", action="store_true", help="search-rank authority only (pre-ADR-0013)"
    )
    ap.add_argument(
        "--condition", default="S0", choices=sorted(CONDITIONS), help="ADR-0020 discovery condition"
    )
    args = ap.parse_args()
    if not os.environ.get("DRE_SEARXNG_URL"):
        raise SystemExit("DRE_SEARXNG_URL is required")
    rep = anyio.run(
        run,
        args.warm,
        args.mode,
        not args.no_replay,
        not args.no_adaptive_sizing,
        not args.no_primary_signal,
        args.condition,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
