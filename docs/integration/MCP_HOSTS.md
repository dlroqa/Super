# MCP host integration

Two kinds of MCP client are tested in CI:

- `ci / mcp-compliance` uses the official MCP Python SDK client (in-process, stdio, Streamable
  HTTP, and protocol cancellation).
- `ci / host-interop` uses the **MCP Inspector CLI** (Node.js, version 2.18.0, pinned by
  [package-lock.json](../../tests/host_interop/package-lock.json)). It is an independent client
  that does not use the Python SDK.

Model-driven desktop and IDE hosts (Claude Desktop, Claude Code, IDE agents) have **not** been
verified. Verification with one is **PENDING**: it needs an account and generative inference,
which this project does not run without owner authorization. The configurations below follow the
standard MCP server configuration format. To verify a host yourself, see the manual procedure at
the end of this page.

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

## Host interoperability evidence

| Check | Inspector CLI (CI) | SDK client (CI) | Model-driven host |
|---|---|---|---|
| Discovery: one tool with input and output schemas, read-only annotation | yes (stdio, HTTP) | yes | PENDING |
| Invocation and structured result (`structuredContent` validates as `EvidencePacket`) | yes | yes | PENDING |
| Citations: every `source_id` resolves to a source | yes | yes | PENDING |
| No duplicate injection (`DRE_MCP_TEXT_CONTENT=summary`) | yes | yes | PENDING |
| Context budgeting (`max_evidence_tokens` 512 and 1500) | yes | engine-level tests only | PENDING |
| Errors: missing argument, unknown field, unknown tool | yes | yes | PENDING |
| Bearer token over Streamable HTTP; unauthenticated request rejected | yes | raw HTTP probe (401) | PENDING |
| Cancellation | no (the Inspector CLI cannot abandon a call) | yes (stdio, HTTP, live) | PENDING |

Reproduce the Inspector checks locally:

```bash
(cd tests/host_interop && npm ci --ignore-scripts)
uv run pytest tests/host_interop
```

## Manual verification with a model-driven host (pending)

1. Register DRE with the host. Use the stdio configuration above and add
   `"DRE_MCP_TEXT_CONTENT": "summary"` to `env`, and use the fixture backend
   (`--backend fixture --fixture-dir tests/fixtures/corpus`) so that results are deterministic.
2. Ask: "When was Quillon 4.2 released and how much did it reduce memory use?".
3. Record the following.
   - Discovery: the host lists exactly one tool, `dre_web_research`.
   - Invocation: the host calls the tool once, not repeatedly.
   - Consumption: the answer states 3 June 2025 and 18%, citing `docs.quillon.example`.
   - Duplicate injection: the host's context or transcript shows the packet once.
   - Context budgeting: whether the host passes `max_evidence_tokens`.
   - Cancellation: stop the request mid-call; the server log shows "tool call cancelled by client".
   - Errors: ask the host to call the tool with no objective; it must surface the validation error.
4. Record the host name and version, the date and the results in IMPLEMENTATION_STATUS.md. Only
   then may this page mark the host as verified.
