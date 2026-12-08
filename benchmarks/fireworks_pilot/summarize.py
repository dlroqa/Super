"""Summarize Fireworks pilot sessions (directive §17-§19): per condition, paired, by set.

    python benchmarks/fireworks_pilot/summarize.py [--model accounts/fireworks/models/glm-5p3-flash]

Reads ``benchmarks/reports/fireworks_pilot/sessions/*.json`` and writes ``summary.json`` and
``summary.md`` beside them. Every figure comes from recorded sessions; nothing is re-run.

Outcome classes per session (COMPUTED from the answer, deterministic):

- ``correct``: every expected substring present (pilot grading rules);
- ``abstained``: not correct, the answer says the evidence is insufficient, no number in it that
  is missing from the tool results (appropriate when the primary source was not reachable);
- ``other``: not correct and not a grounded abstention (includes budget exhaustion).
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SESSIONS = REPO / "benchmarks/reports/fireworks_pilot/sessions"
_INSUFFICIENT = re.compile(
    r"insufficient|not (find|found|available|mention)|no (information|evidence|source|reliable)"
    r"|could not|couldn't|unable|cannot be (found|verified|determined)",
    re.I,
)
CONDS = ("A", "B", "Bc")
ALL_CONDS = ("A", "A8", "B", "Bc")


def classify(s: dict[str, Any]) -> str:
    if s["answer_correct"]:
        return "correct"
    if (
        s["outcome"] == "ANSWERED"
        and _INSUFFICIENT.search(s["answer"])
        and s["answer_numbers_grounded"] is not False
    ):
        return "abstained"
    return "other"


def med(xs: list[float]) -> float:
    return round(statistics.median(xs), 1) if xs else 0.0


def load(model: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
    stages = json.loads((HERE / "objectives.json").read_text())["stages"]
    set_of = {
        i["id"]: ("pilot set" if st in ("smoke", "pilot") else "discovery set")
        for st, items in stages.items()
        for i in items
    }
    rows = []
    for f in sorted(SESSIONS.glob("*.json")):
        rec = json.loads(f.read_text())
        models = {r.get("model") for r in rec["requests"] if r.get("model")}
        if models and models != {model}:
            continue
        s = rec["summary"]
        s["class"] = classify(s)
        s["uncached_input"] = s["prompt_tokens"] - s["cached_tokens"]
        s["set"] = set_of.get(s["objective"], "?")
        rows.append(s)
    return rows, set_of


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for c in ALL_CONDS:
        r = [x for x in rows if x["condition"] == c]
        if not r:
            continue
        out[c] = {
            "sessions": len(r),
            "correct": sum(x["class"] == "correct" for x in r),
            "abstained": sum(x["class"] == "abstained" for x in r),
            "other": sum(x["class"] == "other" for x in r),
            "budget_exhausted": sum(x["outcome"].startswith("BUDGET") for x in r),
            "citations_grounded": sum(x["citations_grounded"] is True for x in r),
            "with_citations": sum(x["citations_grounded"] is not None for x in r),
            "primary_cited": sum(x["cites_expected_source"] is True for x in r),
            "primary_labelled": sum(x["cites_expected_source"] is not None for x in r),
            "contradiction_reported": sum(x["contradiction_reported"] is True for x in r),
            "contradiction_cases": sum(x["contradiction_reported"] is not None for x in r),
            "input_tokens_sum": sum(x["prompt_tokens"] for x in r),
            "uncached_input_sum": sum(x["uncached_input"] for x in r),
            "cached_input_sum": sum(x["cached_tokens"] for x in r),
            "output_tokens_sum": sum(x["completion_tokens"] for x in r),
            "reasoning_tokens_sum": sum(
                x["reasoning_tokens"] for x in r if isinstance(x["reasoning_tokens"], int)
            ),
            "input_tokens_median": med([x["prompt_tokens"] for x in r]),
            "inference_requests_median": med([x["inference_requests"] for x in r]),
            "tool_calls_median": med([x["tool_calls"] for x in r]),
            "tool_calls_sum": sum(x["tool_calls"] for x in r),
            "repeated_dre_calls": sum(x["repeated_dre_calls"] for x in r),
            "tool_result_chars_median": med([x["tool_result_chars"] for x in r]),
            "duration_ms_median": med([x["duration_ms"] for x in r]),
            "provider_latency_ms_median": med([x["provider_latency_ms"] for x in r]),
            "dre_backend_ms_median": med([sum(x["dre_backend_ms"]) for x in r if x["dre_backend_ms"]]),
            "calculated_cost_usd": round(sum(x["calculated_cost_nusd"] for x in r) / 1e9, 6),
            "ledger_charge_usd": round(sum(x["ledger_charge_nusd"] for x in r) / 1e9, 6),
        }
    return out


def paired(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for x in rows:
        by[x["objective"]][x["condition"]] = x
    complete = {o: v for o, v in by.items() if all(c in v for c in CONDS)}
    res: dict[str, Any] = {"matched_objectives": len(complete)}
    for a, b in (("A", "B"), ("B", "Bc"), ("A", "Bc"), ("A8", "B"), ("A8", "Bc")):
        both = {o: v for o, v in by.items() if a in v and b in v}
        if not both:
            continue
        d_in = [v[b]["prompt_tokens"] - v[a]["prompt_tokens"] for v in both.values()]
        d_cost = [v[b]["calculated_cost_nusd"] - v[a]["calculated_cost_nusd"] for v in both.values()]
        rel = [(v[b]["prompt_tokens"] - v[a]["prompt_tokens"]) / v[a]["prompt_tokens"] for v in both.values()]
        res[f"{a}_vs_{b}"] = {
            "objectives": len(both),
            "median_input_delta_tokens": med(d_in),
            "median_input_delta_pct": round(100 * statistics.median(rel), 1),
            "total_input_delta_pct": round(
                100
                * (
                    sum(v[b]["prompt_tokens"] for v in both.values())
                    / sum(v[a]["prompt_tokens"] for v in both.values())
                    - 1
                ),
                1,
            ),
            "total_output_delta_pct": round(
                100
                * (
                    sum(v[b]["completion_tokens"] for v in both.values())
                    / sum(v[a]["completion_tokens"] for v in both.values())
                    - 1
                ),
                1,
            ),
            "total_cost_delta_pct": round(
                100
                * (
                    sum(v[b]["calculated_cost_nusd"] for v in both.values())
                    / sum(v[a]["calculated_cost_nusd"] for v in both.values())
                    - 1
                ),
                1,
            ),
            "median_cost_delta_usd": round(statistics.median(d_cost) / 1e9, 6),
            "objectives_where_second_uses_more_input": sorted(
                o for o, v in both.items() if v[b]["prompt_tokens"] > v[a]["prompt_tokens"]
            ),
            "objectives_where_second_costs_more": sorted(
                o for o, v in both.items() if v[b]["calculated_cost_nusd"] > v[a]["calculated_cost_nusd"]
            ),
            "correctness_first_vs_second": (
                sum(v[a]["class"] == "correct" for v in both.values()),
                sum(v[b]["class"] == "correct" for v in both.values()),
            ),
        }
    res["per_objective"] = {
        o: {
            c: {
                k: v[c][k]
                for k in (
                    "class",
                    "outcome",
                    "prompt_tokens",
                    "completion_tokens",
                    "tool_calls",
                    "inference_requests",
                    "calculated_cost_nusd",
                )
            }
            for c in ALL_CONDS
            if c in v
        }
        for o, v in sorted(complete.items())
    }
    return res


def markdown(summary: dict[str, Any]) -> str:
    agg = summary["all"]
    keys = [
        ("Sessions", "sessions"),
        ("Correct (expected answer)", "correct"),
        ("Appropriate abstention", "abstained"),
        ("Other (incl. budget exhausted)", "other"),
        ("Budget exhausted (4-round cap)", "budget_exhausted"),
        ("Citations grounded / answers with citations", None),
        ("Primary source cited / labelled", None),
        ("Both conflicting values reported / conflict cases", None),
        ("Input tokens, sum (MEASURED)", "input_tokens_sum"),
        ("of which cached (MEASURED)", "cached_input_sum"),
        ("Uncached input, sum", "uncached_input_sum"),
        ("Output tokens, sum (MEASURED)", "output_tokens_sum"),
        ("of which reasoning (MEASURED)", "reasoning_tokens_sum"),
        ("Input tokens, median", "input_tokens_median"),
        ("Inference requests, median", "inference_requests_median"),
        ("Tool calls, median / sum", None),
        ("Repeated DRE calls", "repeated_dre_calls"),
        ("Tool-result chars, median", "tool_result_chars_median"),
        ("Session duration ms, median", "duration_ms_median"),
        ("Provider latency ms, median", "provider_latency_ms_median"),
        ("DRE backend ms, median", "dre_backend_ms_median"),
        ("Calculated cost USD (COMPUTED)", "calculated_cost_usd"),
    ]
    conds = [c for c in ALL_CONDS if c in agg]
    lines = ["| Metric | " + " | ".join(conds) + " |", "|---|" + "---:|" * len(conds)]
    for label, k in keys:
        cells = []
        for c in conds:
            a = agg.get(c, {})
            if k:
                cells.append(str(a.get(k, "-")))
            elif label.startswith("Citations"):
                cells.append(f"{a['citations_grounded']}/{a['with_citations']}")
            elif label.startswith("Primary"):
                cells.append(f"{a['primary_cited']}/{a['primary_labelled']}")
            elif label.startswith("Both"):
                cells.append(f"{a['contradiction_reported']}/{a['contradiction_cases']}")
            else:
                cells.append(f"{a['tool_calls_median']} / {a['tool_calls_sum']}")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="accounts/fireworks/models/glm-5p3-flash")
    args = ap.parse_args()
    rows, _ = load(args.model)
    summary = {
        "model": args.model,
        "all": aggregate(rows),
        "by_set": {s: aggregate([x for x in rows if x["set"] == s]) for s in ("pilot set", "discovery set")},
        "paired": paired(rows),
    }
    (SESSIONS.parent / "summary.json").write_text(json.dumps(summary, indent=1))
    md = markdown(summary)
    head = (
        f"# Fireworks pilot summary ({args.model})\n\nGenerated by "
        "`benchmarks/fireworks_pilot/summarize.py` from `sessions/`. "
        "See docs/benchmarks/FIREWORKS_PILOT.md.\n\n"
    )
    (SESSIONS.parent / "summary.md").write_text(head + md)
    print(md)
    print(json.dumps({k: v for k, v in summary["paired"].items() if k != "per_objective"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
