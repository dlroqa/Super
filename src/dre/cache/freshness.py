"""Content-aware cache freshness (MASTER "Cache", REQ-CACHE-006).

Two independent bounds decide whether a cached document may be served:

1. **Content TTL** - how quickly *this kind of content* goes stale. The class is derived
   deterministically from the document itself (URL shape, publication date, extracted
   text), not from the request that happened to fetch it first. Suggested TTLs from the
   specification are the configurable defaults in ``config/cache.yaml``.
2. **Request max-age** - how fresh *this request* needs its evidence. ``freshness=day``
   never accepts a document fetched hours ago, even if another request cached it with a
   long TTL; objectives about volatile facts (prices, "today", "live", "latest") cap age
   further. A cached entry older than the request max-age is treated as stale and is
   revalidated (conditional ETag/Last-Modified request) or refetched - never silently
   served (REG-008).

The classifier is a heuristic: it is policy, not a statement about the page.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

CONTENT_CLASSES = (
    "live",
    "prices",
    "products",
    "news",
    "software_docs",
    "publications",
    "historical",
    "static",
    "default",
)

_DATE_PATH = re.compile(r"/(19|20)\d\d/(0?[1-9]|1[0-2])(/|$)")
_CURRENCY = re.compile(r"(?:[$€£¥]\s?\d|\d\s?(?:USD|EUR|GBP|JPY)\b)")
_PRICE_WORDS = re.compile(r"\b(price|prices|pricing|per month|per year|/mo\b|/month|billed|plan)\b", re.I)
_VOLATILE = re.compile(
    r"\b(price|prices|pricing|cost|costs|today|tonight|now|live|current|currently|latest|breaking|"
    r"score|scores|stock|weather|exchange rate|status|outage)\b",
    re.I,
)


def _path_has(path: str, *parts: str) -> bool:
    segs = [s for s in path.casefold().split("/") if s]
    return any(p in segs for p in parts)


def classify_document(
    url: str, title: str, text: str, published_at: datetime | None, *, now: datetime | None = None
) -> str:
    """Deterministic content class for TTL selection."""
    now = now or datetime.now(UTC)
    parts = urlsplit(url)
    host = (parts.hostname or "").casefold()
    path = parts.path.casefold()
    head = f"{title}\n{text[:4000]}"
    if _path_has(path, "live", "live-updates", "liveblog") or re.search(
        r"\blive (updates|blog)\b", title, re.I
    ):
        return "live"
    if _path_has(path, "pricing", "prices", "price", "plans") or (
        len(_CURRENCY.findall(head)) >= 2 and len(_PRICE_WORDS.findall(head)) >= 2
    ):
        return "prices"
    if _path_has(path, "product", "products", "item", "shop", "store", "p"):
        return "products"
    if (
        host.startswith(("docs.", "developer.", "developers.", "api."))
        or host.endswith(("readthedocs.io", "readthedocs.org"))
        or _path_has(path, "docs", "documentation", "reference", "manual", "api", "releases", "changelog")
    ):
        return "software_docs"
    if host in {"doi.org", "arxiv.org", "www.ncbi.nlm.nih.gov", "pubmed.ncbi.nlm.nih.gov"} or _path_has(
        path, "abs", "doi", "article", "articles", "paper", "papers"
    ):
        return "publications"
    if published_at is not None:
        age_days = (now - published_at).total_seconds() / 86400
        if age_days <= 7 or _DATE_PATH.search(path) or _path_has(path, "news"):
            return "news" if age_days <= 730 else "historical"
        if age_days > 730:
            return "historical"
    if _DATE_PATH.search(path) or _path_has(path, "news", "blog"):
        return "news"
    if path.endswith((".txt", ".pdf")) or host in {"www.rfc-editor.org", "datatracker.ietf.org"}:
        return "static"
    return "default"


def content_ttl(content_class: str, ttls: dict[str, float]) -> float:
    return float(ttls.get(content_class, ttls.get("default", 0.0)))


def request_max_age(
    freshness: str, objective: str, max_age_by_freshness: dict[str, float | None], volatile_max_age_s: float
) -> float | None:
    """Maximum acceptable age (seconds) of cached evidence for this request; None = unbounded."""
    cap = max_age_by_freshness.get(freshness)
    if _VOLATILE.search(objective):
        cap = volatile_max_age_s if cap is None else min(cap, volatile_max_age_s)
    return cap


def acceptable(fetched_at: float | None, now_s: float, max_age_s: float | None) -> bool:
    """A cached value is acceptable for the request when its age is within ``max_age_s``.

    Entries without a recorded fetch time are acceptable only when no cap applies.
    """
    if max_age_s is None:
        return True
    if fetched_at is None:
        return False
    return 0 <= now_s - fetched_at <= max_age_s
