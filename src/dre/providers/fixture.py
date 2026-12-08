"""Deterministic offline backend (fixture provider + fixture fetcher).

Used by routine CI, tests and the MVP gate: a recorded corpus of HTML documents with an
``index.json``. Search is BM25 over title/snippet/text, with stable tie-breaking, so the
same request always yields the same evidence packet (modulo timestamps and request IDs).
The fixture fetcher still runs the full extraction pipeline on the recorded HTML.

``index.json`` format::

    {"reference_time": "2026-01-01T00:00:00Z",
     "search_latency_s": 0,          # optional recorded provider latency (cancellation tests)
     "documents": [{"url": "...", "title": "...", "file": "a.html", "snippet": "...",
                    "published_at": "2025-06-01T00:00:00Z" | null,
                    "fail": null | "timeout" | "http_500" | "blocked",
                    "content_type": "text/html",
                    "indexed": "all" | "site" | "none"}]}   # optional, default "all"

``indexed`` models discovery (ADR-0020): ``site`` documents are returned only for a
``site:<domain>`` query on their domain; ``none`` documents are never returned by search but
can still be fetched (reached through a hint or a citation). A ``site:`` operator restricts
results to that domain and its subdomains, as web engines do.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import anyio
import anyio.lowlevel

from dre.contracts.models import Freshness, SearchResult
from dre.evidence.documents import DOCUMENT_TYPES
from dre.query.planner import content_terms
from dre.ranking.bm25 import BM25
from dre.retrieval.http import FetchError, FetchResult
from dre.retrieval.scheduler import RetryableError

_TAG = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<(script|style)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
_FRESHNESS_DAYS = {"day": 1, "week": 7, "month": 31, "year": 366}


@dataclass(frozen=True)
class FixtureDoc:
    url: str
    title: str
    path: Path
    snippet: str
    published_at: datetime | None
    fail: str | None
    content_type: str
    indexed: str = "all"


class FixtureCorpus:
    def __init__(self, corpus_dir: str | Path) -> None:
        root = Path(corpus_dir).resolve()
        index = json.loads((root / "index.json").read_text(encoding="utf-8"))
        self.reference_time = datetime.fromisoformat(
            str(index.get("reference_time", "2026-01-01T00:00:00+00:00")).replace("Z", "+00:00")
        )
        self.docs: list[FixtureDoc] = []
        for d in index["documents"]:
            path = (root / d["file"]).resolve()
            if root not in path.parents:
                raise ValueError("fixture file escapes corpus directory")
            pub = d.get("published_at")
            self.docs.append(
                FixtureDoc(
                    url=d["url"],
                    title=d["title"],
                    path=path,
                    snippet=d.get("snippet", ""),
                    published_at=datetime.fromisoformat(pub.replace("Z", "+00:00")) if pub else None,
                    fail=d.get("fail"),
                    content_type=d.get("content_type", "text/html"),
                    indexed=d.get("indexed", "all"),
                )
            )
        self.search_latency_s = min(60.0, max(0.0, float(index.get("search_latency_s", 0) or 0)))
        self.by_url = {d.url: d for d in self.docs}
        texts = []
        for d in self.docs:
            if d.content_type in DOCUMENT_TYPES:  # binary: index title and snippet only
                texts.append(content_terms(f"{d.title} {d.title} {d.snippet}"))
                continue
            raw = d.path.read_bytes().decode("utf-8", errors="replace")
            plain = _TAG.sub(" ", _SCRIPT.sub(" ", raw))
            texts.append(content_terms(f"{d.title} {d.title} {d.snippet} {plain}"))
        self._bm25 = BM25(texts)


def _visible(d: FixtureDoc, site: str | None) -> bool:
    host = (urlsplit(d.url).hostname or "").casefold()
    on_site = site is not None and (host == site or host.endswith("." + site))
    if site is not None and not on_site:
        return False
    if d.indexed == "none":
        return False
    return d.indexed != "site" or on_site


class FixtureProvider:
    name = "fixture"
    cost_per_request_usd = 0.0  # local recorded corpus

    def __init__(self, corpus: FixtureCorpus, *, fail_queries: frozenset[str] = frozenset()) -> None:
        self.corpus = corpus
        self.fail_queries = fail_queries
        self.calls: list[str] = []

    async def aclose(self) -> None:
        return None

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
        self.calls.append(query)
        if self.corpus.search_latency_s:
            await anyio.sleep(self.corpus.search_latency_s)
        await anyio.lowlevel.checkpoint()
        if query in self.fail_queries:
            raise RetryableError("fixture provider failure")
        site = None
        words = []
        for w in query.split():
            if w.casefold().startswith("site:") and site is None:
                site = w[5:].casefold().strip(".")
            else:
                words.append(w)
        terms = content_terms(" ".join(words))
        scored = [(self.corpus._bm25.score(terms, i), d) for i, d in enumerate(self.corpus.docs)]
        cutoff = None
        if freshness in _FRESHNESS_DAYS:
            cutoff = self.corpus.reference_time - timedelta(days=_FRESHNESS_DAYS[freshness])
        hits = [
            (s, d)
            for s, d in scored
            if s > 0
            and (cutoff is None or (d.published_at is not None and d.published_at >= cutoff))
            and _visible(d, site)
        ]
        hits.sort(key=lambda x: (-x[0], x[1].url))
        now = self.corpus.reference_time.astimezone(UTC)
        return [
            SearchResult(
                url=d.url,
                title=d.title,
                snippet=d.snippet,
                provider=self.name,
                rank=i + 1,
                published_at=d.published_at,
                retrieved_at=now,
                query=query,
            )
            for i, (_s, d) in enumerate(hits[:limit])
        ]


class FixtureFetcher:
    def __init__(self, corpus: FixtureCorpus) -> None:
        self.corpus = corpus
        self.fetched: list[str] = []

    async def aclose(self) -> None:
        return None

    async def fetch(
        self, url: str, *, timeout_s: float, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        self.fetched.append(url)
        await anyio.lowlevel.checkpoint()
        doc = self.corpus.by_url.get(url)
        if doc is None:
            raise FetchError("http", "status 404", status=404)
        if doc.fail == "timeout":
            raise FetchError("timeout", "fixture timeout")
        if doc.fail == "http_500":
            raise FetchError("http", "status 500", status=500)
        if doc.fail == "blocked":
            raise FetchError("blocked", "fixture blocked destination")
        if doc.content_type in DOCUMENT_TYPES:  # binary documents keep their raw bytes
            body = doc.path.read_bytes()
            return FetchResult(url, url, 200, doc.content_type, "", len(body), body=body, head=body[:1024])
        raw = doc.path.read_bytes()
        text = raw.decode("utf-8", errors="replace")  # as the HTTP fetcher decodes
        return FetchResult(url, url, 200, doc.content_type, text, len(raw), head=raw[:1024])
