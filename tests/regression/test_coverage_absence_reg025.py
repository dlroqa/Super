"""REG-025: a passage saying a value is *not available* must not resolve the fact.

Found by the source-discovery benchmark (ADR-0020): on the unanswerable topics c07 and h07, the
only page said "Quorvex has not published the maximum operating temperature of the Q9 sensor
yet", which matched every term of the required fact, so the packet was COMPLETE for a question
with no answer.
"""

from __future__ import annotations

import pytest

from dre.evidence.coverage import assess, fact_resolved_by, without_absence_statements


@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        (
            "Quorvex Q9 maximum operating temperature",
            "Quorvex has not published the maximum operating temperature of the Q9 sensor yet.",
        ),
        (
            "Halcyon H3 battery capacity",
            "Halcyon has not announced the battery capacity of the H3 drone; rumours vary widely.",
        ),
        ("Nimbus 7 launch price", "The Nimbus 7 launch price remains undisclosed."),
        ("Nimbus 7 launch date", "Nimbus 7 launch date: to be announced."),
        ("Nimbus 7 launch date", "No official date has been announced for the Nimbus 7 launch in 2026."),
        ("Orion X weight", "Orion X weight is not yet known."),
        ("Orion X weight", "The vendor did not disclose the Orion X weight."),
        ("Orion X weight", "Orion X weight: TBD."),
    ],
)
def test_absence_statements_do_not_resolve(fact: str, passage: str) -> None:
    assert not fact_resolved_by(fact, passage)


@pytest.mark.parametrize(
    ("fact", "passage"),
    [
        ("Quillon 4.2 release date", "Quillon 4.2 was released on 3 June 2025."),
        ("v1 format support", "Release 4.2 does not support the v1 on-disk format."),  # negation is an answer
        (
            "Halcyon H3 battery capacity",
            "Halcyon has not announced pricing. The H3 drone battery capacity is 5200 mAh.",
        ),
        (
            "Quillon 4.2 memory reduction",
            "Quillon 4.2 reduces peak memory use by 18% compared with 4.1. Pricing is TBA.",
        ),
        ("Kestrel creator", "The creator of Kestrel is Ines Varga."),
    ],
)
def test_real_answers_still_resolve(fact: str, passage: str) -> None:
    assert fact_resolved_by(fact, passage)


def test_the_value_must_come_from_a_non_absence_sentence() -> None:
    passage = (
        "The Quorvex Q9 sensor ships in 2026. Quorvex has not published the maximum operating temperature."
    )
    assert not fact_resolved_by("Quorvex Q9 maximum operating temperature", passage)
    assert without_absence_statements(passage) == "The Quorvex Q9 sensor ships in 2026."


def test_assess_reports_unresolved() -> None:
    resolved, unresolved = assess(
        ["Quorvex Q9 maximum operating temperature"],
        ["Quorvex has not published the maximum operating temperature of the Q9 sensor yet."],
    )
    assert resolved == [] and unresolved == ["Quorvex Q9 maximum operating temperature"]
