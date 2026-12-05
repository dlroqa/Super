# Decision records

Each record states its kind: implementation detail, config default, architecture decision,
spec deviation, or security-critical change. Material deviations require owner approval and are
also listed in [DEVIATIONS.md](../specifications/DEVIATIONS.md).

| ADR | Title | Kind | Status |
|---|---|---|---|
| [0001](ADR-0001-mcp-sdk-lowlevel-server.md) | MCP SDK 2.x low-level server with strict Pydantic validation | architecture decision | accepted |
| [0002](ADR-0002-ssrf-connect-time-validation.md) | SSRF validation at connect time inside an httpcore network backend | security-critical change | accepted |
| [0003](ADR-0003-dependencies.md) | Dependency evaluation and baseline selection | architecture decision | accepted |
| [0004](ADR-0004-extractive-compression-and-token-estimates.md) | Extractive-only compression and conservative token estimates | implementation detail | accepted |
| [0005](ADR-0005-contract-and-disclosures.md) | Evidence contract kept exact; lineage and objective echo in limitations | implementation detail | accepted |
| [0006](ADR-0006-http-transport-protections.md) | Loopback default, bearer token required for remote binding | security-critical change | accepted |
