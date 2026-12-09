"""eval850_v1 suite integrity (mandatory closure §5): fails on duplicate cases, missing labels,
allocation drift, crowded scenario signatures or a corpus that no longer matches its manifest."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load():
    for p in (REPO / "benchmarks", REPO / "benchmarks/datasets/eval850_v1"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location("eval_850", REPO / "benchmarks/eval_850.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_suite_integrity() -> None:
    ev = _load()
    rep = ev.check(ev.load_cases())
    assert rep["problems"] == []
    assert rep["total_with_existing"] == 850
    assert rep["max_cases_per_signature"] <= ev.MAX_PER_SIGNATURE


def test_check_detects_duplicate_objective() -> None:
    ev = _load()
    cases = ev.load_cases()
    clone = dict(cases[1])
    clone["request"] = dict(cases[0]["request"])
    rep = ev.check([cases[0], clone, *cases[2:]])
    assert any("duplicate objective" in p for p in rep["problems"])
    assert any("differs from what build.py generates" in p for p in rep["problems"])
