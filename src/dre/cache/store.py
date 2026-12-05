"""Two-level cache: L1 in-memory LRU + persistent SQLite (MASTER "Cache").

* Keys are SHA-256 digests of structured key material that includes normalized query,
  language, region, freshness, provider configuration fingerprint, access/tenant scope and
  pipeline version (see :func:`search_key`). Public documents are cached in a separate
  namespace from (private) search queries, and search entries are tenant-scoped.
* TTL per entry; expired entries are never served as fresh. Expired document entries keep
  their ETag/Last-Modified so the fetcher can revalidate with a conditional request.
* Negative caching of failures with a short TTL.
* Single-flight: concurrent identical lookups share one computation.
* No distributed services required (optional Redis/Valkey L2 is a later milestone).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anyio

MAX_SQLITE_ROWS = 50_000


def make_key(*parts: object) -> str:
    raw = json.dumps(parts, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def search_key(
    *,
    query_fingerprint: str,
    language: str | None,
    region: str | None,
    freshness: str,
    provider: str,
    provider_fingerprint: str,
    scope: str,
    pipeline_version: str,
    limit: int,
) -> str:
    return make_key(
        "search",
        query_fingerprint,
        (language or "").casefold(),
        (region or "").casefold(),
        freshness,
        provider,
        provider_fingerprint,
        scope,
        pipeline_version,
        limit,
    )


def document_key(canonical_url: str, pipeline_version: str) -> str:
    # Public documents only: never keyed by tenant, never containing query text.
    return make_key("doc", canonical_url, pipeline_version)


@dataclass
class CacheEntry:
    value: Any
    expires_at: float
    etag: str | None = None
    last_modified: str | None = None
    negative: bool = False
    stored_at: float | None = None  # when the value was obtained/revalidated (age checks)

    @property
    def fresh(self) -> bool:
        return time.time() < self.expires_at


class _Sqlite:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS cache (ns TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,"
                " expires_at REAL NOT NULL, created_at REAL NOT NULL, etag TEXT, last_modified TEXT,"
                " negative INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (ns, key))"
            )
            self._conn.execute("CREATE INDEX IF NOT EXISTS cache_created ON cache(created_at)")

    def get(self, ns: str, key: str) -> CacheEntry | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires_at, etag, last_modified, negative, created_at FROM cache"
                " WHERE ns=? AND key=?",
                (ns, key),
            ).fetchone()
        if row is None:
            return None
        return CacheEntry(json.loads(row[0]), row[1], row[2], row[3], bool(row[4]), row[5])

    def set(self, ns: str, key: str, e: CacheEntry) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?,?,?)",
                (
                    ns,
                    key,
                    json.dumps(e.value),
                    e.expires_at,
                    e.stored_at if e.stored_at is not None else time.time(),
                    e.etag,
                    e.last_modified,
                    int(e.negative),
                ),
            )
            (count,) = self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()
            if count > MAX_SQLITE_ROWS:
                self._conn.execute(
                    "DELETE FROM cache WHERE rowid IN (SELECT rowid FROM cache ORDER BY created_at LIMIT ?)",
                    (count - MAX_SQLITE_ROWS,),
                )

    def delete(self, ns: str, key: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM cache WHERE ns=? AND key=?", (ns, key))

    def purge_expired(self, grace_s: float) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM cache WHERE expires_at < ?", (time.time() - grace_s,))
            return cur.rowcount

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class Cache:
    def __init__(
        self, *, sqlite_path: str | Path | None, l1_max_entries: int = 2048, enabled: bool = True
    ) -> None:
        self.enabled = enabled
        self._l1: OrderedDict[tuple[str, str], CacheEntry] = OrderedDict()
        self._l1_max = l1_max_entries
        self._db = _Sqlite(Path(sqlite_path)) if (enabled and sqlite_path) else None
        self._inflight: dict[tuple[str, str], anyio.Event] = {}
        self.stats = {"hits": 0, "misses": 0, "stale": 0, "coalesced": 0}

    def _l1_put(self, k: tuple[str, str], e: CacheEntry) -> None:
        if self._l1_max <= 0:
            return
        self._l1[k] = e
        self._l1.move_to_end(k)
        while len(self._l1) > self._l1_max:
            self._l1.popitem(last=False)

    async def get_entry(self, ns: str, key: str) -> CacheEntry | None:
        """Return the entry even if expired (callers must check ``fresh``)."""
        if not self.enabled:
            return None
        k = (ns, key)
        e = self._l1.get(k)
        if e is not None:
            self._l1.move_to_end(k)
            return e
        if self._db is None:
            return None
        e = await anyio.to_thread.run_sync(self._db.get, ns, key)
        if e is not None and e.fresh:
            self._l1_put(k, e)
        return e

    async def get_fresh(self, ns: str, key: str) -> CacheEntry | None:
        e = await self.get_entry(ns, key)
        if e is None:
            self.stats["misses"] += 1
            return None
        if not e.fresh:
            self.stats["stale"] += 1
            return None
        self.stats["hits"] += 1
        return e

    async def set(self, ns: str, key: str, value: Any, ttl_s: float, **meta: Any) -> None:
        if not self.enabled or ttl_s <= 0:
            return
        now = time.time()
        e = CacheEntry(
            value,
            now + ttl_s,
            meta.get("etag"),
            meta.get("last_modified"),
            meta.get("negative", False),
            now,
        )
        self._l1_put((ns, key), e)
        if self._db is not None:
            await anyio.to_thread.run_sync(self._db.set, ns, key, e)

    async def invalidate(self, ns: str, key: str) -> None:
        self._l1.pop((ns, key), None)
        if self._db is not None:
            await anyio.to_thread.run_sync(self._db.delete, ns, key)

    async def single_flight(
        self, ns: str, key: str, compute: Callable[[], Awaitable[Any]]
    ) -> tuple[Any, bool]:
        """Coalesce identical concurrent computations. Returns (value, coalesced)."""
        k = (ns, key)
        ev = self._inflight.get(k)
        if ev is not None:
            self.stats["coalesced"] += 1
            await ev.wait()
            e = self._l1.get(k)
            if e is not None and e.fresh:
                return e.value, True
            # leader failed or did not cache: compute ourselves (bounded: one extra attempt)
        ev = anyio.Event()
        self._inflight[k] = ev
        try:
            return await compute(), False
        finally:
            self._inflight.pop(k, None)
            ev.set()

    def close(self) -> None:
        if self._db is not None:
            self._db.close()
