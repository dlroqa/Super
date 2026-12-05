# Implementation plan

Sequencing follows DAY_ONE_DIRECTIVE (functional v0.1 first) within the MASTER_SPECIFICATION phases.
Status per requirement: [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md). Progress log:
[IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

| Phase | Scope | Gate | State |
|---|---|---|---|
| 0 | Inspection, specs persisted, traceability, ADRs, CI baseline | Governance and CI operational | Verified (CI green; see IMPLEMENTATION_STATUS) |
| 1 | Contracts, state machine, budgets, cancellation, provider interface + fixtures, normalization/exact dedup | Fixture research without MCP or LLM | Implemented |
| 2 | SearXNG, secure HTTP/SSRF, scheduler, fusion, lexical ranking, static extraction, provenance | Secure bounded source-grounded retrieval | Implemented; live access verified by label-gated `live-integration` (run 47550525641) |
| 3 | Cache/coalescing/freshness/dedup/selection/extractive compression/token budget/coverage | Bounded measurable reduction | Implemented; measured on fixture and live benchmarks (run 47550525481) |
| 4 | MCP stdio/HTTP, REST, SDK, CLI, contract tests, examples | Shared core through multiple transports | Implemented |
| 5 | Optional Crawl4AI, semantic ranking/dedup, LLMLingua, comparative benchmarks | Measured benefit or experimental label | Not started (optional; policy in ADR-0010) |
| 6 | Remote auth, tenant/global limits, security/load/telemetry/recovery/audit | Production security/reliability | Not started (foundational controls only) |
| 7 | Release artifacts, docs, benchmark report, release notes, traceability audit | All mandatory requirements verified | Not started (blocked on LICENSE and authorization) |

## Next milestones

1. Deadline-aware negative cache for warm latency (REQ-TST-006); benchmark before/after.
2. Simulated Baseline A (deterministic host loop; no generative inference) for backend comparison.
3. Real MCP host interoperability check (REQ-IF-010).
4. Phase 6 security: per-client identity, quotas, rate limits, audit log (REQ-SEC-009, REQ-SEC-012).
5. Phase 7 is blocked on the owner's LICENSE decision and release authorization (REQ-GOV-007).
