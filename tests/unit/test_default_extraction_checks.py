"""eval_default_extraction checks: an isolated parse that returns a result just above the CPU
allowance in *wall* time is NOT EXERCISED, not a failed kill (benchmarks 48201575930); each
isolated mode must still show a real CPU-limit kill."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _checks():
    spec = importlib.util.spec_from_file_location("edx", REPO / "benchmarks/eval_default_extraction.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.checks


def _row(mode: str, kind: str, outcome: str, s: float) -> dict:
    return {
        "mode": mode,
        "kind": kind,
        "available": True,
        "outcome": outcome,
        "returned_s": s,
        "background_cpu_s": 0.0,
        "benign_after_drain": "result",
        "live_workers_after_close": 0,
    }


def test_result_slightly_over_in_wall_time_is_not_exercised() -> None:
    out = _checks()([_row("process", "p", "cpu_limit", 2.02), _row("process", "links", "result", 2.032)])
    c = {x["check"]: x for x in out}
    assert c["process/links: hostile page stopped by the CPU limit"]["ok"]
    assert c["process/links: hostile page stopped by the CPU limit"]["value"].startswith("NOT EXERCISED")
    assert c["process: CPU-limit kill exercised by at least one hostile page"]["ok"]


def test_mode_without_any_real_kill_still_fails() -> None:
    out = _checks()([_row("strict", "p", "result", 1.9), _row("strict", "links", "result", 2.03)])
    c = {x["check"]: x for x in out}
    assert not c["strict: CPU-limit kill exercised by at least one hostile page"]["ok"]


def test_late_result_beyond_wall_bound_fails() -> None:
    out = _checks()([_row("process", "p", "result", 3.5)])
    c = {x["check"]: x for x in out}
    assert not c["process/p: hostile page stopped by the CPU limit"]["ok"]


def test_module_loads_without_posix_resource(monkeypatch) -> None:
    """Regression (ci 48204108219 / 48204097123, windows-2025): the module imported the POSIX-only
    ``resource`` at top level, so these decision-helper tests failed to load on Windows. The
    helpers must load without it; only the measured run refuses, explicitly."""
    import builtins

    import pytest

    real_import = builtins.__import__

    def no_resource(name, *a, **k):
        if name == "resource":
            raise ImportError("simulated non-POSIX platform")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_resource)
    spec = importlib.util.spec_from_file_location("edx_nores", REPO / "benchmarks/eval_default_extraction.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.resource is None
    assert callable(m.checks)
    with pytest.raises(SystemExit, match="POSIX"):
        m._rss_mb("self")
