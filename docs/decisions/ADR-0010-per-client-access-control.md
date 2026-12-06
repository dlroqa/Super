# ADR-0010: Per-client identity, limits, quotas and audit logging

- Status: accepted
- Date: 2026-12-05
- Kind: security-critical change (Phase 6, REQ-SEC-009, REQ-SEC-012, REQ-IF-010)

## Context

Remote HTTP use relied on one shared bearer token (ADR-0006). That gave no per-client identity,
limits, quotas or audit trail, and every client shared one cache scope.

## Decision

The adapter layer adds `src/dre/transports/access.py`. The core receives only a cache scope,
never a credential (INV-004).

- **Registry.** `DRE_CLIENTS_FILE` (YAML or JSON) lists clients by `id` and `token_sha256`.
  - A plaintext `token` key, unknown keys, reserved ids (`local`, `shared`), duplicate ids,
    shared tokens and malformed hashes are rejected at startup.
  - A presented token is hashed and compared in constant time against every registered hash,
    with no early exit.
  - Without a clients file, `DRE_AUTH_TOKEN` becomes one client, `shared`, which keeps
    compatibility with ADR-0006.
- **Isolation.** Each client's research runs in the cache scope `client:<id>`. Public document
  cache entries are still shared, as they contain no query text.
- **Limits.** Each client has a token-bucket rate limit, a concurrent-call limit and a daily
  quota (UTC day). Defaults are in `config/security.yaml` (`http.client_limits`) and can be
  overridden per client.
  - REST answers `429` with `Retry-After`. MCP returns a tool error stating the reason and the
    wait. Both responses are audited.
  - The global REST concurrency cap remains.
- **Audit.** The `dre.audit` logger writes JSON lines, optionally to the file in `DRE_AUDIT_LOG`.
  - Events: `auth_failed` (with path and peer address; sampled per peer since the 2026-12 review), `denied` (with the reason), `research`
    (request id, status, duration and a 12-character SHA-256 prefix of the objective), and
    `cancelled`.
  - Tokens and objective text are never written.
- **stdio** runs as the local user with no limits. It is a single-user local process.

## Not provided (still not production multi-tenant security)

- OAuth/OIDC, token expiry, and rotation or revocation without a restart.
- Role-based authorization. Every client may call the one read-only tool.
- Limits shared between processes or replicas. Limits are in memory and reset on restart.
- Audit retention, shipping or tamper evidence.
- TLS, which must be terminated by a reverse proxy.
- OS-level tenant separation. One process serves every client.
- Browser isolation is not applicable, because no browser is used (REQ-SEC-005 stays
  NOT_STARTED until Phase 5 adds one).

## Verification

[tests/security/test_access_control.py](../../tests/security/test_access_control.py) covers:

- registry validation and hash-only storage;
- constant-time multi-client authentication;
- burst, refill, concurrency and quota rollover with an injected clock;
- REST, end to end: per-client 429, isolation of the second client's cache scope, and an audit
  log that contains no tokens or objectives;
- MCP Streamable HTTP, end to end in a subprocess: per-client rate limit and a JSON audit file.

## Amendment (2026-12-06, security review)

Changes from the [security review](../architecture/SECURITY_REVIEW_2026-12.md):

- The research record's `objective_sha256` became `objective_hmac`, a keyed HMAC (`DRE_AUDIT_KEY`
  or a random per-process key). An unkeyed hash let a log reader confirm guessed objectives.
- Authentication failures are sampled per peer (`auth_failed_suppressed`).
- A cross-client concurrency cap (`security.http.max_concurrent_total`) now applies to MCP HTTP
  as well as REST.
- The bearer scheme is case-insensitive.
