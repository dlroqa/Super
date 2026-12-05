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

## Remote access checklist

1. Strong `DRE_AUTH_TOKEN` (>= 24 chars, from a secret store; never in git).
2. TLS-terminating reverse proxy in front of DRE; DRE itself speaks plain HTTP.
3. `DRE_ALLOWED_HOSTS` set to the public host name(s) the proxy forwards.
4. Egress policy that still blocks internal networks (defence in depth on top of DRE's SSRF guard).
5. Keep SearXNG unpublished.

## Configuration

Defaults live in `config/*.yaml` (bundled in the wheel). Point `DRE_CONFIG_DIR` at a copy to change
them. Environment overrides: `DRE_PROVIDER`, `DRE_SEARXNG_URL`, `DRE_CACHE_PATH`, `DRE_CACHE_ENABLED`,
`DRE_AUTH_TOKEN`, `DRE_ALLOWED_HOSTS`, `DRE_MCP_TEXT_CONTENT`, `DRE_FIXTURE_DIR`.
