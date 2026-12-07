# ADR-0027: Optional OAuth 2.1 / OIDC resource server for the HTTP transports

- Status: **accepted** (implemented; CI verified on `3558c8e`: ci 47920701806, documentation 47920701659)
- Date: 2026-12-07
- Requirements: REQ-IF-010 (remote authentication/authorization), REQ-SEC-012 (multi-tenant
  auth, in part). Related: ADR-0010 (per-client static tokens).
- Directive: [V05 §22–§24](../specifications/V05_DIRECTIVE.md)

## Context

Remote access used static bearer tokens: per client, stored as SHA-256 hashes, or one shared
token. Those tokens have no expiry, no scope and no federation with an organisation's identity
provider. V05 authorizes optional OAuth/OIDC, provided it is not required for local use and no
custom identity provider is built.

MCP authorization (spec 2026-07-28, read at modelcontextprotocol.io on 2026-12-07) requires the
following of a server:

- Protected Resource Metadata (RFC 9728) with `authorization_servers`;
- a `resource_metadata` challenge on 401;
- an audience check, so that tokens issued for another resource are rejected (RFC 8707), and no
  other token is accepted or passed on;
- 401 for invalid or expired tokens, and 403 `insufficient_scope` (SHOULD) when the scope is
  missing.

stdio SHOULD NOT use it.

## Decision

`src/dre/transports/oauth.py` is a **resource server only**. It validates JWT access tokens with
PyJWT, which is already a hard dependency of the MCP SDK. It is enabled by `DRE_OAUTH_CONFIG`.
Static tokens still work and are tried first.

| Concern | Rule |
|---|---|
| Trusted issuers | Listed by the operator. `iss` must match exactly. There is no discovery from tokens, and clients cannot add issuers. |
| Keys | Only from that issuer's configured `jwks_uri` (HTTPS; `http` only for loopback with an explicit test flag) or `jwks_file`. No redirects; timeout, size and key-count caps; TTL. One unknown-`kid` refetch per interval handles rotation without a fetch storm. Private (`d`), symmetric (`oct`) and non-`sig` keys are ignored. |
| Algorithms | Asymmetric only (RS/PS/ES/EdDSA), and only those of the key's own type. `none` and HS* are refused, which also prevents key confusion. |
| Claims | `exp`, `iss`, `aud`, `sub` required. `nbf`/`iat` honoured with `clock_skew_s`. `aud` must be this server's `resource`. |
| Authorization | The configured scope (`scope` or `scp`) is required; otherwise 403 `insufficient_scope`. |
| Tenant | `oidc.<alias>.<sha256(iss, sub)[:16]>`, or an operator-mapped name with its own limits. Static client ids cannot use the `oidc.` prefix. The tenant keys cache, archive, rate, concurrency, quota and audit through the existing per-client scope. Client-supplied tenant fields do not exist. |
| Privacy | Tokens never appear in logs, audit or error bodies. Audit records carry a fixed reason code. `sub` is hashed in tenant ids. |

Alternatives considered:

- **The MCP SDK's `mcp.server.auth`:** it covers MCP only. The same gate has to protect REST,
  and DRE's own middleware already carries the per-client scope and limits.
- **Token introspection (RFC 7662):** it needs a network call per request and client
  credentials, which V05 §23 says not to introduce without approval.
- **A bundled identity provider:** not required by any authoritative requirement.

## Consequences

- With an identity provider that issues JWT access tokens, remote access gains expiry, scope,
  key rotation and per-subject tenancy. Opaque (non-JWT) access tokens are not supported.
- Not provided:
  - role-based authorization beyond the single research scope; DRE exposes no administrative
    HTTP endpoints;
  - revocation before `exp`, which depends on short token lifetimes;
  - mTLS.
- Limits stay process-local until shared controls land (REQ-SEC-009), so REQ-SEC-012 stays
  IN_PROGRESS.
- Tests (`tests/security/test_oauth.py`, local keys, no network):
  - valid tokens;
  - expired, not-yet-valid, wrong-audience, wrong-signature, untrusted-issuer, unknown-key,
    missing-claim and insufficient-scope tokens;
  - `alg: none` and HS256 signed with the public key;
  - algorithm/key-type mismatch;
  - rotation and the refetch bound;
  - oversized and private/symmetric JWKS;
  - configuration validation;
  - REST end to end: metadata, 401 and 403 challenges, no token echo, per-subject cache
    isolation.
