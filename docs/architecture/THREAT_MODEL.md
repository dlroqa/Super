# Threat model

Scope: DRE-MCP v0.1, updated for v0.5 in the [v0.5 security review](SECURITY_REVIEW_V05.md)
(2026-12-08). Foundational protections are implemented. Opt-in hardening exists: OIDC, shared
limits, a tamper-evident audit chain with retention, parser isolation and a sandbox. **No public
deployment is supported**, and no independent penetration test has been performed.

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
5. Documents -> parsers (untrusted bytes; isolated workers, Linux sandbox; v0.4/v0.5)
6. DRE -> identity provider JWKS (operator-configured issuer; v0.5, ADR-0027)
7. DRE <-> shared-limits backend (operator-configured Valkey/Redis; replies parsed as untrusted; v0.5, ADR-0028)
8. Source tree -> build artifacts (release mechanics; nothing published; v0.5)

## Threats and mitigations

| ID | Threat | Mitigation (implemented) | Residual / planned |
|---|---|---|---|
| T1 | SSRF to internal services or cloud metadata via search results or redirects | URL policy (scheme/port/credentials/local names incl. trailing-dot forms/percent-encoded hosts/IP literals incl. obfuscated forms; IPv6 ULA, link-local, deprecated site-local `fec0::/10`, NAT64, 6to4, Teredo and IPv4-mapped forms); connect-time DNS validation of **every** resolved address; validated IP is dialed; every redirect hop re-validated; unix sockets refused; proxies from environment ignored | IPv6 transition ranges beyond the listed set; browser subrequests (no browser yet) |
| T2 | DNS rebinding between check and connect | Resolution and dial happen together in `GuardedNetworkBackend`; no second lookup | - |
| T3 | Resource exhaustion (huge pages, gzip bombs, slowloris, endless redirects) | Content-length and streamed wire-byte caps, decompressed-size cap, parser input cap, timeouts, redirect limit, global/per-domain concurrency, per-request budgets and deadline | v0.5: optional shared limits across instances (ADR-0028), fail-closed by default. CPU-heavy HTML in `off` mode is bounded only cooperatively (SECURITY_REVIEW_V05 finding 3) |
| T4 | Prompt injection in web content | Pipeline is fixed code; content cannot alter config/budgets/credentials; heuristic filter drops instruction-like passages; packet carries an untrusted-content notice | Heuristics are bypassable: hosts must still treat evidence as data |
| T5 | Unauthenticated remote use of HTTP transports | Loopback bind by default; non-loopback bind refused without credentials. Per-client bearer tokens are registered by SHA-256 only (`DRE_CLIENTS_FILE`) and compared in constant time against every hash; the legacy shared `DRE_AUTH_TOKEN` needs >= 24 characters. Per-client rate limit, concurrency and daily quota. Host/Origin allow-list (DNS-rebinding protection) | **Not production security**: static tokens never expire. v0.5 adds an optional OIDC resource server (ADR-0027) with no introspection or revocation before `exp`. No role-based authorization; TLS only via a reverse proxy (ADR-0010) |
| T6 | Cross-tenant leakage via cache | Each client has its own cache scope (`client:<id>`) for search results; the document cache holds public pages only and never query text | One process serves all clients: no OS-level or storage-level tenant separation |
| T7 | Secret leakage in logs/errors | Logs to stderr; query text redaction helper; validation errors return field paths only; tokens never logged | Audit log (JSON lines, `dre.audit`, optional `DRE_AUDIT_LOG` file): authentication failures, denials, research start/outcome per client; objectives only as SHA-256 prefix; tokens never. v0.4/v0.5: opt-in HMAC chain and bounded retention, verifiable after expiry; tail truncation needs an external anchor |
| T8 | Evidence tampering / fabricated facts | Extractive-only compression; integrity verification (verbatim segments, no new numerals); content hashes per source | - |
| T9 | Supply chain | Locked dependencies (`uv.lock`), SHA-pinned actions, pinned container base digest, `pip-audit` and `bandit` in CI, Dependabot | v0.5: reproducible-build check and CycloneDX SBOM in CI, nothing uploaded. No signing or provenance until a release is authorized |

| T10 | Hostile documents (bombs, traversal, XXE, parser crashes, CPU/memory) | Format allow-list off by default; signature routing; caps before and during parsing; workers with CPU/memory/descriptor limits and a Linux seccomp sandbox; seeded fuzzing in CI (DOCUMENT_FORMATS) | macOS/Windows weaker; HTML in-process by default |
| T11 | Forged or confused tokens; JWKS abuse | Exact issuer match; asymmetric algorithms tied to key type; required claims; bounded HTTPS JWKS without redirects; refresh rate-limited | Operator trusts the configured issuer; tested with local keys only |
| T12 | Hostile or wrong shared-limits backend | Atomic script, leases with TTL, outage policies; replies bounded and validated (REG-034); `rediss://` supported | Backend trusted for counts; single shared failure point |

Passing tests is not proof of security (MASTER_SPECIFICATION).

## Audit 2026-12-05

Reviewed SSRF (redirects, DNS rebinding, IPv4/IPv6, actual destination), the injection filter and
remote HTTP auth. Findings fixed with regression tests: REG-005 (filter removed legitimate
technical text), REG-009 (syntactic URL checks accepted trailing-dot and percent-encoded hosts and
`fec0::/10`; the connect-time check already blocked the resolved destinations, so no bypass was
possible), REG-010 (abandoned MCP HTTP calls were not cancelled, so a client could keep server work
running until the deadline). No finding changed a security boundary. The live workflow re-checks
that metadata, loopback, trailing-dot and IPv4-mapped destinations are refused from a real runner.
