"""REG-031: COMPLETE was reported when no passage actually answered the required fact (§12).

The source-discovery benchmark (ADR-0020, ``benchmarks/eval_source_discovery.py``) counted 69
incorrect COMPLETE packets out of 294, on c04, c08, c11-type and h08, h11, h12, c12 topics. A
passage resolved a fact whenever it repeated enough of the fact's words. Question echoes ("Many
readers ask: what is the maximum frame length in LX-2?"), vague secondary pages ("the exact
maximum frame length depends on the device") and coarse dates ("starts in mid-December 2026")
all passed.

Fix (``dre.evidence.coverage``):

- a fact that names a measurable quantity (``QUANTITY_WORDS``) needs a numeric value in the
  passage. Numbers from the fact itself, dates and bare years ("in 2025") do not count;
- the ``date`` and ``day`` slots need a calendar day. ``when`` and ``year`` still accept a month
  or a year;
- the page title and host labels count toward what a passage is *about*. Answer passages on
  primary pages often omit the subject ("Each project has a default quota ..."). At least one
  fact term must still appear in the passage, and the value must come from the passage text;
- "at most N" / "up to N" state a maximum, "at least N" a minimum.

Discovery benchmark, same commit, 384 cases: incorrect COMPLETE fell from 69 to 3. Recall,
first-call answerability, primary inclusion, contradiction retention and citations were
unchanged. The remaining 3 (c04, quick mode) have an under-specified required fact: "first
measurement of orbit decay" does not ask for a person. 16 COMPLETEs on h02 became
BUDGET_EXHAUSTED. They used to resolve only through a question echo, because the real answer
page never says "API" (KNOWN_LIMITATIONS).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dre.config.settings import load_settings
from dre.evidence.coverage import assess, fact_resolved_by, source_context
from dre.orchestration.factory import create_engine

DATASET = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets" / "discovery_v1"


def _topic(tid: str) -> dict:
    lines = (DATASET / "topics.jsonl").read_text(encoding="utf-8").splitlines()
    return next(t for t in map(json.loads, lines) if t["id"] == tid)


# ----------------------------------------------------------------------------- question echoes
@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        (
            "LX-2 maximum frame length",
            "Many readers ask: What is the maximum frame length in LX-2 lighting control? "
            "It comes up again and again.",
        ),
        ("TE-40 rated output", "What is the rated output of a TE-40 tidal turbine explained"),
        (
            "Copperline default API quota",
            "In short, that is our take on what is the default api request quota in copperline.",
        ),
    ],
)
def test_question_echo_does_not_resolve(fact: str, passage: str) -> None:
    assert not fact_resolved_by(fact, passage)


# ------------------------------------------------------------ insufficient secondary sources
@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        (
            "LX-2 maximum frame length",
            "LX-2 lighting control frames are short; the exact maximum frame length depends on the device.",
        ),
        ("TE-40 rated output", "The TE-40 tidal turbine is one of the larger designs in service."),
        (
            "Ferrocore 7 maximum connections",
            "The maximum number of connections in Ferrocore 7 depends on memory; thousands are fine.",
        ),
        (
            "Copperline default API quota",
            "The default API request quota in Copperline is generous; we never hit it.",
        ),
    ],
)
def test_vague_secondary_passage_does_not_resolve(fact: str, passage: str) -> None:
    assert not fact_resolved_by(fact, passage)


# --------------------------------------------------------------- irrelevant numerical matches
@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        # the year belongs to the date, the 2025 to the comet's name
        (
            "comet Marisol-2025 closest approach distance",
            "Comet Marisol-2025 made its closest approach in October 2025.",
        ),
        # the number is the fact's own ("LX-2"), not a value
        ("LX-2 maximum frame length", "The LX-2 maximum frame length is listed in the LX-2 standard."),
        # a bare year is not a quantity
        ("Velmora maximum row size", "Velmora raised the maximum row size in 2019."),
        ("Velmora maximum row size", "The Velmora maximum row size changed on 3 October 2024."),
    ],
)
def test_number_that_is_not_the_value_does_not_resolve(fact: str, passage: str) -> None:
    assert not fact_resolved_by(fact, passage)


@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        ("LX-2 maximum frame length", "The LX-2 maximum frame length is 512 bytes including the checksum."),
        (
            "comet Marisol-2025 closest approach distance",
            "Comet Marisol-2025 closest approach to Earth: a distance of 0.31 AU on 4 October 2025.",
        ),
        ("TE-40 rated output", "A TE-40 class turbine has a rated output of 4.0 MW at 2.5 m/s."),
        # a year-sized number followed by a unit or the fact's own term is a quantity
        ("Arden grid maximum power", "The Arden grid maximum power is 2000 MW."),
        ("Ferrocore 7 maximum connections", "Ferrocore 7 allows a maximum of 2000 connections."),
    ],
)
def test_passage_with_value_resolves(fact: str, passage: str) -> None:
    assert fact_resolved_by(fact, passage)


# ------------------------------------------------------------------ day-precision dates
@pytest.mark.parametrize(
    "passage",
    [
        "The Cardano Rail winter timetable starts in mid-December 2026.",
        "Expect the Cardano Rail winter timetable to start in December 2026.",
        "The winter timetable start date is in 2026.",
    ],
)
def test_coarse_date_does_not_resolve_a_date_fact(passage: str) -> None:
    assert not fact_resolved_by("winter timetable start date", passage)


@pytest.mark.parametrize(
    "passage",
    [
        "The winter timetable starts on 13 December 2026.",
        "The winter timetable start date is December 13, 2026.",
        "Winter timetable start: 2026-12-13.",
    ],
)
def test_day_precision_date_resolves(passage: str) -> None:
    assert fact_resolved_by("winter timetable start date", passage)


def test_when_slot_still_accepts_a_month() -> None:
    assert fact_resolved_by("when winter timetable starts", "The winter timetable starts in December 2026.")


# ------------------------------------------------------------------- absence statements
def test_absence_statement_with_a_number_does_not_resolve() -> None:
    passage = "Quorvex has not published the maximum operating temperature of the Q9 sensor yet."
    assert not fact_resolved_by("Quorvex Q9 maximum operating temperature", passage)
    passage2 = "No figure for the TE-40 rated output has been released; the TE-40 entered service in 2021."
    assert not fact_resolved_by("TE-40 rated output", passage2)


# --------------------------------------------- unsupported resolution through page context
def test_page_title_supplies_the_subject_but_not_the_value() -> None:
    ctx = source_context("Quotas", "https://docs.copperline.example/reference/quotas")
    fact = "Copperline default quota"
    # the subject comes from the host, the value from the passage
    assert fact_resolved_by(fact, "Each project has a default quota of 10,000 requests per day.", ctx)
    assert not fact_resolved_by(fact, "Each project has a default quota of 10,000 requests per day.")
    # the title alone, with no fact term in the passage, resolves nothing
    assert not fact_resolved_by(fact, "Contact support for an increase of 10,000.", ctx)
    # the title names the quantity but the passage has no value
    assert not fact_resolved_by(fact, "Each project has a default quota.", ctx)


def test_hyphenated_host_label_matches_squashed_subject() -> None:
    ctx = source_context("Release notes", "https://www.harbor-db.example/releases/3.2")
    assert fact_resolved_by("HarborDB 3.2 release date", "Version 3.2 was released on 14 March 2025.", ctx)


def test_numeric_bound_phrases_state_a_maximum_or_minimum() -> None:
    ctx = source_context("Ferrocore 7 manual: limits", "https://www.ferrocore.example/manual/v7/limits")
    fact = "Ferrocore 7 maximum connections"
    assert fact_resolved_by(
        fact, "Ferrocore 7 accepts at most 4096 concurrent client connections per node.", ctx
    )
    assert fact_resolved_by(fact, "Ferrocore 7 handles up to 4096 connections.", ctx)
    assert fact_resolved_by("Velmora minimum memory", "Velmora needs at least 8 GB of memory.")
    # a bound phrase without a number is not a bound
    assert not fact_resolved_by(fact, "Ferrocore 7 accepts connections up to the configured limit.", ctx)


# -------------------------------------------------------- conflicting authoritative sources
def test_conflicting_values_both_resolve_so_the_conflict_is_kept() -> None:
    fact = "LX-2 maximum frame length"
    passages = [
        "The LX-2 maximum frame length is 512 bytes including the checksum.",
        "Revision B raised the LX-2 maximum frame length to 1024 bytes.",
    ]
    resolved, unresolved = assess([fact], passages)
    assert resolved == [fact] and unresolved == []
    assert all(fact_resolved_by(fact, p) for p in passages)


# ------------------------------------------------- end to end: no incorrect COMPLETE
@pytest.mark.anyio
@pytest.mark.parametrize(
    "tid",
    [
        "c08-lx2-undiscoverable",  # missing authoritative source: only echoes and vague pages
        "h08-te40-undiscoverable",
        "h12-comet-cited",  # the reachable passage has a date, not a distance
        "c12-rail-cited",  # reachable passages give a month, not a day
    ],
)
async def test_unanswered_topic_is_not_complete(tid: str) -> None:
    topic = _topic(tid)
    settings = load_settings(providers__default="fixture", cache__enabled=False)
    async with create_engine(settings, backend="fixture", fixture_dir=DATASET / "corpus") as eng:
        p = await eng.research(topic["request"])
    assert p.status.value != "COMPLETE"
    assert topic["request"]["required_facts"][0] in p.coverage.unresolved_facts


@pytest.mark.anyio
async def test_answered_topic_stays_complete() -> None:
    topic = _topic("c05-harbor-release")
    settings = load_settings(providers__default="fixture", cache__enabled=False)
    async with create_engine(settings, backend="fixture", fixture_dir=DATASET / "corpus") as eng:
        p = await eng.research(topic["request"])
    assert p.status.value == "COMPLETE"
    assert any("14 March 2025" in e.passage for e in p.evidence)
