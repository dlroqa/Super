"""Live provider verification. Runs only in the manual `live-integration` workflow."""

import os

import pytest

from dre.config.settings import load_settings
from dre.contracts.models import ResearchStatus
from dre.orchestration.factory import create_engine
from tests.conftest import REPO

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("DRE_SEARXNG_URL"), reason="DRE_SEARXNG_URL not set"),
]


@pytest.mark.anyio
async def test_live_research_returns_grounded_evidence() -> None:
    settings = load_settings(REPO / "config")
    async with create_engine(settings, backend="searxng") as engine:
        p = await engine.research(
            {"objective": "What is the Model Context Protocol and who created it?", "mode": "standard"}
        )
    print(p.status, p.metrics, p.limitations)
    assert p.status in (ResearchStatus.COMPLETE, ResearchStatus.PARTIAL), p.limitations
    assert p.evidence and all(s.url.startswith(("http://", "https://")) for s in p.sources)
    assert any(not e.snippet_only for e in p.evidence), "expected at least one fetched page passage"
    assert p.metrics.pages_fetched >= 1


@pytest.mark.anyio
async def test_live_private_destinations_still_blocked() -> None:
    from dre.orchestration.factory import fetch_limits, network_policy
    from dre.retrieval.http import FetchError, HttpFetcher

    settings = load_settings(REPO / "config")
    f = HttpFetcher(network_policy(settings), fetch_limits(settings))
    for url in ("http://169.254.169.254/latest/meta-data/", "http://127.0.0.1:8888/search?q=x"):
        with pytest.raises(FetchError):
            await f.fetch(url, timeout_s=3)
    await f.aclose()
