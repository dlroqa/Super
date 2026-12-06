"""Baseline A tools for the model-driven pilot: conventional ``web_search`` and ``web_fetch``.

A model-controlled research loop needs ordinary search and fetch tools. To compare like with
like, these use exactly what DRE uses: the same provider (fixture corpus or SearXNG), the same
SSRF-guarded fetcher and the same text extraction. Nothing is ranked, deduplicated or
compressed: the primary model decides what to search, what to open and what to keep.

``web_fetch`` returns the extracted page text, paginated with ``start_index`` / ``max_length``
(default 10000 characters, like common fetch tools), so the model can read a whole page.
Timing per tool call is appended to ``$PILOT_TOOL_LOG`` (JSON lines) when set.

Benchmark-only code: not part of the DRE package, never installed, never used in production.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from dre.config.settings import load_settings  # noqa: E402
from dre.evidence.extraction import extract_document  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.retrieval.http import FetchError  # noqa: E402

SEARCH = types.Tool(
    name="web_search",
    description="Search the web. Returns up to `count` results with title, url and snippet.",
    input_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "count": {"type": "integer", "minimum": 1, "maximum": 10, "default": 10},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
    annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=True),
)
FETCH = types.Tool(
    name="web_fetch",
    description=(
        "Fetch a web page and return its main text content. Long pages are paginated: "
        "pass start_index to continue reading."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "start_index": {"type": "integer", "minimum": 0, "default": 0},
            "max_length": {"type": "integer", "minimum": 500, "maximum": 50000, "default": 10000},
        },
        "required": ["url"],
        "additionalProperties": False,
    },
    annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=True),
)


def log(rec: dict[str, Any]) -> None:
    path = os.environ.get("PILOT_TOOL_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["fixture", "searxng"], default="fixture")
    ap.add_argument("--fixture-dir", default=str(REPO / "tests/fixtures/corpus"))
    args = ap.parse_args()
    settings = load_settings(REPO / "config", cache__enabled=False)
    kw: dict[str, Any] = {"fixture_dir": args.fixture_dir} if args.backend == "fixture" else {}
    engine = create_engine(settings, backend=args.backend, **kw)
    fetch_timeout = settings.defaults.scheduling.static_fetch_timeout_s

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[SEARCH, FETCH])

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        a = params.arguments or {}
        t0 = time.perf_counter()
        if params.name == "web_search":
            q = str(a.get("query", "")).strip()
            if not q:
                return _err("query is required")
            count = max(1, min(10, int(a.get("count", 10))))
            res = await engine.provider.search(
                q, freshness="any", language=None, region=None, limit=count, timeout_s=8
            )
            text = json.dumps([{"title": r.title, "url": r.url, "snippet": r.snippet} for r in res])
        elif params.name == "web_fetch":
            url = str(a.get("url", ""))
            start = max(0, int(a.get("start_index", 0)))
            length = max(500, min(50000, int(a.get("max_length", 10000))))
            try:
                r = await engine.fetcher.fetch(url, timeout_s=fetch_timeout)
                doc = await extract_document(
                    r.text,
                    url=r.final_url,
                    content_type=r.content_type,
                    max_parse_chars=settings.security.max_parse_chars,
                    min_passage_chars=settings.defaults.min_passage_chars,
                    max_passage_chars=settings.defaults.max_passage_chars,
                )
            except (FetchError, TimeoutError) as exc:
                log(
                    {
                        "tool": "web_fetch",
                        "ms": round((time.perf_counter() - t0) * 1000, 1),
                        "error": f"{exc}",
                    }
                )
                return _err(f"fetch failed: {exc}")
            if doc is None:
                return _err("no extractable text")
            body = f"Title: {doc.title}\nURL: {r.final_url}\n\n{doc.text}"
            chunk = body[start : start + length]
            if start + length < len(body):
                rest = len(body) - start - length
                chunk += f"\n\n<truncated: {rest} more characters; use start_index={start + length}>"
            text = chunk
        else:
            raise MCPError(code=types.INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        log({"tool": params.name, "ms": round((time.perf_counter() - t0) * 1000, 1), "chars": len(text)})
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=False)

    server: Server[Any] = Server(
        "conventional-web-tools", version="0", on_list_tools=list_tools, on_call_tool=call_tool
    )

    async def run() -> None:
        from mcp.server.stdio import stdio_server

        try:
            async with stdio_server() as (rs, ws):
                await server.run(rs, ws, server.create_initialization_options())
        finally:
            with anyio.CancelScope(shield=True):
                await engine.aclose()

    anyio.run(run)


def _err(msg: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=msg)], is_error=True)


if __name__ == "__main__":
    main()
