# Changelog

All notable changes. Versions follow semantic versioning once released.

## [Unreleased] - 0.1.0.dev0

### Added

- Deterministic research engine with explicit state machine, budgets, query planning, ranking,
  extraction, deduplication, coverage and extractive compression.
- Providers: SearXNG (live) and a deterministic fixture backend.
- SSRF-guarded HTTP retrieval; untrusted-content handling.
- L1 + SQLite cache with scoped keys, TTL, negative caching, single-flight, conditional requests.
- Interfaces: MCP (`dre-mcp`, stdio and Streamable HTTP), REST (`dre serve`), CLI (`dre research`),
  Python SDK.
- Docker image and compose deployment; GitHub Actions workflows; traceability and ADRs.

### Fixed (during initial implementation; regression tests added)

- REG-001: extraction failed with trafilatura 2.x (`max_tree_size` keyword removed).
- REG-002: syndicated copy cited instead of the earlier-published origin.
- REG-003: passage about a different version tied with the requested version.
- Single-flight followers received untyped cached results (crash under concurrent identical requests).
- Minimum evidence allowance (256 tokens) could be exceeded by metadata.
