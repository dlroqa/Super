"""Host-pilot harness wiring for the V04 §31 Bc vs Bcs comparison (no inference is run)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine

REPO = Path(__file__).resolve().parents[2]


def _harness() -> Any:
    spec = importlib.util.spec_from_file_location(
        "run_host_pilot", REPO / "benchmarks/host_pilot/run_host_pilot.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["run_host_pilot"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_bcs_differs_from_bc_only_in_authoritative_discovery(tmp_path: Path) -> None:
    h = _harness()
    cfg = h.discovery_config(tmp_path / "config")
    corpus = "benchmarks/datasets/discovery_v1/corpus"
    bc = h.mcp_config("Bc", "fixture", None, corpus_dir=corpus)["mcpServers"]["research"]
    bcs = h.mcp_config("Bcs", "fixture", None, corpus_dir=corpus, config_dir=str(cfg))["mcpServers"][
        "research"
    ]
    assert bc["args"] == bcs["args"] and str(REPO / corpus) in bcs["args"]
    assert {k: v for k, v in bcs["env"].items() if k != "DRE_CONFIG_DIR"} == bc["env"]
    assert bcs["env"]["DRE_REPRESENTATION"] == "compact" and bcs["env"]["DRE_CONFIG_DIR"] == str(cfg)
    assert h.allowed("Bcs") == h.allowed("Bc") == "mcp__research__dre_web_research"
    base, on = load_settings(REPO / "config"), load_settings(cfg)
    assert not base.ranking.authoritative_discovery and on.ranking.authoritative_discovery
    assert base.model_dump(exclude={"ranking", "config_dir"}) == on.model_dump(
        exclude={"ranking", "config_dir"}
    )
    with pytest.raises(ValueError, match="config_dir"):
        h.mcp_config("Bcs", "fixture", None)


def test_discovery_objectives_are_matched_discovery_v1_topics() -> None:
    spec = json.loads((REPO / "benchmarks/host_pilot/objectives.json").read_text(encoding="utf-8"))
    topics = {
        json.loads(x)["request"]["objective"]: json.loads(x)
        for x in (REPO / "benchmarks/datasets/discovery_v1/topics.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    }
    assert len(spec["discovery"]) == 3
    for item in spec["discovery"]:
        t = topics[item["objective"]]
        assert t["partition"] == "heldout"
        assert [f"https://{s}" for s in item["sources"]] == t["primary"]


@pytest.mark.anyio
async def test_bcs_config_reaches_the_cited_primary_where_bc_does_not(tmp_path: Path) -> None:
    h = _harness()
    cfg = h.discovery_config(tmp_path / "config")
    corpus = REPO / "benchmarks/datasets/discovery_v1/corpus"
    req = {"objective": "How fast is the Brightwater aquifer level falling?", "mode": "standard"}
    primary = "https://www.brightwater-institute.example/reports/aquifer-2024"
    urls = {}
    for name, s in (("Bc", load_settings(REPO / "config")), ("Bcs", load_settings(cfg))):
        s = s.model_copy(update={"cache": s.cache.model_copy(update={"enabled": False})})
        async with create_engine(s, backend="fixture", fixture_dir=corpus) as eng:
            p = await eng.research(req)
        urls[name] = {src.url for src in p.sources}
    assert primary not in urls["Bc"] and primary in urls["Bcs"]
