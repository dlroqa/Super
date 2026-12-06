"""Documentation regression checks (scripts/check_docs.py)."""

from __future__ import annotations

import importlib.util

from tests.conftest import REPO

_spec = importlib.util.spec_from_file_location("check_docs", REPO / "scripts/check_docs.py")
assert _spec and _spec.loader
check_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_docs)


def test_stale_live_claim_flagged_once_live_run_recorded() -> None:
    text = {"README.md": "Live operation has\n**not yet been verified in CI**."}
    assert check_docs.stale_claims(text, {}) == []
    errs = check_docs.stale_claims(text, {"live-integration": "https://example/runs/1"})
    assert len(errs) == 1 and "README.md" in errs[0]


def test_stale_benchmark_claim_flagged_once_benchmark_run_recorded() -> None:
    text = {"README.md": "do not expose publicly; benchmarks cover fixtures only."}
    assert check_docs.stale_claims(text, {"benchmarks": "run"})
    ok = {"README.md": "benchmarks: fixture and live suites"}
    assert not check_docs.stale_claims(ok, {"benchmarks": "run"})


def test_repository_docs_have_no_stale_claims() -> None:
    import yaml

    runs = yaml.safe_load((REPO / "docs/specifications/traceability.yaml").read_text())["ci_runs"]
    texts = {n: (REPO / n).read_text() for n in check_docs.STALE_SCOPE if (REPO / n).exists()}
    assert check_docs.stale_claims(texts, runs) == []
