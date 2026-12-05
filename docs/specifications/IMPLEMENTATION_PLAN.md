# Implementation plan

Sequencing follows DAY_ONE_DIRECTIVE (functional v0.1 first) within the MASTER_SPECIFICATION phases.
Status per requirement: [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md). Progress log:
[IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

| Phase | Scope | Gate | State |
|---|---|---|---|
| 0 | Inspection, specs persisted, traceability, ADRs, CI baseline | Governance and CI operational | Implemented; CI evidence pending first run |
| 1 | Contracts, state machine, budgets, cancellation, provider interface + fixtures, normalization/exact dedup | Fixture research without MCP or LLM | Implemented |
| 2 | SearXNG, secure HTTP/SSRF, scheduler, fusion, lexical ranking, static extraction, provenance | Secure bounded source-grounded retrieval | Implemented (live access unverified) |
| 3 | Cache/coalescing/freshness/dedup/selection/extractive compression/token budget/coverage | Bounded measurable reduction | Implemented; measured on fixtures only |
| 4 | MCP stdio/HTTP, REST, SDK, CLI, contract tests, examples | Shared core through multiple transports | Implemented |
| 5 | Optional Crawl4AI, semantic ranking/dedup, LLMLingua, comparative benchmarks | Measured benefit or experimental label | Not started |
| 6 | Remote auth, tenant/global limits, security/load/telemetry/recovery/audit | Production security/reliability | Not started (foundational controls only) |
| 7 | Release artifacts, docs, benchmark report, release notes, traceability audit | All mandatory requirements verified | Not started (blocked on LICENSE and authorization) |

## Next milestones

1. Record first CI results; fix failures; promote verified requirements.
2. Run `live-integration` (manual) to verify SearXNG live access (REQ-MVP-002).
3. Run `benchmarks` (manual) and cite the report in README.
4. Protocol-level MCP cancellation test (REQ-IF-007); content-class TTL detection (REQ-CACHE-006).
5. Phase 5/6 per the matrix.
