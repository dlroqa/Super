"""Provider failure and recovery against a real SearXNG container (live workflow only).

Stops the container, verifies DRE reports an explicit failure (no fabricated evidence),
starts it again and verifies the *same* engine instance recovers once the circuit breaker
half-opens. Requires ``DRE_LIVE_SEARXNG_CONTAINER`` (container name) and docker.
"""

from __future__ import annotations

import os
import subprocess
import time

import anyio
import httpx
import pytest

from dre.config.settings import load_settings
from dre.contracts.models import ResearchStatus
from dre.orchestration.factory import create_engine
from tests.conftest import REPO
from tests.live.test_live_searxng import record, summary

CONTAINER = os.environ.get("DRE_LIVE_SEARXNG_CONTAINER", "")
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not (os.environ.get("DRE_SEARXNG_URL") and CONTAINER), reason="live recovery env not set"
    ),
]


def docker(*args: str) -> None:
    subprocess.run(["docker", *args], check=True, capture_output=True, timeout=120)


async def wait_ready(url: str, timeout_s: float = 120) -> float:
    t0 = time.monotonic()
    async with httpx.AsyncClient() as h:
        while time.monotonic() - t0 < timeout_s:
            try:
                r = await h.get(f"{url}/search", params={"q": "test", "format": "json"}, timeout=3)
                if r.status_code == 200:
                    return time.monotonic() - t0
            except httpx.HTTPError:
                pass
            await anyio.sleep(1)
    raise TimeoutError("searxng did not become ready")


@pytest.mark.anyio
async def test_live_provider_outage_is_explicit_and_engine_recovers() -> None:
    url = os.environ["DRE_SEARXNG_URL"]
    settings = load_settings(REPO / "config", providers__searxng={
        **load_settings(REPO / "config").providers.searxng.model_dump(),
        "circuit_breaker": {"failure_threshold": 2, "reset_after_s": 5},
    })  # fmt: skip
    req = {"objective": "What does HTTP status code 429 mean?", "mode": "quick"}
    async with create_engine(settings, backend="searxng") as engine:
        docker("stop", CONTAINER)
        try:
            down = await engine.research(req)
            down2 = await engine.research(req)  # breaker now open: fails fast
        finally:
            docker("start", CONTAINER)
        ready_s = await wait_ready(url)
        await anyio.sleep(5)  # breaker reset window
        up = await engine.research(req)
    record(
        "recovery",
        {
            "down": summary(down),
            "down_breaker_open": summary(down2),
            "ready_after_s": ready_s,
            "up": summary(up),
        },
    )
    for p in (down, down2):
        assert p.status in (ResearchStatus.FAILED, ResearchStatus.INSUFFICIENT_EVIDENCE), p.status
        assert not p.evidence, "evidence returned while the provider was down"
        assert any("search" in lim.casefold() for lim in p.limitations)
    assert up.status in (ResearchStatus.COMPLETE, ResearchStatus.PARTIAL), up.limitations
    assert up.evidence
