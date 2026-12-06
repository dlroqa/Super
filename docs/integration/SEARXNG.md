# SearXNG provider

DRE uses a SearXNG instance as its initial provider (no paid API). The instance must enable the JSON
output format:

```yaml
search:
  formats:
    - html
    - json
```

A minimal settings file is in [deploy/searxng/settings.yml](../../deploy/searxng/settings.yml).

## Run locally

```bash
docker run -d --name searxng -p 127.0.0.1:8888:8080 \
  -e SEARXNG_SECRET="$(openssl rand -hex 32)" \
  -v "$PWD/deploy/searxng/settings.yml:/etc/searxng/settings.yml:ro" \
  searxng/searxng:2026.12.4-e734a72f5
export DRE_SEARXNG_URL=http://127.0.0.1:8888
dre research "What is the Model Context Protocol?"
```

## Notes

- The configured base URL is the **only** SSRF exception (exact host:port, provider client only).
- One DRE search is one provider request, but SearXNG fans it out to its enabled engines; respect the
  terms of those engines and keep the instance private (the bundled settings disable the public limiter
  because the instance is not exposed).
- Transient failures (timeouts, 429, 5xx) are retried once with jittered backoff and trip a circuit
  breaker after 5 consecutive failures (30 s).
