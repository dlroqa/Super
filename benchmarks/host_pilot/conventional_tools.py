"""Baseline A tool implementations shared by every model-driven harness.

``web_search`` and ``web_fetch`` use exactly what DRE uses: the same provider (fixture corpus or
SearXNG), the same SSRF-guarded fetcher and the same text extraction. Nothing is ranked,
deduplicated or compressed: the primary model decides what to search, what to open and what to
keep. ``web_fetch`` paginates extracted text with ``start_index`` / ``max_length`` (default 10000
characters, like common fetch tools).

Used by ``conventional_tools_server.py`` (MCP, Claude Code pilot) and by the Fireworks harness
(``benchmarks/fireworks_pilot``), so both conditions A run identical tool code.

Benchmark-only code: not part of the DRE package, never installed, never used in production.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from dre.config.settings import Settings  # noqa: E402
from dre.evidence.extraction import extract_document  # noqa: E402
from dre.orchestration.engine import ResearchEngine  # noqa: E402
from dre.retrieval.http import FetchError  # noqa: E402

SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "Search query"},
        "count": {"type": "integer", "minimum": 1, "maximum": 10, "default": 10},
    },
    "required": ["query"],
    "additionalProperties": False,
}
SEARCH_DESCRIPTION = "Search the web. Returns up to `count` results with title, url and snippet."
FETCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "url": {"type": "string"},
        "start_index": {"type": "integer", "minimum": 0, "default": 0},
        "max_length": {"type": "integer", "minimum": 500, "maximum": 50000, "default": 10000},
    },
    "required": ["url"],
    "additionalProperties": False,
}
FETCH_DESCRIPTION = (
    "Fetch a web page and return its main text content. Long pages are paginated: "
    "pass start_index to continue reading."
)


class ToolError(Exception):
    """A tool call that the model should see as an error result."""


async def web_search(engine: ResearchEngine, args: dict[str, Any]) -> str:
    q = str(args.get("query", "")).strip()
    if not q:
        raise ToolError("query is required")
    count = max(1, min(10, int(args.get("count", 10))))
    res = await engine.provider.search(
        q, freshness="any", language=None, region=None, limit=count, timeout_s=8
    )
    return json.dumps([{"title": r.title, "url": r.url, "snippet": r.snippet} for r in res])


async def web_fetch(engine: ResearchEngine, settings: Settings, args: dict[str, Any]) -> str:
    url = str(args.get("url", ""))
    start = max(0, int(args.get("start_index", 0)))
    length = max(500, min(50000, int(args.get("max_length", 10000))))
    try:
        r = await engine.fetcher.fetch(url, timeout_s=settings.defaults.scheduling.static_fetch_timeout_s)
        doc = await extract_document(
            r.text,
            url=r.final_url,
            content_type=r.content_type,
            max_parse_chars=settings.security.max_parse_chars,
            min_passage_chars=settings.defaults.min_passage_chars,
            max_passage_chars=settings.defaults.max_passage_chars,
        )
    except (FetchError, TimeoutError) as exc:
        raise ToolError(f"fetch failed: {exc}") from exc
    if doc is None:
        raise ToolError("no extractable text")
    body = f"Title: {doc.title}\nURL: {r.final_url}\n\n{doc.text}"
    chunk = body[start : start + length]
    if start + length < len(body):
        rest = len(body) - start - length
        chunk += f"\n\n<truncated: {rest} more characters; use start_index={start + length}>"
    return chunk
