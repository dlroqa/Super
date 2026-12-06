"""Engine with process-isolated extraction (ADR-0021, V04 §21, §28).

The isolated HTML path must produce the same packets as the in-process thread path on the
fixture benchmark, cache separately, and turn isolation failures into explicit limitations.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dre.config.settings import load_settings
from dre.isolation.pool import IsolationError
from dre.orchestration.factory import create_engine
from tests.conftest import CORPUS, comparable

REPO = Path(__file__).resolve().parents[2]
CASES = [json.loads(x) for x in (REPO / "benchmarks/datasets/fixture_v1.jsonl").read_text().splitlines() if x]


def _engine(mode: str):
    s = load_settings(providers__default="fixture", cache__enabled=False, defaults__isolation={"mode": mode})
    return create_engine(s, backend="fixture", fixture_dir=CORPUS)


@pytest.mark.anyio
async def test_isolated_packets_equal_thread_packets_on_fixture_benchmark() -> None:
    async with _engine("off") as a, _engine("process") as b:
        assert a.pool is None and b.pool is not None
        for case in CASES:
            pa = await a.research(case["request"])
            pb = await b.research(case["request"])
            ca, cb = comparable(pa), comparable(pb)
            assert ca == cb, case["id"]
        assert b.pool.stats["ok"] > 0 and b.pool.stats["started"] >= 1


@pytest.mark.anyio
async def test_isolation_failure_is_explicit_and_negatively_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    async with _engine("process") as eng:
        assert eng.pool is not None

        async def boom(*_a: object, **_k: object) -> None:
            raise IsolationError("cpu_limit")

        monkeypatch.setattr(eng.pool, "run", boom)
        diag: dict[str, int] = {}
        p = await eng.research(
            {"objective": "When was Quillon 4.2 released?", "mode": "quick"}, diagnostics=diag
        )
        assert any("could not be extracted in isolation (cpu limit)" in x for x in p.limitations)
        assert diag.get("extraction_failed_cpu_limit", 0) >= 1
        assert p.status.value != "COMPLETE" or all(e.snippet_only for e in p.evidence)


@pytest.mark.anyio
async def test_isolation_unavailable_is_not_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    async with _engine("process") as eng:
        assert eng.pool is not None

        async def busy(*_a: object, **_k: object) -> None:
            raise IsolationError("queue_timeout")

        monkeypatch.setattr(eng.pool, "run", busy)
        p = await eng.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"})
        assert any("Isolated extraction unavailable (queue_timeout)" in x for x in p.limitations)
        monkeypatch.undo()
        p2 = await eng.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"})
        assert any(not e.snippet_only for e in p2.evidence)  # nothing negative was cached


def test_document_cache_key_depends_on_isolation_mode() -> None:
    a, b = _engine("off"), _engine("process")
    assert a._doc_version != b._doc_version and a._doc_version == a.settings.defaults.pipeline_version
