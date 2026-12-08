"""Benchmark case inventory against REQ-TST-006's 850-case suite (corrective directive §11).

Counts **unique cases** per dataset and per MASTER category, and **predefined permutations**
(conditions x modes, repetitions) separately. Repetitions of identical cases are never cases.
Model-driven evaluations are listed separately: they reuse objectives from these datasets.

    python benchmarks/inventory_cases.py --out benchmarks/reports/inventory
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
DS = REPO / "benchmarks/datasets"
TARGET = 850
# MASTER "Benchmarks": nonresearch, simple, current, technical, comparison, deep, duplicates,
# security, failure, concurrency
CATEGORIES = ("nonresearch", "simple", "current", "technical", "comparison", "deep", "duplicates",
              "security", "failure", "concurrency")  # fmt: skip
# realworld and discovery case kinds mapped to the MASTER categories (author's mapping, stated)
REALWORLD_MAP = {"standards": "technical", "software release": "current", "government publication": "deep",
                 "technical documentation": "technical"}  # fmt: skip
DISCOVERY_MAP = {"conflict": "comparison", "unavailable": "failure", "unanswerable": "failure",
                 "undiscoverable": "failure"}  # fmt: skip


def _jsonl(p: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def inventory() -> dict[str, Any]:
    sets: list[dict[str, Any]] = []
    cat: Counter[str] = Counter()

    fx = _jsonl(DS / "fixture_v1.jsonl")
    for c in fx:
        cat[c["category"]] += 1
    sets.append({"dataset": "fixture_v1", "level": "end-to-end, scored", "unique_cases": len(fx),
                 "permutations": "repetitions (warm) only"})  # fmt: skip

    dv = _jsonl(DS / "discovery_v1/topics.jsonl")
    for t in dv:
        cat[DISCOVERY_MAP.get(t["case"], "simple")] += 1
    perm = f"{len(dv)} topics x 8 source conditions x 2 modes = {len(dv) * 16} runs"
    sets.append({"dataset": "discovery_v1", "level": "end-to-end, scored", "unique_cases": len(dv),
                 "permutations": perm})  # fmt: skip

    rw = _jsonl(DS / "realworld_v1/objectives.jsonl")
    for o in rw:
        k = o["kind"].split(";")[0]
        cat["failure" if o.get("expect_insufficient") else REALWORLD_MAP.get(k, "technical")] += 1
    sets.append({"dataset": "realworld_v1", "level": "end-to-end, scored (real documents)",
                 "unique_cases": len(rw), "permutations": "x 2 modes"})  # fmt: skip

    rw2 = _jsonl(DS / "realworld_v2/objectives.jsonl")
    sets.append({"dataset": "realworld_v2", "level": "written, NOT scored (page acquisition blocked)",
                 "unique_cases": len(rw2), "counted": False})  # fmt: skip

    rk = _jsonl(DS / "ranking_v1/cases.jsonl")
    sets.append({"dataset": "ranking_v1", "level": "component (candidate ranking), scored",
                 "unique_cases": len(rk), "permutations": "weight grid"})  # fmt: skip

    scored_e2e = len(fx) + len(dv) + len(rw)
    return {
        "target": TARGET,
        "datasets": sets,
        "end_to_end_unique_cases_scored": scored_e2e,
        "component_unique_cases_scored": len(rk),
        "unique_cases_scored_total": scored_e2e + len(rk),
        "end_to_end_by_category": {c: cat.get(c, 0) for c in CATEGORIES},
        "categories_without_end_to_end_cases": [c for c in CATEGORIES if not cat.get(c)],
        "gap_to_target_end_to_end": TARGET - scored_e2e,
        "not_counted": [
            "repetitions and condition x mode permutations (listed per dataset)",
            "unit, regression and security tests (pass/fail checks, not evaluation cases)",
            "isolation parity documents, document-extraction fixtures, hostile documents, load-test calls",
            "model-driven pilots (Fireworks: 20 objectives from discovery_v1/fixture_v1; host pilot: 9) "
            "reuse objectives above and are reported separately",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    rep = inventory()
    text = json.dumps(rep, indent=1)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "inventory.json").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
