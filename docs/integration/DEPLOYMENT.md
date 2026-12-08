# Deployment

Status: suitable for **local and private** use. Production/public deployment is not supported until
Phase 6 security gates pass (see [THREAT_MODEL.md](../architecture/THREAT_MODEL.md)).

## Docker Compose (DRE + private SearXNG)

```bash
export DRE_AUTH_TOKEN="$(python -c 'import secrets;print(secrets.token_urlsafe(32))')"
export SEARXNG_SECRET="$(python -c 'import secrets;print(secrets.token_hex(32))')"
docker compose up --build
```

The MCP endpoint is published on `127.0.0.1:8765` only. The DRE container runs as a non-root user with
a read-only root filesystem, all capabilities dropped and `no-new-privileges`.

## Per-client access (clients file)

Give each client its own token and register only its SHA-256 hash:

```bash
dre token   # {"token": "...", "token_sha256": "..."}: hand the token to the client, put the hash in the file
```

Or without DRE installed:

```bash
TOKEN="$(python -c 'import secrets;print(secrets.token_urlsafe(32))')"   # hand to the client
printf %s "$TOKEN" | sha256sum | cut -d' ' -f1                          # goes into the file
```

```yaml
# clients.yaml (DRE_CLIENTS_FILE=/run/secrets/clients.yaml); plaintext tokens are refused
clients:
  - id: research-bot
    token_sha256: "<64 hex characters>"
    rate_per_minute: 30     # optional; defaults in config/security.yaml (http.client_limits)
    burst: 5
    max_concurrent: 2
    daily_quota: 500
```

Each client is authenticated, rate limited (`429` with `Retry-After` on REST; a tool error on MCP)
and given its own cache scope. At most `security.http.max_concurrent_total` (8) research calls run at
once across all clients, on REST and MCP HTTP. Further calls get "server busy".

Generate every token randomly, with `dre token` or
`python -c 'import secrets;print(secrets.token_urlsafe(32))'`. Store only its SHA-256 in the file.

Set `DRE_AUDIT_LOG` to a file path to write JSON audit lines. Audit records do not contain objectives:
research records carry `objective_hmac`, a keyed HMAC-SHA256 prefix. Set `DRE_AUDIT_KEY` (at least
16 characters, kept secret) to correlate objectives across restarts; without it, a random per-process
key is used. Failed authentications are sampled per peer: the first 5 per minute are logged, then
one `auth_failed_suppressed` record with the count. On Linux and macOS the audit file is reopened
when it is renamed, so a standard `logrotate` rule (no `copytruncate` needed) enforces retention.

**Built-in bounded retention (opt-in).** Use this instead of `logrotate`, not with it:

```bash
DRE_AUDIT_MAX_BYTES=10485760   # rotate before a file would exceed 10 MiB (minimum 65536)
DRE_AUDIT_BACKUPS=5            # keep at most 5 old files (1..1000); older ones are deleted
```

Disk use is then bounded by about (backups + 1) × max bytes. Each new file starts with an
`audit_segment` record. With the chain on, that record carries the previous file's last `chain`
value, so the files that remain still verify after the oldest expire.

**Tamper evidence (opt-in).** Set `DRE_AUDIT_CHAIN=1` together with `DRE_AUDIT_KEY`. The server
refuses to start with the chain on and no key.

- Each record then carries `seq` and `chain`, a keyed HMAC-SHA256 over the previous `chain` and
  the record. Each process start writes an `audit_chain_start` record that begins a new chain.
- To check the files, oldest first, with the same key:

  ```bash
  DRE_AUDIT_KEY=... dre audit-verify audit.jsonl.1 audit.jsonl
  ```

  It exits 1 on a modified, inserted, removed or reordered record, on an unchained record, or on
  a wrong key. With built-in retention, pass the retained files oldest first
  (`audit.jsonl.5 ... audit.jsonl.1 audit.jsonl`). The report's `retained_from_seq` says where
  the retained records begin, and a missing middle file is still detected. Deleting the newest
  files or every file before a segment cannot be told apart from retention, so anchor the last
  `chain` value elsewhere.
- It cannot detect that a chain's tail or a whole file was deleted. For that, record the last
  `chain` value elsewhere, for example in your log shipper.
- Anyone who holds `DRE_AUDIT_KEY` can rewrite the chain, so keep the key away from the log's
  storage.

To rotate or revoke a token, edit the file and restart. Limits are per process and reset on restart unless
shared limits are configured (below). Static tokens are not OAuth/OIDC and has no role-based authorization ([ADR-0010](../decisions/ADR-0010-per-client-access-control.md)).

## Optional OAuth 2.1 / OIDC access tokens (ADR-0027)

Set `DRE_OAUTH_CONFIG` to a YAML file. Static tokens keep working alongside it.

```yaml
resource: "https://dre.internal.example"   # this server's URL; tokens must carry it in `aud`
scope: "dre.research"                     # required scope (authentication alone is not enough)
issuers:
  - alias: corp                           # tenant ids become oidc.corp.<hash of sub>
    issuer: "https://login.internal.example/"
    jwks_uri: "https://login.internal.example/.well-known/jwks.json"
    algorithms: [RS256, ES256]            # asymmetric only; HS*/none are refused
subjects:                                 # optional: name a subject and give it its own limits
  - {issuer_alias: corp, sub: "svc-research-bot", id: bot, limits: {daily_quota: 500}}
```

The trust anchor is this file: clients cannot select issuers, and DRE never discovers keys from a
token. Bounds: `timeout_s` 5, `max_jwks_bytes` 65536, `max_keys` 20, `jwks_ttl_s` 300, and at most
one unknown-`kid` refetch per `min_refresh_s` 30. `clock_skew_s` is 60. DRE serves
`/.well-known/oauth-protected-resource` and answers 401 (invalid or expired token) or 403
(`insufficient_scope`) with a `resource_metadata` challenge. Tokens are never logged. Audit
records carry a fixed reason code (`expired`, `wrong_audience`, `untrusted_issuer`, ...).

## Optional shared limits across instances (ADR-0028)

By default each DRE process keeps its own limits in memory, and daily quotas reset on restart.
To share them, run a free, self-hosted Valkey or Redis that is not published to the internet, and
set:

```sh
DRE_SHARED_LIMITS_URL=redis://:PASSWORD@valkey.internal:6379/0   # rediss:// for TLS; a secret
DRE_SHARED_LIMITS_ON_OUTAGE=fail_closed     # default; or local_fallback (bounded per-process limits)
DRE_SHARED_LIMITS_PREFIX=dre                # separates deployments sharing one server
```

With these set, every instance shares:

- each client's rate limit, concurrency limit and daily quota (UTC day from the server clock);
- the global concurrency cap (`http.max_concurrent_total`).

Admission is one atomic script, so there is no check-then-increment race. Each admitted call holds
a lease that expires `admin_ceilings.max_deadline_s` + 30 s later, so a crashed instance cannot
hold slots forever.

If the server is unreachable or slower than 0.5 s, the outage policy applies:

- `fail_closed` denies with `limits backend unavailable`.
- `local_fallback` applies this process's in-memory limits; it is never unlimited.

Both the outage and the recovery are written to the audit log. Enable persistence (AOF or RDB) on
the server, or quotas reset when it restarts. stdio is unaffected.

## Remote access checklist

1. Per-client tokens via `DRE_CLIENTS_FILE`, a strong shared `DRE_AUTH_TOKEN` (>= 24 chars), or
   OAuth access tokens via `DRE_OAUTH_CONFIG`. Keep secrets in a secret store, never in git.
2. TLS-terminating reverse proxy in front of DRE; DRE itself speaks plain HTTP.
3. `DRE_ALLOWED_HOSTS` set to the public host name(s) the proxy forwards.
4. Egress policy that still blocks internal networks (defence in depth on top of DRE's SSRF guard).
5. Keep SearXNG unpublished.

## Configuration

Defaults live in `config/*.yaml` (bundled in the wheel). Point `DRE_CONFIG_DIR` at a copy to change
them. Environment overrides: `DRE_PROVIDER`, `DRE_SEARXNG_URL`, `DRE_CACHE_PATH`, `DRE_CACHE_ENABLED`,
`DRE_AUTH_TOKEN`, `DRE_CLIENTS_FILE`, `DRE_OAUTH_CONFIG`, `DRE_SHARED_LIMITS_URL`, `DRE_SHARED_LIMITS_ON_OUTAGE`,
`DRE_SHARED_LIMITS_PREFIX`, `DRE_AUDIT_LOG`, `DRE_AUDIT_MAX_BYTES`, `DRE_AUDIT_BACKUPS`, `DRE_AUDIT_KEY`, `DRE_AUDIT_CHAIN`, `DRE_ALLOWED_HOSTS`, `DRE_MCP_TEXT_CONTENT`,
`DRE_FIXTURE_DIR`.
