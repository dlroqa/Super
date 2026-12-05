# ADR-0001: MCP SDK 2.x low-level server with strict Pydantic validation

Kind: architecture decision. Status: accepted (2026-12-05).

## Context

The specification requires the official MCP Python SDK, one tool, typed input/output, structured
results and rejection of unknown fields. The current SDK is `mcp` 2.3.0 (PyPI, MIT), in which
`FastMCP` was renamed `MCPServer`. Inspection showed that `MCPServer`'s decorator-generated argument
model silently drops unknown arguments, and that in-process the low-level server does not enforce the
advertised input schema.

## Decision

Use `mcp.server.lowlevel.Server` with `on_list_tools`/`on_call_tool` handlers. The advertised
`inputSchema`/`outputSchema` are generated from `dre.contracts` (`additionalProperties: false`).
Every call is validated with `ResearchRequest.model_validate` (extra fields forbidden) inside the
adapter, independent of client or SDK behaviour. Invalid arguments return `isError: true` tool results
(so the model can self-correct); an unknown tool name raises a JSON-RPC `INVALID_PARAMS` error.

## Consequences

- One schema source for MCP, REST, SDK and CLI.
- `mcp>=2.3,<3` is pinned; a major SDK upgrade needs re-verification via the `mcp-compliance` job.
