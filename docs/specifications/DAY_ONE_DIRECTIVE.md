# Accelerated day-one implementation directive
Target a functional independently deployable v0.1 in one engineering day. This is a planning target, not a guarantee or permission to weaken the master specification. Prioritize CI immediately, smallest complete end-to-end pipeline, mature dependencies, consolidated MCP tool, foundational security before live retrieval, parallel independent CI jobs and integration fixes before optional features.

## Mandatory MVP
- Standalone transport-independent core; one MCP research tool; stdio and Streamable HTTP.
- SearXNG, normalized/deduplicated queries, async parallel retrieval, static extraction, lexical ranking, evidence deduplication.
- Local persistent cache, extractive compression, hard budgets, cancellation/timeouts, source provenance, structured evidence packets.
- Foundational network security, REST, native Python interface, CLI per master specification.
- GitHub Actions validation, Docker packaging, installation and integration docs, continuously updated README and traceability.

MVP gate: a real MCP client discovers the tool, submits an objective and receives compact source-grounded evidence from deterministic backend; corresponding CI succeeds. Test with reproducible fixtures and separately verify live provider access before claiming it works live. Do not expose an insecure remote deployment.

Avoid optional auxiliary models, administrative UI, distributed infrastructure, excessive documentation and empty placeholders before end-to-end MVP. No unnecessary local builds, repeated architecture debates or skipped security/tests. Preserve all later requirements in traceability; advanced optional capabilities and production hardening remain later milestones, not silently abandoned. If day-one target is missed, preserve work, report exact blockers and remaining gates. Never claim unverified functionality or production readiness. v0.2 advanced optimization; v1.0 full mandatory production validation. Follow README governance at every phase.
