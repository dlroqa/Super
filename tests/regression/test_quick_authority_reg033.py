"""REG-033: an off-subject documentation page took quick mode's discovery slot (V05 §10).

Found by checking why quick mode with authoritative discovery (S3) gained nothing on the
held-out discovery topics. On h04 ("How fast is the Brightwater aquifer level falling?") the
candidates included ``meridian-maps.example/docs/tiles``, a page about map tiles. Its ``/docs/``
path set the document-type cue, so:

- quick mode saw "an authoritative candidate in sight" and did not hold back its last fetch
  slot for a cited source;
- the reserve rule then spent that slot on the off-subject page (which timed out);
- the institute report that both fetched pages cite was never fetched.

Fix: a document-type cue counts only when the candidate's URL, title or snippet names the
objective's subject, in squashed form or as its acronym as a whole token. Without a subject in
the objective, nothing changes.

Discovery benchmark, local, 384 cases: quick S3 and S1+S3 held-out primary inclusion went from
+0 to +9.1 pp (h04). Every other case is unchanged. Fetch and search budgets are unchanged,
incorrect COMPLETE is unchanged (3), and contradiction retention and citations are unchanged.
Authoritative discovery remains off by default.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine
from dre.ranking.relevance import about_subject, phrase_acronyms, subject_names

DATASET = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets" / "discovery_v1"


def _topic(tid: str) -> dict:
    lines = (DATASET / "topics.jsonl").read_text(encoding="utf-8").splitlines()
    return next(t for t in map(json.loads, lines) if t["id"] == tid)


def test_about_subject_squashed_names_and_acronym_tokens() -> None:
    obj = "What does status code 471 mean in the Krell Messaging Protocol?"
    subjects, acr = subject_names(obj), phrase_acronyms(obj)
    assert about_subject(
        "https://www.openmsg-council.example/specs/kmp-1-1 KMP 1.1 Specification", subjects, acr
    )
    assert about_subject("https://krell-messaging-protocol.example/docs", subjects, acr)
    # an acronym inside another word is not the subject
    assert not about_subject("https://www.okmpx.example/docs/kmpx-guide", subjects, acr)
    assert not about_subject("https://www.meridian-maps.example/docs/tiles Tiles", subjects, acr)
    # no subject in the objective: nothing to compare, everything counts
    assert about_subject("https://anything.example/docs", subject_names("what is the boiling point?"))


def test_off_subject_docs_page_is_not_a_cue_candidate() -> None:
    obj = "How fast is the Brightwater aquifer level falling?"
    assert not about_subject(
        "https://www.meridian-maps.example/docs/tiles Tiles Map tile sizes.",
        subject_names(obj),
        phrase_acronyms(obj),
    )
    assert about_subject(
        "https://www.brightwater-institute.example/reports/aquifer-2024 Brightwater Institute report",
        subject_names(obj),
        phrase_acronyms(obj),
    )


async def _research(tid: str, discovery: bool) -> tuple[object, dict[str, int], list[str]]:
    topic = _topic(tid)
    settings = load_settings(
        providers__default="fixture", cache__enabled=False, ranking__authoritative_discovery=discovery
    )
    diag: dict[str, int] = {}
    async with create_engine(settings, backend="fixture", fixture_dir=DATASET / "corpus") as eng:
        p = await eng.research({**topic["request"], "mode": "quick"}, diagnostics=diag)
        fetched = list(eng.fetcher.fetched)
    return p, diag, fetched


@pytest.mark.anyio
async def test_quick_discovery_slot_reaches_the_cited_primary() -> None:
    p, diag, fetched = await _research("h04-aquifer-cited", discovery=True)
    primary = _topic("h04-aquifer-cited")["primary"][0]
    assert diag.get("discovery_slot_held") == 1
    assert not any("meridian-maps" in u for u in fetched)
    assert primary in {s.url for s in p.sources}  # type: ignore[attr-defined]
    assert len(fetched) <= 3  # the quick fetch budget, unchanged


@pytest.mark.anyio
async def test_acronym_named_specification_still_qualifies() -> None:
    p, _diag, _fetched = await _research("c01-kmp-471", discovery=True)
    assert _topic("c01-kmp-471")["primary"][0] in {s.url for s in p.sources}  # type: ignore[attr-defined]


@pytest.mark.anyio
async def test_cue_trap_and_default_mode_unchanged() -> None:
    # c09: a third-party "/docs/" page about the subject is still a cue candidate, but the
    # subject's own domain keeps priority (REG-024 tiers)
    p, _d, _f = await _research("c09-cue-trap", discovery=True)
    assert _topic("c09-cue-trap")["primary"][0] in {s.url for s in p.sources}  # type: ignore[attr-defined]
    # without authoritative discovery (the default) no cue is computed at all
    _p, diag, _f = await _research("h04-aquifer-cited", discovery=False)
    assert "discovery_slot_held" not in diag and "cited_candidates_added" not in diag
