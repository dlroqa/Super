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
and given its own cache scope. Set `DRE_AUDIT_LOG` to a file path to write JSON audit lines. To rotate
or revoke a token, edit the file and restart. Limits are per process and reset on restart. This
is not OAuth/OIDC and has no role-based authorization ([ADR-0010](../decisions/ADR-0010-per-client-access-control.md)).

## Remote access checklist

1. Per-client tokens via `DRE_CLIENTS_FILE`, or a strong shared `DRE_AUTH_TOKEN` (>= 24 chars).
   Keep both in a secret store, never in git.
2. TLS-terminating reverse proxy in front of DRE; DRE itself speaks plain HTTP.
3. `DRE_ALLOWED_HOSTS` set to the public host name(s) the proxy forwards.
4. Egress policy that still blocks internal networks (defence in depth on top of DRE's SSRF guard).
5. Keep SearXNG unpublished.

## Configuration

Defaults live in `config/*.yaml` (bundled in the wheel). Point `DRE_CONFIG_DIR` at a copy to change
them. Environment overrides: `DRE_PROVIDER`, `DRE_SEARXNG_URL`, `DRE_CACHE_PATH`, `DRE_CACHE_ENABLED`,
`DRE_AUTH_TOKEN`, `DRE_CLIENTS_FILE`, `DRE_AUDIT_LOG`, `DRE_ALLOWED_HOSTS`, `DRE_MCP_TEXT_CONTENT`,
`DRE_FIXTURE_DIR`.
