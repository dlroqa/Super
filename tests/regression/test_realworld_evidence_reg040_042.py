"""REG-040 – REG-042 and REG-044: evidence defects found on real documents (corrective §5–§7).

Attribution on ``realworld_v1`` (``benchmarks/attribute_realworld.py``), calibration cases only:

- REG-040 (segmentation): list items were taken for headings and dropped under ``min_chars``.
  PEP 719's "- 3.13.0 final: Monday, 2024-10-07" (34 characters) never became a passage (q24, q25).
- REG-041 (association; incorrect COMPLETE): a required fact was resolved by
  - a different release: "3.13.0 candidate 1: Thursday, 2024-08-01" for "Python 3.13.0 release
    date" (q24, q25);
  - a spreadsheet cell reference read as money: "=Dates!$G$2" for a price slot (q27);
  - a comparison: "a trace-id that is shorter than 16 bytes" for "trace-id size in bytes" (q17).
- REG-042 (analysis truncation): the 200,000-character analysis cap kept only the document's
  start, so RFC 9110's definitions of 413 and 422 (offsets ~360k) were never analysed (q03, q04).

- REG-044 (association; incorrect COMPLETE): see its test.

Each test below fails without its fix.
"""

from __future__ import annotations

from dre.evidence.coverage import assess, fact_resolved_by
from dre.evidence.extraction import Passage, segment
from dre.orchestration.engine import select_for_analysis

SCHEDULE = """Python 3.13 Release Schedule
Actual:
- 3.13 development begins: Monday, 2023-05-22
- 3.13.0 candidate 1: Thursday, 2024-08-01
- 3.13.0 candidate 2: Friday, 2024-09-06
- 3.13.0 final: Monday, 2024-10-07
Bugfix releases
- 3.13.1: Tuesday, 2024-12-03
Navigation
- Home
- About"""
CTX = "PEP 719 – Python 3.13 Release Schedule peps python"


def test_reg040_short_list_items_with_values_are_passages() -> None:
    texts = [p.text for p in segment(SCHEDULE, min_chars=40, max_chars=1200)]
    assert "- 3.13.0 final: Monday, 2024-10-07" in texts
    assert "- 3.13.1: Tuesday, 2024-12-03" in texts
    # a list item is a record of its own, never merged into a neighbour as a "heading"
    assert not any("candidate 2" in t and "final" in t for t in texts)
    # navigation items carry no value and stay out
    assert not any(t in ("- Home", "- About") for t in texts)


def test_reg040_paragraph_segmentation_unchanged() -> None:
    para = "Quillon 4.2 was released on 3 June 2025 and reduced peak memory use by 18 percent overall."
    assert [p.text for p in segment(f"Release notes\n{para}", min_chars=40, max_chars=1200)] == [
        f"Release notes\n{para}"
    ]


def test_reg041_prerelease_is_a_different_release() -> None:
    fact = "Python 3.13.0 release date"
    assert not fact_resolved_by(fact, "- 3.13.0 candidate 1: Thursday, 2024-08-01", CTX)
    assert not fact_resolved_by(fact, "- 3.13.0 beta 2: Wednesday, 2024-06-05", CTX)
    assert fact_resolved_by(fact, "- 3.13.0 final: Monday, 2024-10-07", CTX)
    # a version at the very end of a passage (no following word) is not a pre-release; this
    # crashed the request before (discovery_v1 h05 in the benchmark run)
    assert fact_resolved_by("Solvane 2.4 release date", "Released on 2025-03-14: Solvane 2.4", "Solvane")
    # asked for the pre-release itself: it answers
    assert fact_resolved_by(
        "Python 3.13.0 candidate 1 release date", "- 3.13.0 candidate 1: Thursday, 2024-08-01", CTX
    )
    # only the pre-release lines in the evidence: the fact stays unresolved (q24 was COMPLETE)
    passages = ["- 3.13.0 candidate 1: Thursday, 2024-08-01", "- 3.13.0 candidate 2: Friday, 2024-09-06"]
    assert assess([fact], passages, [CTX, CTX]) == ([], [fact])


def test_reg041_cell_reference_is_not_money() -> None:
    fact = "Brent crude oil price 2026 forecast"
    notes = "B45 Brent crude 2026 forecast EIA completed (cached result of =Dates!$G$2; not recalculated)"
    assert not fact_resolved_by(fact, notes, "Short-Term Energy Outlook")
    assert fact_resolved_by(fact, "We forecast the Brent crude oil price will average $97 in 2026", "STEO")


def test_reg041_comparison_does_not_state_the_size() -> None:
    fact = "trace-id size in bytes"
    shorter = "There are tracing systems which use a trace-id that is shorter than 16 bytes,"
    assert not fact_resolved_by(fact, shorter, "Trace Context w3")
    assert fact_resolved_by(fact, "The trace-id is 16 bytes in size.", "Trace Context w3")
    # REG-031 bounds still state a maximum or minimum
    # REG-031 bounds still state a maximum; "more than N" is still a value (not a comparative)
    assert fact_resolved_by(
        "Ferrocore 7 maximum connections", "Ferrocore 7 accepts at most 4096 connections."
    )
    assert fact_resolved_by("Quarnet user count", "Quarnet has more than 400 million users.")


def _doc(n_filler: int) -> list[Passage]:
    out = [
        Passage(f"Introduction paragraph {i} about HTTP semantics and status codes in general.", i)
        for i in range(n_filler)
    ]
    out.append(Passage("15.5.21. 422 Unprocessable Content The 422 status code indicates ...", n_filler))
    out += [
        Passage(f"Trailing paragraph {i} about HTTP caching and status codes too.", n_filler + 1 + i)
        for i in range(n_filler)
    ]
    return out


def test_reg042_late_relevant_passage_is_analysed_within_the_same_cap() -> None:
    ps = _doc(2000)
    limit = 40_000  # far less than the document
    keep = select_for_analysis(ps, ["reason", "phrase", "http", "status", "code", "422"], limit)
    assert sum(len(p.text) for p in keep) <= limit
    assert any("422 Unprocessable" in p.text for p in keep)
    assert [p.order for p in keep] == sorted(p.order for p in keep)  # document order
    assert keep[0].order == 0  # the start of the document is still analysed


def test_reg042_without_matching_terms_the_prefix_is_kept() -> None:
    ps = _doc(2000)
    keep = select_for_analysis(ps, ["zzz"], 40_000)
    orders = [p.order for p in keep]
    assert orders == list(range(len(orders)))  # exactly the leading run, as before REG-042


def test_reg044_value_of_another_flow_quantity_does_not_resolve() -> None:
    """REG-044 (realworld_v1 q28, held-out; inspected after REG-043 exposed it, now a regression
    case): a production forecast was resolved by a passage without a value, and by inventories'."""
    fact = "U.S. crude oil production 2027 forecast"
    ctx = "Short-Term Energy Outlook"
    no_value = "Forecast record-high U.S. crude oil production in 2027 also drives inventory builds."
    other = "We forecast U.S. crude oil inventories will increase in 2027, from 416 million barrels."
    assert not fact_resolved_by(fact, no_value, ctx)
    assert not fact_resolved_by(fact, other, ctx)
    assert fact_resolved_by(
        fact, "We forecast U.S. crude oil production will average 14.3 million b/d in 2027.", ctx
    )
    # a table row names its quantity and carries the values
    assert fact_resolved_by(fact, "U.S. crude oil production (million b/d) 13.6 13.8 14.3 forecast 2027", ctx)
    # modifiers never disqualify: "maximum" in the value's sentence is not a competing quantity
    assert fact_resolved_by(
        "Ferrocore 7 maximum connections", "Ferrocore 7 accepts at most 4096 connections."
    )
