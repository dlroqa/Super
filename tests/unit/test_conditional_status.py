"""CONDITIONALLY_SATISFIED status semantics (ADR-0029, V05-RC §9).

A conditional requirement is satisfied by a verified fail-closed gate, never VERIFIED by it, and
it is reported separately from technical work.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

REPO = Path(__file__).resolve().parents[2]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = _load("gen_traceability")
R = _load("readiness_gate")
RUNS = {"security": "https://github.com/x/y/actions/runs/1 (abc)"}


def _row(**kw: Any) -> dict[str, Any]:
    base = {
        "id": "REQ-X-001",
        "src": "T",
        "text": "t",
        "status": "IMPLEMENTED",
        "ci": ["security"],
        "notes": "n",
    }
    return {**base, **kw}


def test_promote_moves_a_conditional_row_to_conditionally_satisfied_never_verified() -> None:
    data = {
        "ci_runs": dict(RUNS),
        "requirements": [_row(condition="when a browser exists"), _row(id="REQ-X-002")],
    }
    assert G.promote(data) == 2
    st = {r["id"]: r["status"] for r in data["requirements"]}
    assert st == {"REQ-X-001": "CONDITIONALLY_SATISFIED", "REQ-X-002": "VERIFIED"}
    assert G.validate(data) == []


def test_conditionally_satisfied_needs_a_condition_notes_and_recorded_ci() -> None:
    no_cond = {"ci_runs": dict(RUNS), "requirements": [_row(status="CONDITIONALLY_SATISFIED")]}
    assert any("requires condition" in e for e in G.validate(no_cond))
    no_run = {"ci_runs": {}, "requirements": [_row(status="CONDITIONALLY_SATISFIED", condition="c")]}
    assert any("no recorded passing run" in e for e in G.validate(no_run))


def test_matrix_counts_it_separately_and_shows_the_condition() -> None:
    data = {"ci_runs": dict(RUNS), "requirements": [_row(status="CONDITIONALLY_SATISFIED", condition="c1")]}
    md = G.render_matrix(data)
    assert "| CONDITIONALLY_SATISFIED | 1 |" in md and "| VERIFIED | 0 |" in md
    assert "Condition: c1." in md


def _entry(status: str, remaining: list[str]) -> dict[str, Any]:
    e = {f: "-" for f in R.FIELDS}
    e.update(
        id="REQ-X-001", status=status, remaining=remaining, category="security", critical=False, blockers=[]
    )
    return e


def test_readiness_reports_conditional_rows_separately() -> None:
    trace = {"requirements": [_row(status="CONDITIONALLY_SATISFIED", condition="c")]}
    reg = {"outstanding": [_entry("CONDITIONALLY_SATISFIED", ["activation"])]}
    assert R.consistency(trace, reg) == []
    v = R.verdict(trace, reg)
    assert v["conditional"] == ["REQ-X-001"] and v["technical_open"] == []


def test_activation_only_for_conditional_rows() -> None:
    trace = {"requirements": [_row(status="IMPLEMENTED")]}
    reg = {"outstanding": [_entry("IMPLEMENTED", ["activation"])]}
    assert any("activation" in e for e in R.consistency(trace, reg))
    trace2 = {"requirements": [_row(status="CONDITIONALLY_SATISFIED", condition="c")]}
    reg2 = {"outstanding": [_entry("CONDITIONALLY_SATISFIED", ["verification"])]}
    assert any("activation" in e for e in R.consistency(trace2, reg2))
