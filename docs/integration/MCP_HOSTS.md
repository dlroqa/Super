# MCP host integration

Only the transports below are tested in CI (`ci / mcp-compliance`, using the official MCP Python SDK
client). Specific desktop/IDE hosts have **not** been tested yet; the configurations below follow the
standard MCP server configuration format and are provided as untested examples.

## stdio (local)

```json
{
  "mcpServers": {
    "dre": {
      "command": "dre-mcp",
      "args": ["--transport", "stdio"],
      "env": { "DRE_SEARXNG_URL": "http://127.0.0.1:8888" }
    }
  }
}
```

Logs are written to stderr only; stdout carries protocol messages.

## Streamable HTTP (local)

```bash
dre-mcp --transport streamable-http --port 8765   # http://127.0.0.1:8765/mcp
```

For non-loopback binding set `DRE_AUTH_TOKEN` (>= 24 chars); clients must send
`Authorization: Bearer <token>`. Add externally visible host names to `DRE_ALLOWED_HOSTS`
(comma-separated `host:port`, or `host:*`). Terminate TLS at a reverse proxy.

## Result shape and context use

- `structuredContent` always carries the evidence packet (matches `outputSchema`).
- Text content mirrors the packet as compact JSON by default (MCP backwards compatibility). Hosts that
  inject both text and structured content into the model context can set `DRE_MCP_TEXT_CONTENT=summary`
  so the text is a one-line summary and the packet is injected once.
- Pass `max_evidence_tokens` = remaining context allowance; the whole serialized result is kept within it.
  Without it the server uses a conservative default (3000, before a 5% safety margin).
- Check `status`, `coverage.unresolved_facts` and `limitations` before a bounded follow-up call.
