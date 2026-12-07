"""The ranking calibration set and evaluator (ADR-0024, V04 §14)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CASES = REPO / "benchmarks/datasets/ranking_v1/cases.jsonl"


def _module(path: Path, name: str) -> Any:
    sys.path.insert(0, str(REPO / "benchmarks"))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cases() -> list[dict[str, Any]]:
    return [json.loads(x) for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_committed_cases_match_the_builder() -> None:
    build = _module(REPO / "benchmarks/datasets/ranking_v1/build.py", "ranking_v1_build")
    assert build.build() == _cases()


def test_partitions_are_disjoint_and_cover_every_category() -> None:
    cases = _cases()
    build = _module(REPO / "benchmarks/datasets/ranking_v1/build.py", "ranking_v1_build")
    for part in ("calibration", "heldout"):
        cats = [c["category"] for c in cases if c["partition"] == part]
        assert sorted(set(cats)) == sorted(build.CATEGORIES)
        assert len(cats) == len(build.CATEGORIES) * build.PER_CATEGORY
    urls = {
        p: {u for c in cases if c["partition"] == p for u in c["labels"]} for p in ("calibration", "heldout")
    }
    assert not urls["calibration"] & urls["heldout"]
    for c in cases:  # every returned result is labelled
        assert {r["url"] for r in c["results"]} <= set(c["labels"])


def test_evaluator_separates_retrieval_from_ranking_failures() -> None:
    ev = _module(REPO / "benchmarks/eval_ranking.py", "eval_ranking")
    from dre.config.settings import load_settings

    s = load_settings()
    w = ev.effective_weights(dict(s.ranking.weights), False)
    by_cat = {c["category"]: c for c in reversed(_cases())}
    unanswerable = ev.evaluate_case(by_cat["unanswerable"], w, s)
    assert unanswerable["failure"] == "retrieval" and unanswerable["ndcg"] is None
    conflict = ev.evaluate_case(by_cat["conflict"], w, s)
    assert conflict["conflict_kept"] is True and conflict["k"] == 6
    assert len(ev.grid()) == 286 and all(abs(sum(g.values()) - 1) < 1e-9 for g in ev.grid())


def test_decision_rule_blocks_regressions() -> None:
    ev = _module(REPO / "benchmarks/eval_ranking.py", "eval_ranking")
    base = {
        "ndcg": 0.5,
        "primary_selected": 1.0,
        "answerable": 1.0,
        "conflict_kept": 1.0,
        "comparison_covered": 1.0,
    }
    better = {**base, "ndcg": 0.6}
    assert ev.decide(base, better, {"x": {"ndcg": 0.5}}, {"x": {"ndcg": 0.6}})["heldout_rule_met"]
    worse_primary = {**better, "primary_selected": 0.9}
    assert not ev.decide(base, worse_primary, {"x": {"ndcg": 0.5}}, {"x": {"ndcg": 0.6}})["heldout_rule_met"]
    assert not ev.decide(base, better, {"x": {"ndcg": 0.5}}, {"x": {"ndcg": 0.4}})["heldout_rule_met"]
    assert not ev.decide(base, {**base, "ndcg": 0.51}, {}, {})["heldout_rule_met"]
