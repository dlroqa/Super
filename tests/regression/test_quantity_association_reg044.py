"""REG-044: a flow quantity was resolved by no value, or by another quantity's value.

``realworld_v1`` q28 (held-out, inspected after REG-043 let the EIA PDF be read, so it is now a
regression case): "U.S. crude oil production 2027 forecast" was COMPLETE from

- "Forecast record-high U.S. crude oil production in 2027 ..." (no value: "production" was not a
  measurable quantity, so no number was required), and
- "... crude oil inventories will increase in 2027, from 416 million barrels ..." (the number
  belongs to inventories).

Flow quantities (production, inventories, demand, supply, exports, imports, sales, revenue,
consumption, output) now need a number, in a sentence that does not name a different one instead.
"""

from __future__ import annotations

from dre.evidence.coverage import fact_resolved_by

FACT = "U.S. crude oil production 2027 forecast"
CTX = "Short-Term Energy Outlook"


def test_named_without_a_value_does_not_resolve() -> None:
    text = (
        "Forecast record-high U.S. crude oil production in 2027 also drives inventory builds. "
        "We forecast U.S."
    )
    assert not fact_resolved_by(FACT, text, CTX)


def test_another_quantitys_value_does_not_resolve() -> None:
    text = (
        "2026. We forecast U.S. crude oil inventories will increase in 2027, "
        "from 416 million barrels at the end of"
    )
    assert not fact_resolved_by(FACT, text, CTX)


def test_the_quantitys_own_value_resolves() -> None:
    assert fact_resolved_by(
        FACT, "We forecast U.S. crude oil production will average 14.3 million b/d in 2027.", CTX
    )
    # a table row: the quantity and its values in one line
    assert fact_resolved_by(
        FACT, "U.S. crude oil production (million barrels per day) 13.6 13.8 14.3 forecast 2027", CTX
    )
    # a sentence naming both the fact's quantity and another keeps the value
    assert fact_resolved_by(
        FACT, "We forecast U.S. crude oil production of 14.3 million b/d in 2027, above demand growth.", CTX
    )


def test_modifiers_never_disqualify_a_value() -> None:
    # REG-031 bound phrases and modifiers stay values
    assert fact_resolved_by(
        "Ferrocore 7 maximum connections", "Ferrocore 7 accepts at most 4096 connections."
    )
    assert fact_resolved_by("Velmora minimum memory", "Velmora needs at least 8 GB of memory.")
