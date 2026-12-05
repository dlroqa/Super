"""SearXNG adapter against a recorded/mock SearXNG JSON API (no live network)."""

import json

import httpx
import pytest

from dre.providers.base import ProviderError
from dre.providers.searxng import SearxngProvider
from dre.retrieval.scheduler import RetryableError

PAYLOAD = {
    "query": "quillon",
    "results": [
        {
            "url": "https://docs.quillon.example/releases/4.2",
            "title": "Quillon 4.2",
            "content": "Released 3 June",
            "engine": "duckduckgo",
            "engines": ["duckduckgo", "brave"],
            "publishedDate": "2025-06-03T00:00:00",
        },
        {"url": "javascript:alert(1)", "title": "bad", "content": ""},
        {"url": "https://bench.example/", "title": "Bench", "content": "Benchmarks", "engines": ["bing"]},
    ],
}


def provider(handler, **kw) -> SearxngProvider:  # type: ignore[no-untyped-def]
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return SearxngProvider("http://127.0.0.1:8888", client=client, rate_limit_per_s=1000, **kw)


@pytest.mark.anyio
async def test_parses_results_and_params() -> None:
    seen: dict[str, str] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(dict(req.url.params))
        return httpx.Response(200, json=PAYLOAD)

    res = await provider(handler).search(
        "quillon", freshness="week", language="en", region="us", limit=10, timeout_s=2
    )
    assert [r.rank for r in res] == [1, 2] and res[0].metadata["engines"] == "duckduckgo,brave"
    assert res[0].published_at is not None and res[0].published_at.tzinfo is not None
    assert seen["format"] == "json" and seen["time_range"] == "week" and seen["language"] == "en-US"


@pytest.mark.anyio
async def test_transient_errors_are_retryable_and_trip_breaker() -> None:
    p = provider(lambda req: httpx.Response(503), failure_threshold=2)
    for _ in range(2):
        with pytest.raises(RetryableError):
            await p.search("q", freshness="any", language=None, region=None, limit=5, timeout_s=1)
    with pytest.raises(ProviderError, match="circuit open"):
        await p.search("q", freshness="any", language=None, region=None, limit=5, timeout_s=1)


@pytest.mark.anyio
async def test_json_disabled_gives_clear_error() -> None:
    p = provider(lambda req: httpx.Response(403, text="forbidden"))
    with pytest.raises(ProviderError, match="json format"):
        await p.search("q", freshness="any", language=None, region=None, limit=5, timeout_s=1)


@pytest.mark.anyio
async def test_malformed_json_rejected() -> None:
    p = provider(lambda req: httpx.Response(200, content=b"<html>"))
    with pytest.raises(ProviderError):
        await p.search("q", freshness="any", language=None, region=None, limit=5, timeout_s=1)


def test_invalid_base_url() -> None:
    with pytest.raises(ProviderError):
        SearxngProvider("file:///etc/passwd")


def test_payload_is_json() -> None:
    assert json.loads(json.dumps(PAYLOAD))
