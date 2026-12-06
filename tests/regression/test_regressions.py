"""Regression tests for defects found during implementation (see CHANGELOG)."""

import pytest

from dre.evidence.extraction import extract_document
from tests.conftest import CORPUS, RELEASE_REQ


@pytest.mark.anyio
async def test_reg001_trafilatura2_extraction_does_not_raise() -> None:
    """REG-001: trafilatura 2.x rejects max_tree_size kwarg; bounds now go through its config."""
    html = (CORPUS / "quillon-4-2.html").read_text()
    doc = await extract_document(
        html,
        url="https://docs.quillon.example/releases/4.2",
        content_type="text/html",
        max_parse_chars=100000,
        min_passage_chars=40,
        max_passage_chars=1200,
    )
    assert doc is not None and "18%" in doc.text


@pytest.mark.anyio
async def test_reg002_syndicated_copy_does_not_outrank_origin(engine) -> None:  # type: ignore[no-untyped-def]
    """REG-002: the aggregator copy was cited instead of the earlier-published primary source."""
    p = await engine.research(RELEASE_REQ)
    assert all("news-aggregator" not in s.url for s in p.sources)


@pytest.mark.anyio
async def test_reg003_wrong_version_passage_not_first(engine) -> None:  # type: ignore[no-untyped-def]
    """REG-003: a Quillon 4.1 passage tied with the 4.2 answer (score capping + no identifier check)."""
    p = await engine.research(RELEASE_REQ)
    assert "4.2" in p.evidence[0].passage and "4.1 was released" not in p.evidence[0].passage
    assert p.evidence[0].relevance_score > p.evidence[1].relevance_score
