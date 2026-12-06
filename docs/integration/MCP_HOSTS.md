# MCP host integration

Two kinds of MCP client are tested in CI:

- `ci / mcp-compliance` uses the official MCP Python SDK client (in-process, stdio, Streamable
  HTTP, and protocol cancellation).
- `ci / host-interop` uses the **MCP Inspector CLI** (Node.js, version 2.18.0, pinned by
  [package-lock.json](../../tests/host_interop/package-lock.json)). It is an independent client
  that does not use the Python SDK.

A model-driven host has been verified: **Claude Code 2.1.337** (CLI, stdio), in an
owner-authorized local pilot on 2026-12-06 with 21 sessions
([HOST_PILOT.md](../benchmarks/HOST_PILOT.md)). That pilot used real model inference, which CI
cannot reproduce without credentials, so its evidence is the sanitized session records, not a CI
run. Other hosts (Claude Desktop, IDE agents and others) remain **PENDING**; the manual procedure
is at the end of this page.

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

- `structuredContent` carries the selected representation: the canonical evidence packet (default),
  or, with `--representation compact` / `DRE_REPRESENTATION=compact`, its `dre-compact/1` projection
  (ADR-0015). It always matches the advertised `outputSchema`. A result never carries both forms.
- Claude Code 2.1.337 gives the model `structuredContent` instead of the text content. The
  representation in `structuredContent` is therefore the one the model reads.
- Text content mirrors the packet as compact JSON by default (MCP backwards compatibility). Hosts that
  inject both text and structured content into the model context can set `DRE_MCP_TEXT_CONTENT=summary`
  so the text is a one-line summary and the packet is injected once.
- Pass `max_evidence_tokens` = remaining context allowance; the whole serialized result is kept within it.
  Without it the server uses a conservative default (3000, before a 5% safety margin).
- Check `status`, `coverage.unresolved_facts` and `limitations` before a bounded follow-up call.

## Host interoperability evidence

| Check | Inspector CLI (CI) | SDK client (CI) | Claude Code 2.1.337 (local pilot) | Other model-driven hosts |
|---|---|---|---|---|
| Discovery: one tool with input and output schemas, read-only annotation | yes (stdio, HTTP) | yes | yes: tool offered, MCP server `connected` | PENDING |
| Tool selection and objective construction by the model | n/a | n/a | yes: chose the tool in 9 of 9 objectives; added its own `queries` and `required_facts` | PENDING |
| Invocation and structured result (`structuredContent` validates as `EvidencePacket`) | yes | yes | yes: answers built from the packet; 9 of 9 correct | PENDING |
| Citations | `source_id` resolves | yes | yes: cited URLs grounded in the packet, 9 of 9 | PENDING |
| No duplicate injection | yes (`summary` mode) | yes | yes: the packet is sent once. Claude Code passes `structuredContent` to the model *instead of* the text content, in both text modes | PENDING |
| Unnecessary duplicate calls | n/a | n/a | 1 call in 8 of 9 objectives; 2 for the unanswerable one | PENDING |
| Incomplete evidence | n/a | n/a | yes: the unanswerable question was reported as insufficient | PENDING |
| Tool failure | yes (error results) | yes | yes: retried once, then reported the failure without answering from memory | PENDING |
| Context budgeting (`max_evidence_tokens` 512 and 1500) | yes | engine-level tests only | the model did not pass `max_evidence_tokens`; the server default applied | PENDING |
| Bearer token over Streamable HTTP; unauthenticated request rejected | yes | raw HTTP probe (401) | not tested (stdio only) | PENDING |
| Cancellation | no (the Inspector CLI cannot abandon a call) | yes (stdio, HTTP, live) | not tested | PENDING |

Reproduce the Inspector checks locally:

```bash
(cd tests/host_interop && npm ci --ignore-scripts)
uv run pytest tests/host_interop
```

## Claude Code setup (as used in the pilot)

```bash
cat > /tmp/dre-mcp.json <<'JSON'
{"mcpServers": {"research": {
  "command": "/path/to/repo/.venv/bin/python",
  "args": ["-m", "dre.transports.mcp_server", "--transport", "stdio",
           "--backend", "fixture", "--fixture-dir", "/path/to/repo/tests/fixtures/corpus", "--no-cache"],
  "env": {"PYTHONPATH": "/path/to/repo/src"}}}}
JSON
claude -p "When was Quillon 4.2 released? Cite sources." \
  --strict-mcp-config --mcp-config /tmp/dre-mcp.json --tools "" \
  --allowedTools mcp__research__dre_web_research --no-session-persistence --max-turns 8
```

For live research, use `--backend searxng` and set `"DRE_SEARXNG_URL"` in `env`. The MCP server
gets only the environment given in `env` plus what Claude Code passes. It exposes one read-only
tool, with no file, shell or network-administration capability, and over stdio it opens no
listening port. Run `benchmarks/host_pilot/run_host_pilot.py` to repeat the pilot with the same
isolation.

## Manual verification with another model-driven host (pending)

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
