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
| T1 | SSRF to internal services or cloud metadata via search results or redirects | URL policy (scheme/port/credentials/local names incl. trailing-dot forms/percent-encoded hosts/IP literals incl. obfuscated forms; IPv6 ULA, link-local, deprecated site-local `fec0::/10`, NAT64, 6to4, Teredo and IPv4-mapped forms); connect-time DNS validation of **every** resolved address; validated IP is dialed; every redirect hop re-validated; unix sockets refused; proxies from environment ignored | IPv6 transition ranges beyond the listed set; browser subrequests (no browser yet) |
| T2 | DNS rebinding between check and connect | Resolution and dial happen together in `GuardedNetworkBackend`; no second lookup | - |
| T3 | Resource exhaustion (huge pages, gzip bombs, slowloris, endless redirects) | Content-length and streamed wire-byte caps, decompressed-size cap, parser input cap, timeouts, redirect limit, global/per-domain concurrency, per-request budgets and deadline | Per-client rate limiting (Phase 6) |
| T4 | Prompt injection in web content | Pipeline is fixed code; content cannot alter config/budgets/credentials; heuristic filter drops instruction-like passages; packet carries an untrusted-content notice | Heuristics are bypassable: hosts must still treat evidence as data |
| T5 | Unauthenticated remote use of HTTP transports | Loopback bind by default; non-loopback bind refused without a >= 24 char bearer token; constant-time comparison; Host/Origin allow-list (DNS-rebinding protection) | **Not production security**: single shared static token (no per-client identity, rotation, revocation, OAuth/OIDC, per-tenant authz, rate limits or audit); TLS only via a reverse proxy (Phase 6) |
| T6 | Cross-tenant leakage via cache | Search cache keys include the tenant scope (derived from the credential hash); document cache holds public pages only and never query text | True multi-tenant isolation and per-tenant quotas (Phase 6) |
| T7 | Secret leakage in logs/errors | Logs to stderr; query text redaction helper; validation errors return field paths only; tokens never logged | Structured audit logging (Phase 6) |
| T8 | Evidence tampering / fabricated facts | Extractive-only compression; integrity verification (verbatim segments, no new numerals); content hashes per source | - |
| T9 | Supply chain | Locked dependencies (`uv.lock`), SHA-pinned actions, pinned container base digest, `pip-audit` and `bandit` in CI, Dependabot | SBOM / signed releases (Phase 7) |

Passing tests is not proof of security (MASTER_SPECIFICATION).

## Audit 2026-12-05

Reviewed SSRF (redirects, DNS rebinding, IPv4/IPv6, actual destination), the injection filter and
remote HTTP auth. Findings fixed with regression tests: REG-005 (filter removed legitimate
technical text), REG-009 (syntactic URL checks accepted trailing-dot and percent-encoded hosts and
`fec0::/10`; the connect-time check already blocked the resolved destinations, so no bypass was
possible), REG-010 (abandoned MCP HTTP calls were not cancelled, so a client could keep server work
running until the deadline). No finding changed a security boundary. The live workflow re-checks
that metadata, loopback, trailing-dot and IPv4-mapped destinations are refused from a real runner.
