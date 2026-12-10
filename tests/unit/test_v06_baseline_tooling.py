"""v0.6 Phase 6A tooling: the reproduction comparison never hides a semantic difference, keeps
size and digit-only text changes in their own classes, and reports held-out rows in aggregate
only (V06 directive §8, §13). The manifest records the execution-affecting inputs."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[2]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, REPO / f"benchmarks/v06/{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _report(status: str, recall: float, backend_ms: float, packet_bytes: int, held_status: str) -> dict:
    return {
        "commit": "x" if backend_ms < 50 else "y",
        "summary": {"ALL": {"incorrect_complete": 0, "backend_ms_p50": backend_ms}},
        "checks": [{"check": "stopped", "value": f"{backend_ms / 10:.3f} s"}],
        "cases": [
            {
                "id": "c1",
                "partition": "calibration",
                "status": status,
                "fact_recall": recall,
                "backend_ms": backend_ms,
                "packet_bytes": packet_bytes,
            },
            {
                "id": "v1",
                "partition": "validation",
                "status": held_status,
                "fact_recall": 1.0,
                "backend_ms": backend_ms,
                "packet_bytes": packet_bytes,
            },
        ],
    }


def test_classes_are_separate_and_nothing_is_dropped() -> None:
    cmp = _load("compare_reports")
    r = cmp.compare(
        "eval850", _report("COMPLETE", 1.0, 10, 100, "COMPLETE"), _report("PARTIAL", 0.5, 90, 103, "PARTIAL")
    )
    semantic = {d["path"] for d in r["semantic"]}
    assert semantic == {"cases[c1].status", "cases[c1].fact_recall"}
    assert [d["path"] for d in r["size"]] == ["cases[c1].packet_bytes"]
    assert [d["path"] for d in r["numeric_text"]] == ["checks[stopped].value"]
    assert r["telemetry"] == 3  # commit, summary backend_ms_p50, c1 backend_ms


def test_held_out_rows_are_aggregate_only() -> None:
    cmp = _load("compare_reports")
    r = cmp.compare(
        "eval850", _report("COMPLETE", 1.0, 10, 100, "COMPLETE"), _report("COMPLETE", 1.0, 10, 100, "PARTIAL")
    )
    assert r["semantic"] == [] and r["size"] == []
    assert r["held_out"] == {
        "rows": 1,
        "rows_differing": 1,
        "fields": {"status": 1},
        "class": {"semantic": 1},
    }
    assert "v1" not in json.dumps(r)


def test_every_realworld_v2_row_is_held_out() -> None:
    cmp = _load("compare_reports")
    old = {"cases": [{"id": "q1", "mode": "quick", "status": "COMPLETE"}]}
    new = {"cases": [{"id": "q1", "mode": "quick", "status": "PARTIAL"}]}
    r = cmp.compare("realworld_v2", old, new)
    assert r["semantic"] == [] and r["held_out"]["rows_differing"] == 1
    assert "q1" not in json.dumps(r)


def test_manifest_separates_execution_inputs() -> None:
    m = _load("baseline_manifest").build()
    ex = m["execution_affecting"]
    assert set(ex["config"]) >= {"defaults.yaml", "budgets.yaml", "ranking.yaml"}
    assert ex["versions"]["isolation_mode"] == "process"
    assert ex["versions"]["stage_workers"] == "off"
    assert "eval850_v1" in ex["datasets"] and len(ex["uv_lock_sha256"]) == 64
    assert "docs" in m["documentation_only"]["paths"]


def test_counts_in_text_stay_semantic() -> None:
    cmp = _load("compare_reports")
    r = cmp.compare("x", {"summary": {"abstention": "115/116"}}, {"summary": {"abstention": "116/116"}})
    assert [d["path"] for d in r["semantic"]] == ["summary.abstention"] and r["numeric_text"] == []
