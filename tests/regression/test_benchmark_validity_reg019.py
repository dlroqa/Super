"""REG-019: a benchmark workflow passed while SearXNG returned no results (run 47600079635).

The live job reported success with 8 searches, 0 errors and 0 results for every objective.
These tests replay that run's real report (``tests/fixtures/benchmark_validity``) through the
validity gate (ADR-0014) and check that it can no longer pass, while a valid run still does and
a valid run that misses a target stays visible as VALID_TARGET_MISS.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "benchmark_validity"
_spec = importlib.util.spec_from_file_location("bench_validity", REPO / "benchmarks" / "validity.py")
assert _spec and _spec.loader
V = importlib.util.module_from_spec(_spec)
sys.modules["bench_validity"] = V
_spec.loader.exec_module(V)


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIX / name).read_text(encoding="utf-8"))
    return data


def test_reg019_voided_live_run_is_invalid_environment() -> None:
    a = V.assess("live", load("run47600079635_live_void.json"))
    assert a.outcome == V.INVALID_ENVIRONMENT
    assert not a.gate_passes
    assert a.case_classes == {"provider_empty": 8}
    assert a.samples_valid == 0


def test_reg019_voided_simulated_baseline_is_invalid_environment() -> None:
    a = V.assess("baseline_live", load("run47600079635_baseline_live_void.json"))
    assert a.outcome == V.INVALID_ENVIRONMENT
    assert not a.gate_passes


def test_reg019_gate_cli_fails_on_voided_run(tmp_path: Path) -> None:
    out = tmp_path / "validity.json"
    rc = V.main(
        ["gate", "--kind", "live", "--report", str(FIX / "run47600079635_live_void.json"), "--out", str(out)]
    )
    assert rc == 1
    rec = json.loads(out.read_text())
    assert rec["outcome"] == "INVALID_ENVIRONMENT" and rec["gate_passes"] is False


def test_valid_live_run_passes() -> None:
    a = V.assess("live", load("run47600433361_live_valid.json"))
    assert a.outcome == V.VALID_PASS, a.reasons
    assert a.samples_valid == 8


def test_valid_fixture_run_passes() -> None:
    assert V.assess("fixture", load("run47600433361_fixture_valid.json")).outcome == V.VALID_PASS


def test_target_miss_is_valid_and_visible(tmp_path: Path) -> None:
    rep = load("run47600433361_live_valid.json")
    rep["summary"]["expected_fact_recall"] = 0.5
    a = V.assess("live", rep)
    assert a.outcome == V.VALID_TARGET_MISS
    assert a.gate_passes
    assert any("expected_fact_recall" in m for m in a.target_misses)
    p = tmp_path / "r.json"
    p.write_text(json.dumps(rep))
    assert V.main(["gate", "--kind", "live", "--report", str(p), "--out", str(tmp_path / "v.json")]) == 0


def test_missing_report_is_execution_failure(tmp_path: Path) -> None:
    rc = V.main(
        ["gate", "--kind", "live", "--report", str(tmp_path / "nope.json"), "--out", str(tmp_path / "v.json")]
    )
    assert rc == 1
    assert json.loads((tmp_path / "v.json").read_text())["outcome"] == V.EXECUTION_FAILURE


@pytest.mark.parametrize("bad", [None, "fast", float("nan"), True])
def test_malformed_metric_is_execution_failure(bad: Any) -> None:
    rep = load("run47600433361_live_valid.json")
    rep["summary"]["cold_ms_p50"] = bad
    assert V.assess("live", rep).outcome == V.EXECUTION_FAILURE


def test_missing_target_metric_is_execution_failure_not_a_miss() -> None:
    rep = load("run47600433361_live_valid.json")
    del rep["summary"]["cold_ms_p95"]
    a = V.assess("live", rep)
    assert a.outcome == V.EXECUTION_FAILURE


def test_missing_objectives_is_incomplete() -> None:
    rep = load("run47600433361_live_valid.json")
    rep["cases"] = rep["cases"][:5]
    a = V.assess("live", rep)
    assert a.outcome == V.INCOMPLETE
    assert not a.gate_passes


def test_partly_empty_run_below_minimum_is_invalid_environment() -> None:
    rep = load("run47600433361_live_valid.json")
    for c in rep["cases"][:3]:
        c["search_results"] = 0
    a = V.assess("live", rep)  # 5 valid < 6 required, all losses environmental
    assert a.outcome == V.INVALID_ENVIRONMENT


def test_partly_empty_run_above_minimum_is_valid_but_reported() -> None:
    rep = load("run47600433361_live_valid.json")
    rep["cases"][0]["search_results"] = 0
    a = V.assess("live", rep)
    assert a.gate_passes
    assert a.case_classes.get("provider_empty") == 1
    assert any("without usable search results" in r for r in a.reasons)


def test_unusable_probe_invalidates_even_a_good_report() -> None:
    a = V.assess(
        "live", load("run47600433361_live_valid.json"), probe={"usable": False, "reason": "no results"}
    )
    assert a.outcome == V.INVALID_ENVIRONMENT


def test_case_classification() -> None:
    base = {
        "searches": 3,
        "search_failures": 0,
        "search_results": 12,
        "status": "COMPLETE",
        "pages_fetched": 2,
    }
    assert V.classify_search_case(base) == "ok"
    assert V.classify_search_case({**base, "search_failures": 3}) == "provider_error"
    assert V.classify_search_case({**base, "search_results": 0}) == "provider_empty"
    assert V.classify_search_case({**base, "searches": 0}) == "not_executed"
    assert V.classify_search_case({**base, "status": "FAILED"}) == "failed"
    # a deadline hit is a valid (measured) sample, counted separately
    assert V.classify_search_case({**base, "status": "BUDGET_EXHAUSTED"}) == "deadline"
    timed = copy.deepcopy(base) | {"cold_fetch_outcomes": {"fetches_cut_by_deadline": 2}}
    assert V.classify_search_case(timed) == "deadline"


def test_probe_reports_unreachable_provider() -> None:
    res = V.probe_searxng("http://127.0.0.1:9", timeout_s=1.0)
    assert res["usable"] is False and res["results"] == 0


def test_probe_rejects_non_http_scheme() -> None:
    assert V.probe_searxng("file:///etc")["usable"] is False


def test_spec_objectives_match_live_workload() -> None:
    sys.path.insert(0, str(REPO / "benchmarks"))
    from run_live_benchmark import WORKLOAD

    spec = V.load_spec()
    objectives = [o for o, _ in WORKLOAD]
    assert spec["live"]["objectives"] == objectives
    assert spec["baseline_live"]["objectives"] == objectives
    rows = [
        json.loads(x) for x in (REPO / "benchmarks/datasets/fixture_v1.jsonl").read_text().splitlines() if x
    ]
    assert spec["fixture"]["min_cases"] == len(rows)
    assert spec["baseline"]["min_valid_cases_per_variant"] == sum(bool(r["expected"]) for r in rows)


def test_load_spec_requires_every_harness_check() -> None:
    sys.path.insert(0, str(REPO / "benchmarks"))
    from run_load_test import CHECKS

    spec = V.load_spec()["load"]
    assert spec["objectives"] == list(CHECKS)
    assert spec["min_cases"] == spec["min_valid_cases"] == len(CHECKS)
    ok = {
        "benchmark": "load",
        "commit": "x",
        "summary": {"throughput_rps": 50.0, "p95_ms": 300.0, "error_rate": 0.0, "memory_growth_mb": 2.0},
        "cases": [{"objective": c, "status": "OK"} for c in CHECKS],
    }
    assert V.assess("load", ok).outcome == "VALID_PASS"
    failed = copy.deepcopy(ok)
    failed["cases"][0]["status"] = "FAILED"
    assert V.assess("load", failed).outcome not in V.GATE_PASSING
    missing = copy.deepcopy(ok)
    missing["cases"].pop()
    assert V.assess("load", missing).outcome == "INCOMPLETE"


def test_traceability_rejects_benchmark_run_without_valid_outcome() -> None:
    sys.path.insert(0, str(REPO / "scripts"))
    import gen_traceability as gt

    data = {
        "ci_runs": {"benchmarks": "https://example.invalid/runs/1 (abc)"},
        "requirements": [{"id": "X-1", "status": "VERIFIED", "ci": ["benchmarks"]}],
    }
    errors = gt.validate(data)
    assert any("validity outcome" in e for e in errors)
    assert any("X-1" in e for e in errors)
    data["requirements"][0]["status"] = "IMPLEMENTED"
    assert gt.promote(copy.deepcopy(data)) == 0
    data["ci_runs"]["benchmarks"] += " VALID_TARGET_MISS"
    assert gt.validate(data) == []
    assert gt.promote(data) == 1


@pytest.mark.anyio
async def test_engine_diagnostics_count_search_results(engine: Any) -> None:
    """The live report's per-case ``search_results`` comes from this diagnostic."""
    from tests.conftest import RELEASE_REQ

    hit: dict[str, int] = {}
    await engine.research(RELEASE_REQ, diagnostics=hit)
    assert hit["search_results"] > 0
    empty: dict[str, int] = {}
    p = await engine.research({"objective": "zzqx unrelated nonsense token"}, diagnostics=empty)
    assert empty["search_results"] == 0 and empty["search_attempts"] >= 1
    row = {
        "searches": empty["search_attempts"],
        "search_failures": empty["search_failures"],
        "search_results": empty["search_results"],
        "status": p.status.value,
    }
    assert V.classify_search_case(row) == "provider_empty"
