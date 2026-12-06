# ADR-0002: SSRF validation at connect time

Kind: security-critical change. Status: accepted (2026-12-05).

## Decision

All web fetching uses `httpx` with a transport whose `httpcore` connection pool runs on
`GuardedNetworkBackend`. For each new TCP connection it resolves the host once, rejects the connection if
**any** resolved address is non-public, and dials the validated IP address. TLS still verifies the
certificate for the original hostname. URL-level policy (`validate_url`) runs before every request and
every redirect hop (redirects are followed manually). Proxy environment variables are ignored.

The only exception mechanism is `NetworkPolicy.trusted_endpoints` (exact `host:port` pairs), created
solely from administrator configuration for the search-provider client. It is never applied to page
fetching and never derived from caller input.

## Alternatives considered

- Pre-resolving and then letting the HTTP client resolve again: vulnerable to DNS rebinding.
- Rewriting URLs to IPs: breaks TLS SNI/certificate verification and virtual hosting.

## Consequences

Relies on the private attribute `httpx.AsyncHTTPTransport._pool`; mitigated by version pinning
(`httpx<0.30`, `httpcore<2`) and the security test suite, which exercises the real guarded transport.
