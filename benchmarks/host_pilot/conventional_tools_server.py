"""Baseline A tools for the model-driven pilot: conventional ``web_search`` and ``web_fetch``.

A model-controlled research loop needs ordinary search and fetch tools. To compare like with
like, these use exactly what DRE uses: the same provider (fixture corpus or SearXNG), the same
SSRF-guarded fetcher and the same text extraction. Nothing is ranked, deduplicated or
compressed: the primary model decides what to search, what to open and what to keep.

``web_fetch`` returns the extracted page text, paginated with ``start_index`` / ``max_length``
(default 10000 characters, like common fetch tools), so the model can read a whole page.
Timing per tool call is appended to ``$PILOT_TOOL_LOG`` (JSON lines) when set.

The tool logic lives in ``conventional_tools.py`` (shared with the Fireworks harness).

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

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conventional_tools import (  # noqa: E402
    FETCH_DESCRIPTION,
    FETCH_SCHEMA,
    SEARCH_DESCRIPTION,
    SEARCH_SCHEMA,
    ToolError,
    web_fetch,
    web_search,
)

from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

SEARCH = types.Tool(
    name="web_search",
    description=SEARCH_DESCRIPTION,
    input_schema=SEARCH_SCHEMA,
    annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=True),
)
FETCH = types.Tool(
    name="web_fetch",
    description=FETCH_DESCRIPTION,
    input_schema=FETCH_SCHEMA,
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

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[SEARCH, FETCH])

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        a = params.arguments or {}
        t0 = time.perf_counter()
        try:
            if params.name == "web_search":
                text = await web_search(engine, a)
            elif params.name == "web_fetch":
                text = await web_fetch(engine, settings, a)
            else:
                raise MCPError(code=types.INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        except ToolError as exc:
            if params.name == "web_fetch":
                log(
                    {
                        "tool": "web_fetch",
                        "ms": round((time.perf_counter() - t0) * 1000, 1),
                        "error": f"{exc}",
                    }
                )
            return _err(str(exc))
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
