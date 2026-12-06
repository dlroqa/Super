# Security policy

DRE-MCP is pre-release software. Do not expose it publicly; see the
[threat model](docs/architecture/THREAT_MODEL.md) and [deployment guide](docs/integration/DEPLOYMENT.md).

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting ("Report a vulnerability" under the repository's
Security tab). Do not open public issues for vulnerabilities. Include reproduction steps and affected
versions/commits.

## Security properties under test

SSRF protection (private/metadata/obfuscated addresses, DNS rebinding, redirects), download and
decompression limits, untrusted-content handling, HTTP transport authentication and Host validation.
See `tests/security`. Passing tests is not proof of security.
