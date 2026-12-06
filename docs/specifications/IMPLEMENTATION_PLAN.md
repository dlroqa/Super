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
| 5 | Optional Crawl4AI, semantic ranking/dedup, LLMLingua, comparative benchmarks | Measured benefit or experimental label | Not started (optional, disabled; policy in ADR-0011) |
| 6 | Remote auth, tenant/global limits, security/load/telemetry/recovery/audit | Production security/reliability | In progress: per-client tokens, limits, quotas, audit log (ADR-0010); no OAuth/OIDC or distributed limits |
| 7 | Release artifacts, docs, benchmark report, release notes, traceability audit | All mandatory requirements verified | Not started (blocked on LICENSE and authorization) |

## Next milestones

v0.1 was merged into `main` on 2026-12-06 as a pre-release (`e7cc54c`). The v0.2 work is on
`feature/dre-mcp-v02-efficiency`, in focused PRs and in the directive's priority order:

1. Model-driven interoperability: Claude Code pilot done locally ([HOST_PILOT.md](../benchmarks/HOST_PILOT.md)).
   Other hosts still need manual checks.
2. Evidence accuracy and recall:
   - REG-015 fixed;
   - primary-source preference;
   - ranking-weight calibration with separate calibration and held-out sets (REQ-RANK-005).
3. Primary-LLM context: adaptive evidence sizing for simple versus complex objectives (REQ-BUD-006).
4. End-to-end efficiency: re-measure against the pilot once 2–3 are in.
5. Deterministic resource use: CPU-time budget (REQ-BUD-004); load tests (REQ-TST-007).
6. Reliability and security:
   - cache recovery for incomplete cold results;
   - access-control review;
   - telemetry export (REQ-TEL-001);
   - OAuth/OIDC and distributed limits (REQ-SEC-012).
7. Phase 7 is blocked on the owner's LICENSE decision and release authorization (REQ-GOV-007).

## v0.4 workstreams ([V04_DIRECTIVE.md](V04_DIRECTIVE.md), order per §41)

Each workstream is a focused `feature/v04-*` branch and an open PR for owner review. New PRs are
not merged without owner action.

1. `feature/v04-baseline-records`: v0.3 merge record and requirement-count reconciliation.
2. `feature/v04-source-discovery`: first-call sufficiency metrics. It also covers the
   benchmark-only source-hint experiment (S0 to S3, with an oracle diagnostic kept separate) on a
   labelled discovery corpus with calibration and held-out partitions, and deterministic
   authoritative discovery. The public `source_hints` field is admitted only if the V04 §9 gate
   is met.
3. `feature/v04-parser-isolation`: bounded worker pool. Hard CPU and address-space limits through
   POSIX `setrlimit`, a wall-clock kill, a sanitized environment and a validated JSON IPC. Used
   for HTML behind a setting that is off by default. Unsupported platforms refuse strict mode.
4. `feature/v04-pdf-extraction` and `feature/v04-office-extraction`: opt-in formats inside the
   worker, content-type and signature routing, ZIP pre-checks, page, sheet and slide attribution.
5. `feature/v04-host-benchmark`: bounded Claude Code pilot (A, Bc, Bcs). It runs only after
   workstream 2 passes deterministic validation, within the V04 §30 limits.
