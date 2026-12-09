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

# Mandatory closure directive §4 allocation, reconciled with MASTER's category list (closure
# report §5): the directive's ten categories keep their order of magnitude; 75 cases move to the
# three MASTER categories the directive's table omits (duplicates, security, nonresearch). Total
# stays 850. Every existing scored case is mapped to exactly one category (``closure_category``).
ALLOCATION = {
    "factual": 90,
    "numerical": 90,
    "dates": 70,
    "multi-source": 90,
    "technical": 90,
    "contradictory": 70,
    "unanswerable": 70,
    "long-document": 65,
    "authoritative": 65,
    "budget-failure-concurrency": 75,
    "duplicates": 30,
    "security": 25,
    "nonresearch": 20,
}
assert sum(ALLOCATION.values()) == TARGET
FIXTURE_CLOSURE = {
    "rel-date": "dates",
    "mem": "numerical",
    "compat": "technical",
    "limits": "technical",
    "compare": "multi-source",
    "price": "numerical",
    "advisory": "dates",
    "dup-queries": "duplicates",
    "nonresearch": "nonresearch",
    "injection": "security",
}
DISCOVERY_CLOSURE = {
    "conflict": "contradictory",
    "unavailable": "budget-failure-concurrency",
    "unanswerable": "unanswerable",
}  # all other discovery cases: authoritative


def closure_category(dataset: str, case: dict[str, Any]) -> str:
    """The closure-directive category of an existing scored case (author's mapping, stated)."""
    if dataset == "fixture_v1":
        return FIXTURE_CLOSURE[case["id"]]
    if dataset == "discovery_v1":
        return DISCOVERY_CLOSURE.get(case["case"], "authoritative")
    if dataset in ("realworld_v1", "realworld_v2"):
        k = case["kind"]
        if case.get("expect_insufficient"):
            return "unanswerable"
        for key, cat in (
            ("primary vs secondary", "authoritative"),
            ("multi", "multi-source"),
            ("long document", "long-document"),
            ("numerical", "numerical"),
            ("version", "dates"),
            ("renamed", "dates"),
            ("date", "dates"),
            ("year", "dates"),
            ("software release", "dates"),
            ("demanding", "technical"),
        ):
            if key in k:
                return cat
        return "factual"
    if dataset == "eval850_v1":
        return case["category"]
    raise KeyError(dataset)


def existing_by_category() -> Counter[str]:
    """Closure categories of the 66 scored cases that predate eval850_v1 (realworld_v2 excluded: unscored)."""
    c: Counter[str] = Counter()
    for ds, path in (
        ("fixture_v1", DS / "fixture_v1.jsonl"),
        ("discovery_v1", DS / "discovery_v1/topics.jsonl"),
        ("realworld_v1", DS / "realworld_v1/objectives.jsonl"),
    ):
        for case in _jsonl(path):
            c[closure_category(ds, case)] += 1
    return c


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

    ev = _jsonl(DS / "eval850_v1/cases.jsonl") if (DS / "eval850_v1/cases.jsonl").is_file() else []
    for c in ev:
        cat[c["master_category"]] += 1
    sets.append({"dataset": "eval850_v1", "level": "end-to-end, generated fictional corpus, scored by "
                 "benchmarks/eval_850.py (valid scored count: its report)", "unique_cases": len(ev),
                 "permutations": "none (each case runs once in its own mode)"})  # fmt: skip

    closure: Counter[str] = existing_by_category() + Counter(c["category"] for c in ev)
    partitions = {
        "regression (labels inspected: fixture_v1, discovery_v1, realworld_v1)": len(fx) + len(dv) + len(rw)
    }
    partitions.update({f"eval850_v1 {k}": n for k, n in sorted(Counter(c["partition"] for c in ev).items())})
    scored_e2e = len(fx) + len(dv) + len(rw) + len(ev)
    return {
        "target": TARGET,
        "datasets": sets,
        "end_to_end_unique_cases_defined": scored_e2e,
        "note": "defined is not scored: the valid scored count of eval850_v1 comes from eval_850.py's report",
        "component_unique_cases_scored": len(rk),
        "unique_cases_defined_total": scored_e2e + len(rk),
        "end_to_end_by_category": {c: cat.get(c, 0) for c in CATEGORIES},
        "categories_without_end_to_end_cases": [c for c in CATEGORIES if not cat.get(c)],
        "gap_to_target_end_to_end_defined": max(0, TARGET - scored_e2e),
        "closure_allocation": {
            c: {"allocated": n, "defined": closure.get(c, 0)} for c, n in ALLOCATION.items()
        },
        "partitions": partitions,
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
