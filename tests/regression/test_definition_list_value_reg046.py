"""REG-046: a definition-list value must stay with its term.

Found on the eval850_v1 calibration case ``e850-cont-058`` (final consolidation directive §11;
the investigation and the correction use calibration and regression data only). The objective
"What is the rated power draw of Toremora?" had two sources:

- the product's own page, with ``<dl><dt>Rated power draw</dt><dd>30.2 W</dd></dl>``;
- an older blog post: "In our tests the rated power draw of Toremora was 53.5 W."

The packet was COMPLETE with only the blog's 53.5 W, so the contradiction was lost and the
expected current value was absent. Mechanism, stage by stage:

1. **Extraction:** Trafilatura renders the definition list as ``- Rated power draw`` followed by
   the value on an indented continuation line, ``  30.2 W``.
2. **Line normalization** stripped the indentation, so the value became a line of its own.
3. **Segmentation:** the term was dropped as a short list item without a digit (REG-040 keeps
   short items only when they carry a value), and the value, short and unpunctuated, was taken
   for a heading and attached to the next, unrelated paragraph.
4. **Selection:** the page's value passage now read "30.2 W / This supplementary operator note
   ...". It scored below a different product's single-line item ("- Rated power draw: 34.4 W")
   and adaptive sizing omitted it as adding nothing new.
5. **Coverage:** the blog sentence legitimately resolved the fact, so the status was COMPLETE.

Not the cause: the expected label (the case is unambiguous), conflicting-value preservation in
dedup, or ranking weights. The correction is in steps 2 and 3. Normalization marks a list
item's continuation line, and the segmenter keeps the item and its continuation as one record:
term and value, verbatim lines. A record is kept with or without a digit, because a name value
(``Created by / Ines Barrowe``) is the same structure. Only whitespace changes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from dre.evidence.extraction import RECORD_CONTINUATION, _extract_sync, normalize_lines, segment

REPO = Path(__file__).resolve().parents[2]
DL_HTML = (
    "<!doctype html><html><head><title>Toremora limits</title></head><body><article>"
    "<h1>Toremora limits</h1><p>This general deployment note introduces how the Toremora "
    "component relates to the editorial procedure and its review.</p><h2>Toremora overview</h2>"
    "<dl><dt>Rated power draw</dt><dd>30.2 W</dd></dl><p>This supplementary operator note "
    "clarifies how the Toremora workload relates to the general inventory and its registry.</p>"
    "</article></body></html>"
)


def test_extractor_renders_dd_as_indented_continuation() -> None:
    """Pins the input shape the correction depends on (Trafilatura's text output)."""
    text, _title, _ = _extract_sync(DL_HTML, "https://docs.toremora.example/limits", 50_000)
    assert "- Rated power draw\n  30.2 W" in text


def test_definition_value_stays_with_its_term() -> None:
    text, _title, _ = _extract_sync(DL_HTML, "https://docs.toremora.example/limits", 50_000)
    passages = [p.text for p in segment(normalize_lines(text), min_chars=40, max_chars=900, records=True)]
    assert "- Rated power draw\n30.2 W" in passages
    # the value is no longer glued to the unrelated paragraph that follows the list
    assert not any(p.startswith("30.2 W") for p in passages)


M = RECORD_CONTINUATION


@pytest.mark.parametrize(
    ("raw", "normalized", "record"),
    [
        ("- Rated power draw\n  30.2 W", f"- Rated power draw\n{M}30.2 W", "- Rated power draw\n30.2 W"),
        (
            "- Term\n  value one\n  value two",  # several dd
            f"- Term\n{M}value one\n{M}value two",
            "- Term\nvalue one\nvalue two",
        ),
        ("* Created by\n\tInes  Barrowe", f"* Created by\n{M}Ines Barrowe", "* Created by\nInes Barrowe"),
        (
            "1. Maintained by\n   Halousk Institute",
            f"1. Maintained by\n{M}Halousk Institute",
            "1. Maintained by\nHalousk Institute",
        ),
    ],
)
def test_continuations_stay_with_their_item(raw: str, normalized: str, record: str) -> None:
    assert normalize_lines(raw) == normalized
    # a record is kept although it is short and, for names, has no digit
    assert [p.text for p in segment(normalized, min_chars=40, max_chars=900, records=True)] == [record]


def test_short_items_without_a_value_are_still_dropped() -> None:
    """REG-040's rule for plain items is unchanged: navigation entries stay out."""
    nav = normalize_lines("- Home\n- Documentation\n- About us")
    assert segment(nav, min_chars=40, max_chars=900, records=True) == []


def test_records_only_where_requested() -> None:
    """PDF and Office text (segment_spans) is not normalized here; it keeps the old behaviour."""
    text = f"- Created by\n{M}Ines Barrowe"
    assert [p.text for p in segment(text, min_chars=40, max_chars=900)] == []


@pytest.mark.parametrize(
    "raw",
    [
        "- Item one\n- Item two",  # a following item is its own record
        "- Item\n  - nested item 2",  # nested list item, not a continuation
        "- Item\n  | a | b |",  # table row
        "- Item\n\n  after a blank line",  # a blank line ends the item
        "Paragraph\n  indented line",  # only list items take continuations
        "- Item\nunindented next line",
    ],
)
def test_other_lines_are_unchanged(raw: str) -> None:
    assert normalize_lines(raw) == "\n".join(ln.strip() for ln in raw.splitlines())


def test_whitespace_is_still_collapsed() -> None:
    assert normalize_lines("  a \t  b  \n   c") == "a b\nc"


@pytest.mark.anyio
async def test_calibration_case_e850_cont_058_keeps_the_contradiction(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """End to end on the calibration case itself (never a validation case)."""
    sys.path.insert(0, str(REPO / "benchmarks"))
    try:
        import eval_850 as e850
    finally:
        sys.path.remove(str(REPO / "benchmarks"))
    from dre.cache.store import Cache
    from dre.config.settings import load_settings
    from dre.orchestration.factory import create_engine

    (case,) = [c for c in e850.load_cases() if c["id"] == "e850-cont-058"]
    assert case["partition"] == "calibration"
    e850.check([case], tmp_path)
    eng = create_engine(
        load_settings(REPO / "config", cache__enabled=False),
        backend="fixture",
        fixture_dir=tmp_path / case["shard"],
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )
    try:
        p = await eng.research(case["request"])
    finally:
        await eng.aclose()
    text = " ".join(e.passage for e in p.evidence)
    assert all(v in text for v in case["contradiction"])  # 30.2 W and 53.5 W both kept
    m = e850._metrics(case, p, {}, 0.0)
    assert m["fact_recall"] == 1 and not m["incorrect_complete"]
    ok, _ = e850.grade(case, m, {})
    assert ok


def test_plain_text_indentation_is_not_a_record() -> None:
    """Regression corpus realworld_v1 q11/q12: in a text/plain RFC the contents list
    ("3. The Problem Details JSON Object" followed by indented "3.1. Members ...") was joined into
    one record and resolved a fact. Plain text is only stripped, as before REG-046."""
    toc = (
        '3. The Problem Details JSON Object\n   3.1. Members of a Problem Details Object\n     3.1.1. "type"'
    )
    plain = normalize_lines(toc, records=False)
    assert RECORD_CONTINUATION + "3.1." not in plain
    assert plain == "\n".join(ln.strip() for ln in toc.splitlines())
    assert all("\n" not in p.text for p in segment(plain, min_chars=10, max_chars=900, records=True))
