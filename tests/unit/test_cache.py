from pathlib import Path
from types import SimpleNamespace

import anyio
import pytest

from dre.cache.store import Cache, document_key, search_key


def skey(scope: str, q: str = "fp") -> str:
    return search_key(
        query_fingerprint=q,
        language="en",
        region=None,
        freshness="any",
        provider="p",
        provider_fingerprint="x",
        scope=scope,
        pipeline_version="1",
        limit=10,
    )


def test_key_includes_scope_freshness_and_pipeline() -> None:
    assert skey("tenant-a") != skey("tenant-b")
    assert search_key(
        query_fingerprint="fp",
        language="en",
        region=None,
        freshness="day",
        provider="p",
        provider_fingerprint="x",
        scope="a",
        pipeline_version="1",
        limit=10,
    ) != skey("a")
    assert document_key("https://a/", "1") != document_key("https://a/", "2")


@pytest.mark.anyio
async def test_ttl_expiry_never_served_fresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # controlled clock: a real 50 ms TTL expired before the first read on slow CI runners
    # (flake in runs 47597827603 and 47597841872)
    now = [1_000_000.0]
    monkeypatch.setattr("dre.cache.store.time", SimpleNamespace(time=lambda: now[0]))
    c = Cache(sqlite_path=tmp_path / "c.db")
    await c.set("search", "k", [1], ttl_s=5)
    assert (await c.get_fresh("search", "k")).value == [1]
    now[0] += 4.9
    assert (await c.get_fresh("search", "k")).value == [1]
    now[0] += 0.2
    assert await c.get_fresh("search", "k") is None
    stale = await c.get_entry("search", "k")
    assert stale is not None and not stale.fresh


@pytest.mark.anyio
async def test_persistence_and_negative_cache(tmp_path: Path) -> None:
    c1 = Cache(sqlite_path=tmp_path / "c.db")
    await c1.set("doc", "d", {"text": "t"}, 60, etag='"abc"')
    await c1.set("doc", "bad", {"error": "http"}, 60, negative=True)
    c1.close()
    c2 = Cache(sqlite_path=tmp_path / "c.db", l1_max_entries=0)
    e = await c2.get_fresh("doc", "d")
    assert e is not None and e.value == {"text": "t"} and e.etag == '"abc"'
    neg = await c2.get_fresh("doc", "bad")
    assert neg is not None and neg.negative


@pytest.mark.anyio
async def test_single_flight_coalesces() -> None:
    c = Cache(sqlite_path=None)
    calls = 0

    async def compute() -> int:
        nonlocal calls
        calls += 1
        await anyio.sleep(0.05)
        await c.set("search", "k", 42, 60)
        return 42

    results = []

    async def run() -> None:
        results.append(await c.single_flight("search", "k", compute))

    async with anyio.create_task_group() as tg:
        for _ in range(5):
            tg.start_soon(run)
    assert calls == 1 and sorted(r[1] for r in results) == [False, True, True, True, True]
    assert all(r[0] == 42 for r in results)


@pytest.mark.anyio
async def test_disabled_cache_stores_nothing() -> None:
    c = Cache(sqlite_path=None, enabled=False)
    await c.set("search", "k", 1, 60)
    assert await c.get_fresh("search", "k") is None
