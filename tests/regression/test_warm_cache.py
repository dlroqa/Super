"""REG-014: warm repeats fetched pages the cold request never fetched (ADR-0009).

A cold request spent its page-fetch budget on failures and retries; on the warm repeat those
outcomes came from the cache for free, so the freed budget went to new candidates and the
"warm" request did new network work (live warm p50 1719 ms, run 47550525481). Cached outcomes
now cost the budget their original attempts cost, cached failures have failure-specific TTLs
bounded by the request's max age, and fetches cut by the deadline are never cached.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anyio
import pytest

from dre.cache.store import Cache
from dre.config.settings import Settings, load_settings
from dre.orchestration.engine import ResearchEngine
from dre.providers.fixture import FixtureFetcher
from dre.retrieval.http import FetchResult
from tests.conftest import CORPUS, RELEASE_REQ, REPO

TIMEOUT_URL = "https://mirror.example/quillon/4.2"  # fixture page that always times out


def _fetched(e: ResearchEngine) -> list[str]:
    f = e.fetcher
    assert isinstance(f, FixtureFetcher)
    return f.fetched


def _evidence(p: Any) -> list[tuple[str, str]]:
    return [(e.source_id, e.passage) for e in p.evidence]


@pytest.mark.anyio
async def test_reg014_warm_repeat_replays_cold_plan(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine()
    cold = await e.research(RELEASE_REQ)
    n = len(_fetched(e))
    diag: dict[str, int] = {}
    warm = await e.research(RELEASE_REQ, diagnostics=diag)
    await e.aclose()
    assert _fetched(e)[n:] == []  # before the fix: one new page fetched
    assert warm.metrics.pages_fetched == 0
    assert _evidence(warm) == _evidence(cold)
    assert diag.get("negative_cache_hits", 0) >= 1


@pytest.mark.anyio
async def test_reg014_replay_can_be_disabled(make_engine: Callable[..., ResearchEngine]) -> None:
    s = load_settings(REPO / "config", cache__replay_cached_attempt_cost=False)
    e = make_engine(settings=s)
    await e.research(RELEASE_REQ)
    n = len(_fetched(e))
    await e.research(RELEASE_REQ)
    await e.aclose()
    assert len(_fetched(e)) > n  # previous behaviour: freed budget buys new fetches


def test_reg014_failure_specific_ttls(make_engine: Callable[..., ResearchEngine]) -> None:
    e = make_engine(persistent=False)
    assert e.negative_ttl("http", 404) == 600
    assert e.negative_ttl("http", 429) == 30
    assert e.negative_ttl("http", 503) == 30
    assert e.negative_ttl("timeout", None) == 60
    assert e.negative_ttl("no_extractable_text", None) == 1800
    assert e.negative_ttl("something_new", None) == e.settings.cache.negative_ttl_s
    capped = load_settings(REPO / "config", cache__negative_ttl_by_kind={"too_large": 10**6})
    assert make_engine(persistent=False, settings=capped).negative_ttl("too_large", None) == 3600


@pytest.mark.anyio
async def test_reg014_expired_failure_is_retried(
    make_engine: Callable[..., ResearchEngine], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative caching must not hide a page once its failure TTL has passed."""
    e = make_engine()
    await e.research(RELEASE_REQ)
    assert TIMEOUT_URL in _fetched(e)
    n = len(_fetched(e))
    await e.research(RELEASE_REQ)
    assert TIMEOUT_URL not in _fetched(e)[n:]  # within the 60 s timeout TTL: skipped
    later = time.time() + 61
    monkeypatch.setattr("dre.cache.store.time.time", lambda: later)
    monkeypatch.setattr("dre.orchestration.engine.time.time", lambda: later)
    n = len(_fetched(e))
    await e.research(RELEASE_REQ)
    await e.aclose()
    assert TIMEOUT_URL in _fetched(e)[n:]


@pytest.mark.anyio
async def test_reg014_request_max_age_bounds_cached_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request that accepts only 30 s old data ignores a 45 s old failure (TTL 60 s)."""
    from dre.orchestration.factory import create_engine

    strict = load_settings(
        REPO / "config",
        cache__enabled=True,
        cache__document_max_age_s=dict.fromkeys(("day", "week", "month", "year", "any"), 30),
    )
    cache = Cache(sqlite_path=tmp_path / "c.sqlite3")
    e = create_engine(strict, backend="fixture", fixture_dir=CORPUS, cache=cache)
    await e.research(RELEASE_REQ)
    later = time.time() + 45
    monkeypatch.setattr("dre.cache.store.time.time", lambda: later)
    monkeypatch.setattr("dre.orchestration.engine.time.time", lambda: later)
    n = len(_fetched(e))
    await e.research(RELEASE_REQ)
    await e.aclose()
    assert TIMEOUT_URL in _fetched(e)[n:]


class _HangingFetcher(FixtureFetcher):
    """Pages never answer; the request deadline cuts every fetch."""

    async def fetch(
        self, url: str, *, timeout_s: float, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        self.fetched.append(url)
        await anyio.sleep(3600)
        raise AssertionError("unreachable")


@pytest.mark.anyio
async def test_reg014_deadline_cut_fetches_are_not_cached(tmp_path: Path, settings: Settings) -> None:
    from dre.orchestration.factory import create_engine

    b = settings.budgets
    quick = b.profiles["quick"].model_copy(update={"deadline_s": 1.0})
    settings = settings.model_copy(
        update={"budgets": b.model_copy(update={"profiles": {**b.profiles, "quick": quick}})}
    )
    cache = Cache(sqlite_path=tmp_path / "c.sqlite3")
    e = create_engine(settings, backend="fixture", fixture_dir=CORPUS, cache=cache)
    hanging = _HangingFetcher(e.fetcher.corpus)  # type: ignore[attr-defined]
    e.fetcher = hanging
    diag: dict[str, int] = {}
    with anyio.fail_after(10):
        await e.research({**RELEASE_REQ, "mode": "quick"}, diagnostics=diag)
    assert hanging.fetched and diag.get("fetches_cut_by_deadline", 0) >= 1
    n = len(hanging.fetched)
    with anyio.fail_after(10):
        await e.research({**RELEASE_REQ, "mode": "quick"})
    await e.aclose()
    # the same pages are tried again: a deadline cut is not a page failure
    assert hanging.fetched[n:][: len(hanging.fetched[:n])] == hanging.fetched[:n]


@pytest.mark.anyio
async def test_reg018_unretried_transient_failure_is_cached(tmp_path: Path) -> None:
    """REG-018: a timeout whose retry found no page-fetch budget was never cached, so the warm
    repeat fetched it again (live run 47600079627: warm pages_fetched 1)."""
    import json

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    page = (
        "<html><body><article><h1>Tarn {n}</h1><p>Tarn {n} release notes: Tarn ships offline "
        "sync and a new indexer.</p></article></body></html>"
    )
    docs = []
    for n, fail in ((1, None), (2, None), (3, "timeout")):
        (corpus / f"p{n}.html").write_text(page.format(n=n), encoding="utf-8")
        docs.append({"url": f"https://p{n}.example/tarn", "title": f"Tarn {n} release notes",
                     "file": f"p{n}.html", "snippet": "Tarn release notes", "published_at": None,
                     "fail": fail, "content_type": "text/html"})  # fmt: skip
    (corpus / "index.json").write_text(
        json.dumps({"reference_time": "2026-01-01T00:00:00Z", "documents": docs})
    )
    s = load_settings(REPO / "config", cache__enabled=True)
    from dre.orchestration.factory import create_engine

    async with create_engine(
        s, backend="fixture", fixture_dir=corpus, cache=Cache(sqlite_path=tmp_path / "c.db")
    ) as e:
        req = {"objective": "Tarn release notes", "mode": "quick"}  # 3 page fetches, 1 retry
        cold = await e.research(req)
        assert "https://p3.example/tarn" in _fetched(e)
        n = len(_fetched(e))
        warm = await e.research(req)
        assert len(_fetched(e)) == n, "warm repeat fetched again"
        assert warm.metrics.pages_fetched == 0
        assert _evidence(warm) == _evidence(cold)
