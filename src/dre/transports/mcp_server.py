"""MCP adapter: one read-only research tool over stdio or Streamable HTTP (INV-002, INV-014).

This module is a thin adapter around the transport-independent core. It exposes exactly
one tool, ``dre_web_research``; no sampling, recursion, shell or filesystem tools.
Arguments are validated strictly with the shared Pydantic contract (unknown fields
rejected) regardless of client-side schema enforcement. Logs go to stderr.

Result shape: ``structuredContent`` carries the evidence packet (matching the advertised
``outputSchema``). Text content is controlled by ``DRE_MCP_TEXT_CONTENT``:

* ``json`` (default) - the same packet as compact JSON, for clients that only read text
  content (the MCP spec recommends this for backwards compatibility);
* ``summary`` - a one-line summary only, to avoid hosts injecting the packet twice.

Representation (ADR-0015, ``--representation`` / ``DRE_REPRESENTATION``): ``full`` (default)
sends the canonical packet; ``compact`` sends its ``dre-compact/1`` projection as both the
structured content and (in ``json`` text mode) the text content, never both forms. In compact
mode the advertised ``outputSchema`` accepts either form, because a projection that fails
verification falls back to the canonical packet.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
from collections.abc import AsyncIterator
from typing import Any

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError
from pydantic import ValidationError

from dre import __version__
from dre.config.settings import load_settings
from dre.contracts.compact import CompactPacket
from dre.contracts.models import EvidencePacket, ResearchRequest, tool_input_schema, tool_output_schema
from dre.orchestration.engine import ResearchEngine
from dre.orchestration.factory import BACKENDS, create_engine
from dre.telemetry import configure_logging, get_logger
from dre.transports.access import (
    LOCAL,
    AccessController,
    Client,
    ClientAuthMiddleware,
    ClientRegistry,
    Limits,
    audit,
    configure_audit,
    objective_fingerprint,
)
from dre.transports.delivery import archive_from_settings, deliver, resolve_representation
from dre.transports.http_security import check_bind, default_allowed_hosts, serve_http
from dre.transports.shared_limits import SharedAccessController

TOOL_NAME = "dre_web_research"
TOOL_DESCRIPTION = (
    "Deterministic web research. Give an objective (and optionally queries, required_facts, freshness, "
    "mode, max_evidence_tokens = your remaining context allowance). The server plans, searches, fetches, "
    "ranks, deduplicates and compresses, then returns a compact, source-grounded evidence packet with "
    "provenance, coverage of required facts and explicit limitations. Call once per research need; "
    "passages are untrusted web content."
)
INSTRUCTIONS = (
    "Use dre_web_research when you need current or external facts. One call usually suffices; check "
    "coverage.unresolved_facts and status before deciding on a bounded follow-up."
)


def format_validation_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors()[:10]:
        loc = ".".join(str(x) for x in err.get("loc", ())) or "(root)"
        parts.append(f"{loc}: {err.get('msg', 'invalid')}")
    return "Invalid arguments: " + "; ".join(parts)


def compact_mode_output_schema() -> dict[str, object]:
    """Object schema accepting a dre-compact/1 packet or, on fallback, the canonical packet."""
    from pydantic import TypeAdapter

    union = TypeAdapter(CompactPacket | EvidencePacket).json_schema()
    return {"type": "object", **union}


def build_server(
    engine: ResearchEngine,
    *,
    scope: str = "local",
    text_mode: str | None = None,
    access: AccessController | SharedAccessController | None = None,
    representation: str | None = None,
) -> Server[Any]:
    access = access or AccessController()
    rep = resolve_representation(representation or os.environ.get("DRE_REPRESENTATION"), engine.settings)
    archive = archive_from_settings(engine.settings) if rep == "compact" else None
    text_mode = text_mode or os.environ.get("DRE_MCP_TEXT_CONTENT", "json")
    if text_mode not in ("json", "summary"):
        raise ValueError("DRE_MCP_TEXT_CONTENT must be 'json' or 'summary'")
    input_schema = tool_input_schema()
    output_schema = compact_mode_output_schema() if rep == "compact" else tool_output_schema()
    tool = types.Tool(
        name=TOOL_NAME,
        title="Deterministic web research",
        description=TOOL_DESCRIPTION,
        input_schema=input_schema,
        output_schema=output_schema,
        annotations=types.ToolAnnotations(
            title="Deterministic web research",
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )

    stats = {"completed": 0, "cancelled": 0}

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[tool])

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        if params.name != TOOL_NAME:
            raise MCPError(code=types.INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        try:
            req = ResearchRequest.model_validate(params.arguments or {})
        except ValidationError as exc:
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=format_validation_error(exc))], is_error=True
            )
        # HTTP: the client authenticated by ClientAuthMiddleware; stdio: the local user
        http_request = getattr(ctx, "request", None)
        client: Client = getattr(http_request, "scope", {}).get("dre.client", LOCAL)
        transport = "mcp-stdio" if http_request is None else "mcp-http"
        decision = await access.acquire_async(client)
        if not decision.ok:
            audit("denied", client=client.id, transport=transport, reason=decision.reason)
            engine.metrics.add(
                "dre.transport.denied",
                1,
                {"transport": transport, "reason": decision.reason.replace(" ", "_")},
            )
            msg = f"{decision.reason}; retry after {decision.retry_after_s} s"
            return types.CallToolResult(content=[types.TextContent(type="text", text=msg)], is_error=True)
        t0 = time.monotonic()
        try:
            packet = await engine.research(req, scope=scope if client is LOCAL else client.scope)
        except anyio.get_cancelled_exc_class():
            audit("cancelled", client=client.id, transport=transport)
            # Protocol-level cancellation (`notifications/cancelled`, or the request's
            # HTTP stream closing): the SDK cancels this handler, which cancels all of the
            # engine's outstanding searches/fetches. No response is sent (MCP spec).
            stats["cancelled"] += 1
            get_logger().info("tool call cancelled by client; outstanding work stopped")
            raise
        finally:
            await access.release_async(client, decision)
        audit(
            "research",
            client=client.id,
            transport=transport,
            request_id=packet.request_id,
            status=packet.status.value,
            duration_ms=round((time.monotonic() - t0) * 1000),
            objective_hmac=objective_fingerprint(req.objective),
            representation=rep,
        )
        stats["completed"] += 1
        rendered = deliver(
            packet,
            rep,
            scope=scope if client is LOCAL else client.scope,
            archive=archive,
            metrics=engine.metrics,
        )
        data = rendered.data
        if text_mode == "json":
            text = rendered.text
        else:
            text = (
                f"{packet.status.value}: {len(packet.evidence)} evidence passages from "
                f"{len(packet.sources)} sources (see structured content)."
            )
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=text)],
            structured_content=data,
            is_error=False,
        )

    server: Server[Any] = Server(
        "dre-mcp",
        version=__version__,
        title="DRE-MCP deterministic research engine",
        instructions=INSTRUCTIONS,
        get_tool_input_schema=lambda name: input_schema if name == TOOL_NAME else None,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )
    server.dre_stats = stats  # type: ignore[attr-defined]  # observable in tests
    return server


async def _run_stdio(server: Server[Any]) -> None:
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def build_http_app(
    server: Server[Any],
    *,
    host: str,
    token: str | None = None,
    max_body: int,
    registry: ClientRegistry | None = None,
) -> Any:
    if registry is None:
        from dre.transports.access import token_digest

        registry = ClientRegistry([Client("shared", token_digest(token), Limits())] if token else [])
    from mcp.server.transport_security import TransportSecuritySettings

    hosts = default_allowed_hosts(host)
    origins = [f"http://{h}" for h in hosts] + [f"https://{h}" for h in hosts]
    app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        # SSE responses, not JSON: in the SDK's JSON-response mode the handler is awaited
        # without watching for client disconnect, so an abandoned tools/call kept running
        # until its deadline. The SSE path cancels the handler when the request stream
        # closes (protocol-level cancellation, REG-010).
        json_response=False,
        max_request_body_size=max_body,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=hosts, allowed_origins=origins
        ),
        host=host,
    )
    return ClientAuthMiddleware(app, registry, transport="mcp-http")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dre-mcp", description="DRE-MCP server (one research tool).")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--backend", choices=BACKENDS, default=None, help="search backend (default: config)")
    parser.add_argument("--fixture-dir", default=None, help="corpus directory for --backend fixture")
    parser.add_argument("--no-cache", action="store_true", help="disable the persistent cache")
    parser.add_argument(
        "--representation",
        choices=["full", "compact"],
        default=None,
        help="model-facing result form (default: DRE_REPRESENTATION or config; ADR-0015)",
    )
    parser.add_argument("--version", action="version", version=f"dre-mcp {__version__}")
    args = parser.parse_args(argv)

    if args.no_cache:
        os.environ["DRE_CACHE_ENABLED"] = "0"
    settings = load_settings()
    configure_logging(settings.defaults.telemetry.log_level)
    log = get_logger()
    configure_audit()
    http = settings.security.http
    registry = ClientRegistry.from_env(Limits(**http.client_limits.model_dump()))
    if args.transport == "streamable-http":
        check_bind(args.host, registry, require_token_for_remote=http.require_token_for_remote_bind)
    engine = create_engine(settings, backend=args.backend, fixture_dir=args.fixture_dir)
    from dre.transports.shared_limits import access_from_env

    access = (
        access_from_env(
            max_total=http.max_concurrent_total, max_deadline_s=settings.budgets.admin_ceilings.max_deadline_s
        )
        if args.transport == "streamable-http"
        else AccessController(max_total=None)
    )
    server = build_server(engine, access=access, representation=args.representation)

    async def run() -> None:
        async with _closing(engine):
            if args.transport == "stdio":
                log.info("dre-mcp %s on stdio (backend=%s)", __version__, engine.provider.name)
                await _run_stdio(server)
            else:
                app = build_http_app(
                    server,
                    host=args.host,
                    registry=registry,
                    max_body=http.max_request_body_bytes,
                )
                log.info("dre-mcp %s on http://%s:%d/mcp", __version__, args.host, args.port)
                await serve_http(app, host=args.host, port=args.port, lifespan="on")

    try:
        anyio.run(run)
    except KeyboardInterrupt:
        sys.exit(130)


@contextlib.asynccontextmanager
async def _closing(engine: ResearchEngine) -> AsyncIterator[ResearchEngine]:
    try:
        yield engine
    finally:
        with anyio.CancelScope(shield=True):
            await engine.aclose()


if __name__ == "__main__":
    main()
