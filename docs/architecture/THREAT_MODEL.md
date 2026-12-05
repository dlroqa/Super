# Threat model

Scope: DRE-MCP v0.1 (this branch). Foundational protections are implemented; production
hardening (multi-tenant authz, audit, abuse controls) is Phase 6 and **not** done. No public
deployment is supported until Phase 6 security gates pass.

## Assets

- Host/user research objectives and queries (may be private)
- Server credentials (`DRE_AUTH_TOKEN`, `SEARXNG_SECRET`)
- The network position of the DRE host (internal services, cloud metadata endpoints)
- Integrity of evidence returned to the host model

## Trust boundaries

1. Host/MCP client -> DRE adapter (authenticated by bearer token for HTTP when remote)
2. DRE -> search provider (administrator-trusted endpoint)
3. DRE -> arbitrary web servers (untrusted)
4. Web content -> host model context (untrusted data)

## Threats and mitigations

| ID | Threat | Mitigation (implemented) | Residual / planned |
|---|---|---|---|
| T1 | SSRF to internal services or cloud metadata via search results or redirects | URL policy (scheme/port/credentials/local names/IP literals incl. obfuscated forms); connect-time DNS validation of **every** resolved address; validated IP is dialed; every redirect hop re-validated; unix sockets refused; proxies from environment ignored | IPv6 transition ranges beyond the listed set; browser subrequests (no browser yet) |
| T2 | DNS rebinding between check and connect | Resolution and dial happen together in `GuardedNetworkBackend`; no second lookup | - |
| T3 | Resource exhaustion (huge pages, gzip bombs, slowloris, endless redirects) | Content-length and streamed wire-byte caps, decompressed-size cap, parser input cap, timeouts, redirect limit, global/per-domain concurrency, per-request budgets and deadline | Per-client rate limiting (Phase 6) |
| T4 | Prompt injection in web content | Pipeline is fixed code; content cannot alter config/budgets/credentials; heuristic filter drops instruction-like passages; packet carries an untrusted-content notice | Heuristics are bypassable: hosts must still treat evidence as data |
| T5 | Unauthenticated remote use of HTTP transports | Loopback bind by default; non-loopback bind refused without a >= 24 char bearer token; constant-time comparison; Host/Origin allow-list (DNS-rebinding protection) | OAuth / per-tenant authz, TLS termination guidance only (reverse proxy) |
| T6 | Cross-tenant leakage via cache | Search cache keys include the tenant scope (derived from the credential hash); document cache holds public pages only and never query text | True multi-tenant isolation and per-tenant quotas (Phase 6) |
| T7 | Secret leakage in logs/errors | Logs to stderr; query text redaction helper; validation errors return field paths only; tokens never logged | Structured audit logging (Phase 6) |
| T8 | Evidence tampering / fabricated facts | Extractive-only compression; integrity verification (verbatim segments, no new numerals); content hashes per source | - |
| T9 | Supply chain | Locked dependencies (`uv.lock`), SHA-pinned actions, pinned container base digest, `pip-audit` and `bandit` in CI, Dependabot | SBOM / signed releases (Phase 7) |

Passing tests is not proof of security (MASTER_SPECIFICATION).
