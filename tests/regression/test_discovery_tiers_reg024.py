"""REG-024: a hinted or cue-flagged secondary page displaced the subject's own source.

Found while building the ADR-0020 experiment (calibration topics c02, c03, c05 and c09 of
`discovery_v1`). A wrong domain hint marked a secondary page "authoritative". It then took the
one reserved fetch slot, or its passage was promoted over the subject-domain passage that
ADR-0013 promotes, and adaptive sizing dropped the primary. Primary inclusion in the quick
calibration set fell from 0.45 to 0.09. Fix: eligibility is tiered. The subject-domain rule
always comes first; hints, cues and citations count only when no subject-domain candidate
exists.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine
from dre.ranking.scoring import Candidate, select_sources
from dre.retrieval.hints import SourceHints

DATASET = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets" / "discovery_v1"


def _c(url: str, score: float, **flags: bool) -> Candidate:
    c = Candidate(url, url, "", "", "fixture", 1, datetime(2025, 1, 1, tzinfo=UTC))
    c.score = score
    for k, v in flags.items():
        setattr(c, k, v)
    return c


def test_hinted_candidate_does_not_take_the_primary_slot() -> None:
    ranked = [
        _c("https://blog-a.example/x", 0.9, hinted=True),
        _c("https://blog-b.example/y", 0.8),
        _c("https://docs.subject.example/limits", 0.2, primary=True),
    ]
    chosen = select_sources(ranked, limit=2, per_domain=2, reserve_primary=True)
    assert [c.canonical_url for c in chosen] == [
        "https://blog-a.example/x",
        "https://docs.subject.example/limits",
    ]


def test_hint_or_cue_eligible_when_no_subject_domain_exists() -> None:
    ranked = [
        _c("https://blog-a.example/x", 0.9),
        _c("https://blog-b.example/y", 0.8),
        _c("https://standards-body.example/spec", 0.2, cue=True),
    ]
    chosen = select_sources(ranked, limit=2, per_domain=2, reserve_primary=True)
    assert chosen[-1].canonical_url == "https://standards-body.example/spec"


@pytest.mark.anyio
@pytest.mark.parametrize("tid", ["c02-velmora-row", "c03-nordland-pop", "c05-harbor-release"])
async def test_wrong_domain_hint_keeps_primary_in_packet(tid: str) -> None:
    topic = next(
        t
        for t in map(json.loads, (DATASET / "topics.jsonl").read_text(encoding="utf-8").splitlines())
        if t["id"] == tid
    )
    settings = load_settings(providers__default="fixture", cache__enabled=False)
    for hints in (None, SourceHints(domains=tuple(topic["hints"]["wrong_domain"]))):
        async with create_engine(settings, backend="fixture", fixture_dir=DATASET / "corpus") as eng:
            p = await eng.research(topic["request"], experimental_hints=hints)
        ids = {s.id: s.url for s in p.sources}
        assert topic["primary"][0] in {ids[e.source_id] for e in p.evidence}, hints
