"""SearXNG provider (initial live provider; no paid API required).

Requires a SearXNG instance with the JSON output format enabled
(``search.formats: [html, json]`` in settings.yml). The configured base URL is an
administrator-trusted endpoint: it is the only SSRF exception, and it is scoped to this
client only. Note that one DRE search request fans out upstream to the engines enabled
in SearXNG; DRE counts it as one provider request.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx

from dre.contracts.models import Freshness, SearchResult
from dre.providers.base import ProviderError
from dre.retrieval.http import build_client
from dre.retrieval.scheduler import CircuitBreaker, RateLimiter, RetryableError
from dre.security.ssrf import NetworkPolicy, default_port

MAX_RESPONSE_BYTES = 2_000_000
_TIME_RANGE = {"day": "day", "week": "week", "month": "month", "year": "year"}


def _parse_date(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class SearxngProvider:
    name = "searxng"
    # self-hosted metasearch: no per-request charge to DRE. Upstream engines it queries are not
    # billed to DRE either; an operator using a paid upstream must account for it there.
    cost_per_request_usd = 0.0

    def __init__(
        self,
        base_url: str,
        *,
        categories: str = "general",
        safesearch: int = 1,
        rate_limit_per_s: float = 5.0,
        failure_threshold: int = 5,
        reset_after_s: float = 30.0,
        policy: NetworkPolicy | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ProviderError("invalid SearXNG base_url")
        self._base = base_url.rstrip("/")
        host = parts.hostname.casefold()
        port = parts.port or default_port(parts.scheme)
        base_policy = policy or NetworkPolicy()
        # Narrow, explicit, admin-configured exception for this endpoint only.
        self._policy = NetworkPolicy(
            allowed_schemes=base_policy.allowed_schemes,
            allowed_ports=base_policy.allowed_ports,
            block_private=base_policy.block_private,
            trusted_endpoints=frozenset({(host, port)}),
        )
        self._client = client or build_client(self._policy, max_connections=8)
        self._categories = categories
        self._safesearch = safesearch
        self.breaker = CircuitBreaker(failure_threshold, reset_after_s)
        self._rate = RateLimiter(rate_limit_per_s)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def search(
        self,
        query: str,
        *,
        freshness: Freshness,
        language: str | None,
        region: str | None,
        limit: int,
        timeout_s: float,
    ) -> list[SearchResult]:
        if not self.breaker.allow():
            raise ProviderError("circuit open")
        await self._rate.acquire()
        params: dict[str, str] = {
            "q": query,
            "format": "json",
            "categories": self._categories,
            "safesearch": str(self._safesearch),
            "pageno": "1",
        }
        if freshness in _TIME_RANGE:
            params["time_range"] = _TIME_RANGE[freshness]
        if language:
            params["language"] = (
                f"{language}-{region.upper()}" if region and "-" not in language else language
            )
        try:
            resp = await self._client.get(
                f"{self._base}/search",
                params=params,
                timeout=httpx.Timeout(timeout_s),
                headers={"Accept": "application/json"},
            )
        except httpx.TimeoutException as exc:
            self.breaker.record_failure()
            raise RetryableError("searxng timeout") from exc
        except httpx.HTTPError as exc:
            self.breaker.record_failure()
            raise RetryableError(f"searxng network error: {type(exc).__name__}") from exc
        if resp.status_code == 429 or resp.status_code >= 500:
            self.breaker.record_failure()
            raise RetryableError(f"searxng status {resp.status_code}")
        if resp.status_code != 200:
            self.breaker.record_failure()
            raise ProviderError(f"searxng status {resp.status_code} (is the json format enabled?)")
        if len(resp.content) > MAX_RESPONSE_BYTES:
            self.breaker.record_failure()
            raise ProviderError("searxng response too large")
        try:
            data = json.loads(resp.content)
        except ValueError as exc:
            self.breaker.record_failure()
            raise ProviderError("searxng returned invalid json") from exc
        self.breaker.record_success()
        now = datetime.now(UTC)
        out: list[SearchResult] = []
        for item in data.get("results", []) if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not isinstance(url, str) or not url.startswith(("http://", "https://")):
                continue
            engines = item.get("engines") or ([item["engine"]] if item.get("engine") else [])
            out.append(
                SearchResult(
                    url=url[:4096],
                    title=str(item.get("title") or "")[:512],
                    snippet=str(item.get("content") or "")[:2000],
                    provider=self.name,
                    rank=len(out) + 1,
                    published_at=_parse_date(item.get("publishedDate")),
                    retrieved_at=now,
                    query=query,
                    metadata={"engines": ",".join(str(e) for e in engines)[:256]},
                )
            )
            if len(out) >= limit:
                break
        return out
