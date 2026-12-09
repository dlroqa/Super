"""The realworld attribution probe must await the engine's evidence stage (final consolidation §13).

``ResearchEngine._extract_evidence`` became a coroutine with ADR-0034 (PR #38). The probe in
``benchmarks/attribute_realworld.py`` still wrapped it as a plain function, so the coroutine was
created and never awaited ("RuntimeWarning: coroutine ... was never awaited" in the CI benchmark
logs). Evidence extraction did not run in that diagnostic. The scored realworld figures come from
``eval_realworld.py`` and were not affected.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_probe_matches_the_engine_stage_kind() -> None:
    sys.path.insert(0, str(REPO / "benchmarks"))
    try:
        import attribute_realworld as attr
    finally:
        sys.path.remove(str(REPO / "benchmarks"))
    from dre.orchestration import engine as engine_mod

    E = engine_mod.ResearchEngine
    try:
        assert inspect.iscoroutinefunction(attr._orig_extract)
        assert inspect.iscoroutinefunction(attr._extract)
        assert E._extract_evidence is attr._extract  # the probe is installed
    finally:  # importing the script installs its probes; leave the engine as other tests expect
        E._extract_evidence = attr._orig_extract  # type: ignore[method-assign]
        E._bounded = attr._orig_bounded  # type: ignore[method-assign]
        E._attempt_fetch = attr._orig_attempt  # type: ignore[method-assign]
