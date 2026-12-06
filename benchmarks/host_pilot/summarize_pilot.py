"""Re-grade every recorded pilot session from its sanitized raw stream and print the summary.

Grading is deterministic and reproducible from the committed records: run
``python benchmarks/host_pilot/summarize_pilot.py`` to regenerate docs/benchmarks/HOST_PILOT.md tables.
"""

from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "benchmarks/host_pilot"))

from run_host_pilot import parse  # noqa: E402

COLS = ["answer_correct", "cites_expected_source", "citations_grounded", "tool_invocations",
        "inference_rounds", "total_input_tokens", "input_tokens", "cache_creation_input_tokens",
        "cache_read_input_tokens", "output_tokens", "tool_result_tokens_est", "duration_ms",
        "dre_backend_ms", "cost_estimate_usd"]  # fmt: skip


def load(raw_dir: Path) -> list[dict]:
    spec = json.loads((REPO / "benchmarks/host_pilot/objectives.json").read_text())
    items = {i["id"]: i for k in ("pilot", "expansion", "live") for i in spec[k]}
    rows = []
    for f in sorted(raw_dir.glob("*.jsonl")):
        oid, cond = f.stem.rsplit("-", 1)
        rows.append(parse(f.read_text(), items[oid], cond))
    return rows


def main() -> None:
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "benchmarks/reports/host_pilot/raw"
    rows = load(raw)
    print("| objective | cond | " + " | ".join(COLS) + " |")
    print("|---|---|" + "---|" * len(COLS))
    for r in sorted(rows, key=lambda r: (r["backend"], r["id"], r["condition"])):
        print(f"| {r['id']} | {r['condition']} | " + " | ".join(str(r[c]) for c in COLS) + " |")
    print()
    order = ["A", "B", "Bc"]
    conds = sorted({r["condition"] for r in rows}, key=lambda c: order.index(c) if c in order else 99)
    groups = [(c, b) for b in ("all", "fixture", "searxng") for c in conds]
    for c, backend in groups:
        rs = [r for r in rows if r["condition"] == c and backend in ("all", r["backend"])]
        n = len(rs)
        if not n:
            continue
        print(f"[{backend}] ", end="")

        def med(k: str, rs: list = rs) -> float:
            return st.median([r[k] for r in rs])

        def tot(k: str, rs: list = rs) -> float:
            return round(sum(r[k] for r in rs), 4)

        cites = [r["cites_expected_source"] for r in rs if r["cites_expected_source"] is not None]
        grounded = [r["citations_grounded"] for r in rs if r["citations_grounded"] is not None]
        print(f"{c}: n={n} correct={sum(r['answer_correct'] for r in rs)}/{n} "
              f"cites_expected={sum(cites)}/{len(cites)} grounded={sum(grounded)}/{len(grounded)} "
              f"median tools={med('tool_invocations')} rounds={med('inference_rounds')} "
              f"input={med('total_input_tokens')} output={med('output_tokens')} "
              f"tool_result_est={med('tool_result_tokens_est')} duration_ms={med('duration_ms')} | "
              f"total input={tot('total_input_tokens')} cache_create={tot('cache_creation_input_tokens')} "
              f"cache_read={tot('cache_read_input_tokens')} output={tot('output_tokens')} "
              f"cost_estimate_usd={tot('cost_estimate_usd')}")  # fmt: skip


if __name__ == "__main__":
    main()
