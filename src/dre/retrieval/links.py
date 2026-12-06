"""Bounded outbound-link extraction for citation lineage (ADR-0020, V04 §13).

Secondary pages often cite the primary source they paraphrase: a blog post about HTTP 429
links to RFC 6585, a review links to the product's documentation. Those citations are a
deterministic discovery path to authoritative sources whose domain is unrelated to the
subject's name.

Only ``<a href>`` in the fetched HTML is read: never scripts, forms or meta refreshes.
The result is a candidate list. Nothing is fetched here, and every cited URL later goes
through the same ranking, budget and SSRF-guarded fetch path as any search result.
"""

from __future__ import annotations

import logging
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from dre.ranking.scoring import canonical_url

MAX_LINKS_PER_PAGE = 64
MAX_ANCHOR_CHARS = 160
MAX_SCAN_CHARS = 400_000


class _Links(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "template", "noscript"):
            self._skip += 1
        elif tag == "a" and self._skip == 0 and len(self.links) < MAX_LINKS_PER_PAGE:
            href = dict(attrs).get("href")
            if href:
                self._href, self._text = href.strip(), []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "template", "noscript"):
            self._skip = max(0, self._skip - 1)
        elif tag == "a" and self._href is not None:
            anchor = " ".join("".join(self._text).split())[:MAX_ANCHOR_CHARS]
            self.links.append((self._href, anchor))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._href is not None and sum(map(len, self._text)) < MAX_ANCHOR_CHARS:
            self._text.append(data)


def outbound_links(html: str, page_url: str) -> list[tuple[str, str]]:
    """Return up to ``MAX_LINKS_PER_PAGE`` (canonical URL, anchor text) to *other* hosts.

    http(s) only; fragments dropped; first occurrence wins; stable document order.
    """
    p = _Links(page_url)
    try:
        p.feed(html[:MAX_SCAN_CHARS])
        p.close()
    except Exception as exc:  # malformed markup: keep the links parsed so far
        logging.getLogger("dre").debug("link extraction stopped: %s", type(exc).__name__)
    own = (urlsplit(page_url).hostname or "").casefold()
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for href, anchor in p.links:
        try:
            absolute = urljoin(page_url, href)
            parts = urlsplit(absolute)
        except ValueError:
            continue
        host = (parts.hostname or "").casefold()
        if parts.scheme not in ("http", "https") or not host or host == own:
            continue
        if parts.username or parts.password:
            continue
        cu = canonical_url(absolute)
        if cu in seen:
            continue
        seen.add(cu)
        out.append((cu, anchor))
    return out
