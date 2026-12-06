"""Assemble a ResearchEngine from configuration (shared by SDK, CLI, REST and MCP)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dre.cache.store import Cache
from dre.config.settings import Settings, load_settings
from dre.evidence.documents import BINARY_FORMATS
from dre.orchestration.engine import ResearchEngine
from dre.providers.base import ProviderError, SearchProvider
from dre.providers.fixture import FixtureCorpus, FixtureFetcher, FixtureProvider
from dre.providers.searxng import SearxngProvider
from dre.retrieval.http import Fetcher, FetchLimits, HttpFetcher
from dre.security.ssrf import NetworkPolicy

BACKENDS = ("searxng", "fixture")


def default_cache_path() -> Path:
    if sys.platform.startswith("win"):
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Caches"
    else:
        root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return root / "dre-mcp" / "cache.sqlite3"


def network_policy(settings: Settings) -> NetworkPolicy:
    sec = settings.security
    return NetworkPolicy(
        allowed_schemes=frozenset(sec.allowed_schemes),
        allowed_ports=frozenset(sec.allowed_ports),
        block_private=sec.block_private_networks,
    )


def fetch_limits(settings: Settings) -> FetchLimits:
    sec = settings.security
    return FetchLimits(
        max_redirects=sec.max_redirects,
        max_download_bytes=sec.max_download_bytes,
        max_decompressed_bytes=sec.max_decompressed_bytes,
        allowed_content_types=frozenset(sec.allowed_content_types),
        document_types=frozenset(t for t, k in BINARY_FORMATS.items() if k in sec.documents.formats),
        max_document_bytes=sec.documents.max_document_bytes,
    )


def create_engine(
    settings: Settings | None = None,
    *,
    backend: str | None = None,
    fixture_dir: str | Path | None = None,
    cache: Cache | None = None,
    cache_path: str | Path | None = None,
) -> ResearchEngine:
    """Build an engine. ``backend`` is 'searxng' (live) or 'fixture' (deterministic offline)."""
    settings = settings or load_settings()
    backend = backend or settings.providers.default
    provider: SearchProvider
    fetcher: Fetcher
    if backend == "fixture":
        corpus_dir = fixture_dir or settings.providers.fixture.corpus_dir or os.environ.get("DRE_FIXTURE_DIR")
        if not corpus_dir:
            raise ProviderError(
                "fixture backend requires a corpus directory (--fixture-dir or DRE_FIXTURE_DIR)"
            )
        corpus = FixtureCorpus(corpus_dir)
        provider, fetcher = FixtureProvider(corpus), FixtureFetcher(corpus)
    elif backend == "searxng":
        sx = settings.providers.searxng
        policy = network_policy(settings)
        provider = SearxngProvider(
            sx.base_url,
            categories=sx.categories,
            safesearch=sx.safesearch,
            rate_limit_per_s=sx.rate_limit_per_s,
            failure_threshold=sx.circuit_breaker.failure_threshold,
            reset_after_s=sx.circuit_breaker.reset_after_s,
            policy=policy,
        )
        fetcher = HttpFetcher(policy, fetch_limits(settings))
    else:
        raise ProviderError(f"unknown backend {backend!r}; expected one of {', '.join(BACKENDS)}")
    if cache is None:
        cc = settings.cache
        path = cache_path or cc.sqlite_path or (default_cache_path() if cc.enabled else None)
        cache = Cache(
            sqlite_path=path if cc.enabled else None, l1_max_entries=cc.l1_max_entries, enabled=cc.enabled
        )
    engine = ResearchEngine(settings, provider, fetcher, cache=cache)
    if settings.defaults.telemetry.otel_enabled:
        from dre.telemetry.otel import attach

        attach(engine.metrics)
    return engine
