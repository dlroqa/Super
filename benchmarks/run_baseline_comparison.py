"""Baseline A (simulated host-controlled research) vs Baseline B (DRE), same objectives.

SIMULATION, NOT MODEL INFERENCE. No language model is called. Baseline A is a scripted,
deterministic host policy that drives two conventional tools - ``web_search`` (title, URL,
snippet) and ``web_fetch`` (page text) - in the way a host-controlled agent loop does: every
tool result is appended to the conversation and the whole conversation is sent as input on
the next inference round. Baseline B is one ``dre_web_research`` call whose packet is appended
once. Both use the same provider, the same SSRF-guarded fetcher, the same extraction and the
same objectives; both share the same system prompt.

What is measured: tool invocations, searches, fetches, backend tool latency, CPU time, peak
heap, and the size of the serialized transcript a host would send (cumulative input tokens
over all rounds, by the conservative bytes/3 estimate and - with ``--group bench`` - tiktoken
``o200k_base``). Recall is whether an expected answer appears in what the host would see.

What is NOT measured: real model behaviour (a real model may search differently, stop
earlier or later, or answer wrongly), output tokens, answer quality, and actual cost. Inference
rounds and input tokens are *computed for the scripted policy*, so they are estimates of host
cost under stated assumptions, never measured inference savings. Baseline C (hybrid with
auxiliary models) is not implemented.

Policy assumptions (fixed, reported in the output):

* A-seq-5k: one tool call per round; search the objective, then fetch the top results in rank
  order, one per round, until ``target_sources`` pages succeeded or ``page_fetches`` attempts
  were made; ``web_fetch`` returns at most 5000 characters per page (the default ``max_length``
  of the MCP reference fetch server), as is common for fetch tools.
* A-par-full: same pages, but all fetches are issued as parallel tool calls in one round and
  ``web_fetch`` returns the whole extracted text.
* B: one ``dre_web_research`` call (``standard`` profile) then the answer round.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import CORPUS, DATASET, git_commit, max_rss_mb, pct  # noqa: E402
from run_live_benchmark import WORKLOAD  # noqa: E402

from dre import __version__  # noqa: E402
from dre.compression.extractive import estimate_tokens  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.compact import render  # noqa: E402
from dre.contracts.models import tool_input_schema  # noqa: E402
from dre.evidence.extraction import extract_document  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.retrieval.http import FetchError  # noqa: E402
from dre.transports.mcp_server import TOOL_DESCRIPTION, TOOL_NAME  # noqa: E402

SYSTEM = (
    "You are a research assistant. Use the available tools to answer the user's question "
    "with citations to the sources you used."
)
SEARCH_TOOL = {
    "name": "web_search",
    "description": "Search the web. Returns a list of results with title, url and snippet.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "count": {"type": "integer", "default": 10}},
        "required": ["query"],
    },
}
FETCH_TOOL = {
    "name": "web_fetch",
    "description": "Fetch a URL and return its main text content.",
    "input_schema": {
        "type": "object",
        "properties": {"url": {"type": "string"}, "max_length": {"type": "integer", "default": 5000}},
        "required": ["url"],
    },
}
FETCH_CAP_CHARS = 5000


def _tiktoken() -> Any:
    try:
        import tiktoken

        return tiktoken.get_encoding("o200k_base")
    except Exception:  # optional dependency; absence is reported, never faked
        return None


ENC = _tiktoken()


def tokens(text: str) -> dict[str, int | None]:
    return {"est": estimate_tokens(text), "o200k": len(ENC.encode(text)) if ENC else None}


class Transcript:
    """Serialized host conversation; each round's input is the whole transcript so far."""

    def __init__(self, tools: list[dict[str, Any]], objective: str) -> None:
        self.parts = [SYSTEM, json.dumps(tools, separators=(",", ":")), objective]
        self.rounds: list[dict[str, int | None]] = []
        self.tool_calls = 0

    def text(self) -> str:
        return "\n".join(self.parts)

    def infer(self) -> None:
        """One inference round: the host sends the whole transcript as input."""
        self.rounds.append(tokens(self.text()))

    def call(self, name: str, args: dict[str, Any], result: str) -> None:
        self.tool_calls += 1
        self.parts.append(json.dumps({"tool_use": name, "input": args}, separators=(",", ":")))
        self.parts.append(result)

    def summary(self) -> dict[str, Any]:
        def total(k: str) -> int | None:
            vals = [r[k] for r in self.rounds]
            return None if any(v is None for v in vals) else sum(v for v in vals if v is not None)

        final = tokens(self.text())
        return {
            "inference_rounds": len(self.rounds),
            "tool_invocations": self.tool_calls,
            "cumulative_input_tokens_est": total("est"),
            "cumulative_input_tokens_o200k": total("o200k"),
            "final_context_tokens_est": final["est"],
            "final_context_tokens_o200k": final["o200k"],
        }


async def baseline_a(engine: Any, objective: str, *, parallel: bool, cap: int | None) -> dict[str, Any]:
    s = engine.settings
    prof = s.budgets.profiles["standard"]
    tr = Transcript([SEARCH_TOOL, FETCH_TOOL], objective)
    backend_ms = 0.0
    tr.infer()  # round 1: the model decides to search
    t0 = time.perf_counter()
    results = await engine.provider.search(
        objective, freshness="any", language=None, region=None, limit=10, timeout_s=8
    )
    backend_ms += (time.perf_counter() - t0) * 1000
    tr.call(
        "web_search",
        {"query": objective},
        json.dumps([{"title": r.title, "url": r.url, "snippet": r.snippet} for r in results]),
    )
    tr.infer()  # round 2: the model reads results and picks pages
    seen: list[str] = [r.snippet for r in results]
    fetched_ok = attempts = 0
    pending: list[tuple[str, str]] = []
    for r in results:
        if fetched_ok >= prof.target_sources_max or attempts >= prof.page_fetches:
            break
        attempts += 1
        t1 = time.perf_counter()
        try:
            res = await engine.fetcher.fetch(r.url, timeout_s=s.defaults.scheduling.static_fetch_timeout_s)
            doc = await extract_document(
                res.text,
                url=res.final_url,
                content_type=res.content_type,
                max_parse_chars=s.security.max_parse_chars,
                min_passage_chars=s.defaults.min_passage_chars,
                max_passage_chars=s.defaults.max_passage_chars,
            )
            body = doc.text if doc else "Error: no extractable text"
            fetched_ok += doc is not None
        except (FetchError, TimeoutError) as exc:
            body = f"Error: {exc}"
        backend_ms += (time.perf_counter() - t1) * 1000
        if cap is not None and len(body) > cap:
            body = body[:cap] + f"\n<content truncated; {len(body) - cap} more characters>"
        seen.append(body)
        args = {"url": r.url} if cap is None else {"url": r.url, "max_length": cap}
        if parallel:
            pending.append((json.dumps(args), body))
        else:
            tr.call("web_fetch", args, body)
            tr.infer()  # the model reads each page and decides the next step
    if parallel:
        for args_json, body in pending:
            tr.call("web_fetch", json.loads(args_json), body)
        tr.infer()  # one round after all parallel fetches
    # the final inference round (answer) is the last infer() above in both policies
    return {
        **tr.summary(),
        "searches": 1,
        "search_results": len(results),
        "fetch_attempts": attempts,
        "pages_with_text": fetched_ok,
        "backend_ms": round(backend_ms, 1),
        "visible_text": "\n".join(seen),
    }


async def baseline_b(engine: Any, objective: str, representation: str = "full") -> dict[str, Any]:
    tool = {"name": TOOL_NAME, "description": TOOL_DESCRIPTION, "input_schema": tool_input_schema()}
    tr = Transcript([tool], objective)
    tr.infer()  # round 1: the model calls the research tool
    diag: dict[str, int] = {}
    t0 = time.perf_counter()
    packet = await engine.research({"objective": objective, "mode": "standard"}, diagnostics=diag)
    backend_ms = (time.perf_counter() - t0) * 1000
    raw = render(packet, representation).text  # the one form the host would see (ADR-0015)
    tr.call(TOOL_NAME, {"objective": objective, "mode": "standard"}, raw)
    tr.infer()  # round 2: the answer
    return {
        **tr.summary(),
        "searches": diag.get("search_attempts", 0),
        "search_failures": diag.get("search_failures", 0),
        "search_results": diag.get("search_results", 0),
        "fetch_attempts": None,
        "pages_with_text": diag.get("documents", 0),
        "pages_fetched": packet.metrics.pages_fetched,
        "backend_ms": round(backend_ms, 1),
        "evidence_tokens_reported": packet.metrics.evidence_tokens,
        "visible_text": " ".join(e.passage for e in packet.evidence),
    }


def workload(backend: str) -> list[tuple[str, list[str]]]:
    if backend == "searxng":
        return WORKLOAD
    rows = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    return [(r["request"]["objective"], r["expected"]) for r in rows if r["expected"]]


async def run(backend: str, sizing: bool = True) -> dict[str, Any]:
    # no cache: every baseline starts cold, so each sees the same live conditions
    sizing_cfg = load_settings(REPO / "config").defaults.adaptive_sizing.model_dump()
    settings = load_settings(
        REPO / "config", cache__enabled=False, defaults__adaptive_sizing={**sizing_cfg, "enabled": sizing}
    )
    variants = {
        "A-seq-5k": lambda e, o: baseline_a(e, o, parallel=False, cap=FETCH_CAP_CHARS),
        "A-par-full": lambda e, o: baseline_a(e, o, parallel=True, cap=None),
        "B-dre": baseline_b,
        "B-dre-compact": lambda e, o: baseline_b(e, o, representation="compact"),
    }
    rows: list[dict[str, Any]] = []
    kw: dict[str, Any] = {"fixture_dir": CORPUS} if backend == "fixture" else {}
    for objective, expected in workload(backend):
        for name, fn in variants.items():
            async with create_engine(settings, backend=backend, **kw) as engine:
                tracemalloc.start()
                c0 = time.process_time()
                t0 = time.perf_counter()
                r = await fn(engine, objective)
                wall = (time.perf_counter() - t0) * 1000
                cpu = (time.process_time() - c0) * 1000
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
            seen = r.pop("visible_text").casefold()
            rows.append(
                {
                    "objective": objective,
                    "variant": name,
                    **r,
                    "end_to_end_ms": round(wall, 1),
                    "cpu_ms": round(cpu, 1),
                    "peak_heap_mb": round(peak / 1e6, 2),
                    "answer_visible": any(x.casefold() in seen for x in expected),
                }
            )
    summary: dict[str, Any] = {}
    for name in variants:
        rs = [r for r in rows if r["variant"] == name]

        def med(k: str, rs: list[dict[str, Any]] = rs) -> float | None:
            vals = [r[k] for r in rs if r.get(k) is not None]
            return round(pct(vals, 0.5), 1) if vals else None

        summary[name] = {
            "cases": len(rs),
            "answer_visible": f"{sum(r['answer_visible'] for r in rs)}/{len(rs)}",
            "inference_rounds_p50": med("inference_rounds"),
            "tool_invocations_p50": med("tool_invocations"),
            "cumulative_input_tokens_est_p50": med("cumulative_input_tokens_est"),
            "cumulative_input_tokens_o200k_p50": med("cumulative_input_tokens_o200k"),
            "cumulative_input_tokens_est_total": sum(r["cumulative_input_tokens_est"] for r in rs),
            "final_context_tokens_est_p50": med("final_context_tokens_est"),
            "backend_ms_p50": med("backend_ms"),
            "end_to_end_ms_p50": med("end_to_end_ms"),
            "cpu_ms_p50": med("cpu_ms"),
            "peak_heap_mb_p50": med("peak_heap_mb"),
        }
    b_total = summary["B-dre"]["cumulative_input_tokens_est_total"]
    for name in ("A-seq-5k", "A-par-full", "B-dre-compact"):
        a_total = summary[name]["cumulative_input_tokens_est_total"]
        summary[name]["computed_input_token_ratio_vs_B"] = round(a_total / b_total, 2) if b_total else None
    return {
        "benchmark": f"baseline_comparison_{backend}",
        "kind": "SIMULATION: scripted host policy; no model inference; token figures are computed "
        "over serialized transcripts, not measured from a model",
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        "adaptive_sizing": sizing,
        "dre_version": __version__,
        "backend": backend,
        "tokenizer": "bytes/3 estimate" + (" + tiktoken o200k_base" if ENC else " (tiktoken unavailable)"),
        "runner": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
        },
        "process_max_rss_mb": max_rss_mb(),
        "assumptions": [
            "same system prompt, objectives, provider, fetcher, extraction and standard-profile limits",
            "A-seq-5k: one tool call per round; web_fetch truncated at 5000 chars",
            "A-par-full: parallel fetches in one round; full extracted text",
            "each round's input = whole transcript so far (no host-side pruning or prompt caching)",
            "final answer round counted as input only; output tokens not modelled",
            "cache disabled for every variant (cold)",
        ],
        "not_measured": [
            "real model inference, rounds chosen by a model, output tokens, answer correctness",
            "actual cost (no paid API calls were made); estimated cost = tokens x your price",
            "Baseline C (hybrid with auxiliary models): not implemented",
        ],
        "summary": summary,
        "cases": rows,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    keys = list(next(iter(rep["summary"].values())).keys())
    keys += [k for k in rep["summary"]["A-seq-5k"] if k not in keys]
    names = list(rep["summary"])
    lines = [
        f"# {rep['benchmark']}",
        "",
        f"**{rep['kind']}.**",
        "",
        f"- Date: {rep['date']}; commit `{rep['commit']}`; tokenizer: {rep['tokenizer']}  ",
        f"- Runner: {rep['runner']['platform']}, Python {rep['runner']['python']}, "
        f"{rep['runner']['cpus']} CPUs; adaptive sizing (ADR-0012) `{rep.get('adaptive_sizing', True)}`",
        "",
        "| Metric | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for k in keys:
        lines.append(f"| {k} | " + " | ".join(str(rep["summary"][n].get(k, "-")) for n in names) + " |")
    lines += ["", "Assumptions: " + "; ".join(rep["assumptions"]) + "."]
    lines += ["", "Not measured: " + "; ".join(rep["not_measured"]) + "."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="fixture", choices=["fixture", "searxng"])
    ap.add_argument("--out", default="benchmarks/reports/baseline")
    ap.add_argument("--no-adaptive-sizing", action="store_true", help="fill the allowance (pre-ADR-0012)")
    args = ap.parse_args()
    if args.backend == "searxng" and not os.environ.get("DRE_SEARXNG_URL"):
        raise SystemExit("DRE_SEARXNG_URL is required")
    rep = anyio.run(run, args.backend, not args.no_adaptive_sizing)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
