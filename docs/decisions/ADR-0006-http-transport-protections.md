# ADR-0006: HTTP transport protections

Kind: security-critical change. Status: accepted (2026-12-05).

- `dre serve` (REST) and `dre-mcp --transport streamable-http` bind to 127.0.0.1 by default.
- Binding to a non-loopback address is refused unless `DRE_AUTH_TOKEN` (>= 24 characters) is set; every
  HTTP request then requires `Authorization: Bearer <token>` (constant-time compare). `/healthz` is exempt.
- Host-header allow-listing (DNS-rebinding protection): loopback names plus `DRE_ALLOWED_HOSTS`.
- TLS is expected to be terminated by a reverse proxy; DRE does not serve TLS itself.
- The cache tenant scope is derived from a hash of the credential, never the secret itself.

This is a foundational control, not full multi-tenant authorization (Phase 6, REQ-SEC-012).
