"""Adaptive evidence sizing end to end on the fixture benchmark cases (ADR-0012).

Sizing may only remove weakly relevant passages: on every calibration case the expected answer
must still be present and the status must be the same as with sizing off, while the result
is not larger.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine
from tests.conftest import CORPUS, REPO

CASES = [
    json.loads(x)
    for x in (REPO / "benchmarks/datasets/fixture_v1.jsonl").read_text().splitlines()
    if x.strip()
]


async def research(request: dict[str, Any], enabled: bool) -> Any:
    base = load_settings(REPO / "config").defaults.adaptive_sizing.model_dump()
    s = load_settings(
        REPO / "config", cache__enabled=False, defaults__adaptive_sizing={**base, "enabled": enabled}
    )
    async with create_engine(s, backend="fixture", fixture_dir=CORPUS) as e:
        return await e.research(request)


@pytest.mark.anyio
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
async def test_sizing_keeps_answers_and_status(case: dict[str, Any]) -> None:
    off = await research(case["request"], enabled=False)
    on = await research(case["request"], enabled=True)
    passages = " ".join(e.passage for e in on.evidence)
    for expected in case.get("expected", []):
        assert expected in passages
    assert on.status is off.status
    assert on.metrics.evidence_tokens <= off.metrics.evidence_tokens
    on_sources = {s.url for s in on.sources}
    assert on_sources <= {s.url for s in off.sources}


@pytest.mark.anyio
async def test_sizing_shrinks_a_simple_question_and_discloses_it() -> None:
    req = {"objective": "When was Quillon 4.2 released?", "mode": "standard"}
    off = await research(req, enabled=False)
    on = await research(req, enabled=True)
    assert on.metrics.evidence_tokens < off.metrics.evidence_tokens
    assert len(on.evidence) < len(off.evidence)
    assert "3 June 2025" in " ".join(e.passage for e in on.evidence)
    assert any("adaptive sizing" in x for x in on.limitations)
    assert not any("adaptive sizing" in x for x in off.limitations)
