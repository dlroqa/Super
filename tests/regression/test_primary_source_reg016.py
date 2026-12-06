"""REG-016: primary sources lost to pages that repeat the question's words (host pilot, finding 5).

In the Claude Code pilot DRE answered every live question correctly but cited high-ranked blogs
instead of the primary source (MDN/RFC, anthropic.com, python.org). Reproduced offline with a
fictional corpus (tests/fixtures/corpus_primary): three secondary pages repeat "Velmora maximum
row size" and outrank the product's own documentation, whose limits page never says "Velmora".
Without the signal the quick profile never fetched the documentation and returned only an
outdated beta figure (16 KB) as COMPLETE.
"""

from __future__ import annotations

from typing import Any

import pytest

from dre.config.settings import load_settings
from dre.orchestration.factory import create_engine
from dre.ranking.relevance import names_subject, subject_names
from dre.ranking.scoring import Candidate, select_sources
from tests.conftest import REPO

CORPUS = REPO / "tests/fixtures/corpus_primary"
OBJ = "What is the maximum row size in Velmora?"
OFFICIAL = "https://docs.velmora.example/limits"


async def research(mode: str, signal: bool = True) -> Any:
    s = load_settings(REPO / "config", cache__enabled=False, ranking__primary_source_signal=signal)
    async with create_engine(s, backend="fixture", fixture_dir=CORPUS) as e:
        return await e.research({"objective": OBJ, "mode": mode})


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["quick", "standard"])
async def test_reg016_primary_source_reaches_the_packet(mode: str) -> None:
    p = await research(mode)
    assert OFFICIAL in {s.url for s in p.sources}
    text = " ".join(e.passage for e in p.evidence)
    assert "64 KB" in text
    # authority never suppresses the contradicting secondary claim
    assert "16 KB" in text


@pytest.mark.anyio
async def test_reg016_defect_reproduces_without_the_signal() -> None:
    p = await research("quick", signal=False)
    assert OFFICIAL not in {s.url for s in p.sources}
    assert "64 KB" not in " ".join(e.passage for e in p.evidence)


def test_subject_names_and_domains_are_generic() -> None:
    assert subject_names(OBJ) == {"velmora"}
    assert subject_names("Who created the Model Context Protocol?") == {"modelcontextprotocol"}
    assert subject_names("What is the chemical symbol for gold?") == set()
    assert subject_names("Compare Quillon 4.2 and Brindle 2.0") == {"quillon", "brindle"}
    # lone acronyms are technologies, not owners (http.dev false positive, run 47599575639)
    assert subject_names("What does HTTP status code 429 mean?") == set()
    assert subject_names("What does the acronym SSRF stand for in web security?") == set()
    mcp = subject_names("Who created the Model Context Protocol?")
    assert names_subject("modelcontextprotocol.io", mcp)
    assert names_subject("model-context-protocol.org", mcp)
    assert not names_subject("mcp.so", mcp)  # an initialism alone is not the subject's domain
    assert not names_subject("www.anthropic.com", mcp)
    assert names_subject("docs.python.org", {"python"})
    assert names_subject("python.co.uk", {"python"})
    assert not names_subject("pythonic-tips.example", {"python"})
    assert not names_subject("python.org", set())


def _cand(url: str, score: float, primary: bool = False) -> Candidate:
    c = Candidate(
        canonical_url=url, url=url, title="", snippet="", provider="f", best_rank=1, published_at=None
    )
    c.score, c.primary = score, primary
    return c


def test_reserved_primary_slot_only_when_needed() -> None:
    ranked = [
        _cand("https://a.example/1", 0.9),
        _cand("https://b.example/1", 0.8),
        _cand("https://c.example/1", 0.7),
        _cand("https://subj.example/x", 0.1, primary=True),
    ]
    urls = lambda xs: [c.canonical_url for c in xs]  # noqa: E731
    assert urls(select_sources(ranked, limit=3, per_domain=2)) == urls(ranked[:3])
    assert urls(select_sources(ranked, limit=3, per_domain=2, reserve_primary=True)) == urls(
        [ranked[0], ranked[1], ranked[3]]
    )
    # a primary source already attempted in an earlier batch: no second reservation
    assert urls(
        select_sources(
            ranked, limit=2, per_domain=2, exclude={"https://subj.example/x"}, reserve_primary=True
        )
    ) == urls(ranked[:2])
    # free slot: appended, nothing displaced
    assert urls(select_sources(ranked[:1] + ranked[3:], limit=3, per_domain=2, reserve_primary=True)) == urls(
        [ranked[0], ranked[3]]
    )
