"""The Baseline A/B comparison is a labelled simulation with consistent transcript accounting."""

from __future__ import annotations

import importlib.util
import sys

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine
from tests.conftest import CORPUS, REPO

sys.path.insert(0, str(REPO / "benchmarks"))
_spec = importlib.util.spec_from_file_location("baseline", REPO / "benchmarks/run_baseline_comparison.py")
assert _spec and _spec.loader
baseline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(baseline)

OBJ = "How much did Quillon 4.2 reduce peak memory use?"


def test_transcript_cumulative_input_is_sum_of_rounds() -> None:
    tr = baseline.Transcript([baseline.SEARCH_TOOL], "q")
    tr.infer()
    tr.call("web_search", {"query": "q"}, "x" * 300)
    tr.infer()
    s = tr.summary()
    assert s["inference_rounds"] == 2 and s["tool_invocations"] == 1
    assert s["cumulative_input_tokens_est"] == sum(r["est"] for r in tr.rounds)
    assert tr.rounds[1]["est"] > tr.rounds[0]["est"] + 90  # whole history is re-sent


@pytest.mark.anyio
async def test_baselines_on_fixtures() -> None:
    settings = load_settings(REPO / "config", cache__enabled=False)
    async with create_engine(settings, backend="fixture", fixture_dir=CORPUS) as e:
        seq = await baseline.baseline_a(e, OBJ, parallel=False, cap=5000)
    async with create_engine(settings, backend="fixture", fixture_dir=CORPUS) as e:
        par = await baseline.baseline_a(e, OBJ, parallel=True, cap=None)
    async with create_engine(settings, backend="fixture", fixture_dir=CORPUS) as e:
        b = await baseline.baseline_b(e, OBJ)
    assert seq["inference_rounds"] == seq["fetch_attempts"] + 2  # search, one per fetch, answer
    assert par["inference_rounds"] == 3 and b["inference_rounds"] == 2 and b["tool_invocations"] == 1
    assert seq["fetch_attempts"] == par["fetch_attempts"]  # same pages, same limits
    assert "18%" in b["visible_text"] and "18%" in seq["visible_text"]


@pytest.mark.anyio
async def test_report_is_labelled_simulation() -> None:
    rep = await baseline.run("fixture")
    assert rep["kind"].startswith("SIMULATION") and "no model inference" in rep["kind"]
    assert any("actual cost" in x for x in rep["not_measured"])
