"""v0.5 regressions found while merging the v0.4 stack.

REG-028: 34 rows of ``traceability.yaml`` had an unquoted comma inside a flow mapping, so YAML
split the value into extra keys and REQUIREMENTS.md showed truncated requirement text (for example
REQ-SEC-009 read "Rate limits" instead of "Rate limits, secrets handling, redaction, safe errors").

REG-029: ``cpu_ms_charged`` summed per-charge rounded values, so it could exceed the rounded request
total ``cpu_ms_request`` (35 > 34 on CI run 47668602110, a push-event flake on PR #17's head).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from dre.budget.controller import BudgetController, BudgetLimits
from dre.contracts.models import ResearchRequest
from dre.orchestration.engine import ResearchEngine, _RunState

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("gen_traceability", REPO / "scripts" / "gen_traceability.py")
assert _spec and _spec.loader
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)


def test_reg028_repository_rows_have_only_known_keys() -> None:
    data = G.load()
    assert [e for e in G.validate(data) if "unknown keys" in e or "must be a string" in e] == []
    texts = {r["id"]: r["text"] for r in data["requirements"]}
    assert texts["REQ-SEC-009"] == "Rate limits, secrets handling, redaction, safe errors"
    assert texts["REQ-GOV-011"].endswith("(license, maintenance, security, Python, cost)")


def test_reg028_split_row_is_rejected() -> None:
    import yaml

    row = yaml.safe_load("[{id: REQ-X-001, src: T, text: a, b, status: VERIFIED, ci: [unit]}]")[0]
    errors = G.validate({"ci_runs": {"unit": "run 1"}, "requirements": [row]})
    assert any("unknown keys" in e for e in errors)


def _run() -> _RunState:
    limits = BudgetLimits(
        queries=1,
        candidates=1,
        page_fetches=1,
        provider_requests=1,
        bytes=1,
        browser_calls=0,
        evidence_tokens=256,
        rounds=1,
        deadline_s=1.0,
        target_sources_min=1,
        target_sources_max=1,
    )
    return _RunState(ResearchRequest(objective="x"), "quick", BudgetController(limits), 256, "public")


def test_reg029_charged_never_exceeds_request_total() -> None:
    run = _run()
    for _ in range(5):  # 5 x 0.6 ms: rounding each charge gave 5, the exact total rounds to 3
        ResearchEngine._charge_cpu(run, 0.6)
    assert run.diag["cpu_ms_charged"] == 3
    assert round(run.budget.cpu_used_ms) >= run.diag["cpu_ms_charged"]
    ResearchEngine._charge_cpu(run, -4.0)  # a negative measurement is never credited
    assert run.diag["cpu_ms_charged"] == 3


_cspec = importlib.util.spec_from_file_location("check_docs_v05", REPO / "scripts" / "check_docs.py")
assert _cspec and _cspec.loader
C = importlib.util.module_from_spec(_cspec)
_cspec.loader.exec_module(C)


def _fake_repo(tmp: Path, *, adr_rows: str, ecosystems: tuple[str, ...], template: str) -> Path:
    (tmp / "docs/decisions").mkdir(parents=True)
    (tmp / ".github").mkdir()
    (tmp / "pyproject.toml").write_text(
        '[project]\nname="x"\ndependencies=["httpx>=1", "PyYAML>=6"]\n'
        '[project.optional-dependencies]\npdf=["pypdf>=6"]\n'
    )
    (tmp / "docs/decisions/ADR-0003-dependencies.md").write_text(
        "| Dependency | Version | License | Use | Decision |\n|---|---|---|---|---|\n" + adr_rows
    )
    updates = "".join(f"  - package-ecosystem: {e}\n    directory: /\n" for e in ecosystems)
    (tmp / ".github/dependabot.yml").write_text("version: 2\nupdates:\n" + updates)
    (tmp / ".github/pull_request_template.md").write_text(template)
    return tmp


def test_gov011_and_gov003_checks_pass_on_repository() -> None:
    assert C.dependency_record_errors() == []
    assert C.dependency_automation_errors() == []


def test_gov011_missing_dependency_and_license_are_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = "| httpx / httpcore | 1 | BSD-3-Clause | x | y |\n| PyYAML | 6 | - | x | y |\n"
    monkeypatch.setattr(C, "ROOT", _fake_repo(tmp_path, adr_rows=rows, ecosystems=("uv",), template="tests"))
    errs = C.dependency_record_errors()
    assert any("pypdf has no evaluation row" in e for e in errs)
    assert any("pyyaml has no license" in e for e in errs)
    assert not any("httpx" in e for e in errs)
    auto = C.dependency_automation_errors()
    assert any("github-actions" in e for e in auto) and any("docker" in e for e in auto)
    assert any("'invariant'" in e for e in auto)


_rspec = importlib.util.spec_from_file_location("readiness_gate", REPO / "scripts" / "readiness_gate.py")
assert _rspec and _rspec.loader
R = importlib.util.module_from_spec(_rspec)
_rspec.loader.exec_module(R)


def test_readiness_register_matches_traceability() -> None:
    trace, reg = R.load()
    assert R.consistency(trace, reg) == []
    v = R.verdict(trace, reg)
    assert not v["administratively_ready"]  # license and release authorization stay blocked
    # REQ-TST-006 was a blocked evaluation until the defect resolution directive §13 (owner-accepted
    # framework, VERIFIED on CI); it must now be closed, and REQ-BUD-004 must stay open
    assert "REQ-TST-006" not in v["blocked_evaluation"] and "REQ-TST-006" not in v["technical_open"]
    assert "REQ-BUD-004" in {e["id"] for e in reg["outstanding"]}


def test_readiness_gate_rejects_omitted_or_stale_entries() -> None:
    import copy

    trace, reg = R.load()
    dropped = copy.deepcopy(reg)
    gone = dropped["outstanding"].pop(0)["id"]
    assert any(gone in e and "missing from register" in e for e in R.consistency(trace, dropped))
    promoted = copy.deepcopy(trace)
    rid = reg["outstanding"][-1]["id"]
    next(r for r in promoted["requirements"] if r["id"] == rid)["status"] = "VERIFIED"
    assert any(rid in e and "still listed" in e for e in R.consistency(promoted, reg))
