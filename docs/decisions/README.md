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
| [0007](ADR-0007-pre-merge-live-validation.md) | Label-gated `pull_request` trigger for pre-merge live/benchmark runs | implementation detail | accepted |
| [0008](ADR-0008-integrity-audit-decisions.md) | Integrity-audit decisions: syndication origin, contradictions, qualifiers, freshness, determinism | implementation detail | accepted |
| [0009](ADR-0009-warm-cache-replay-and-negative-ttls.md) | Warm-cache replay and failure-specific negative TTLs | implementation detail | accepted |
| [0010](ADR-0010-per-client-access-control.md) | Per-client identity, limits, quotas and audit logging | security-critical change | accepted |
| [0011](ADR-0011-optional-capability-policy.md) | Optional capability policy (Crawl4AI, semantic rankers, LLMLingua) | architecture decision | accepted |
| [0012](ADR-0012-adaptive-evidence-sizing.md) | Adaptive evidence sizing (marginal-gain packing) | behaviour change within the contract | accepted |
| [0013](ADR-0013-primary-source-preference.md) | Primary-source preference (subject-domain signal) | ranking behaviour | accepted |
| [0014](ADR-0014-benchmark-validity.md) | Benchmark validity outcomes and verification gate | verification policy | accepted |
| [0015](ADR-0015-compact-evidence-representation.md) | Compact evidence representation (`dre-compact/1`), opt-in | contract extension (opt-in, backward compatible) | accepted |
| [0016](ADR-0016-source-hints-proposal.md) | Source hints (design analysis; no contract change) | proposed contract extension | proposed |
| [0019](ADR-0019-document-extraction-plan.md) | Plan for isolated, bounded document extraction (PDF, Office) | REQ-EXT-006 | plan; phases 1–3 implemented (ADR-0021–0023) |
| [0018](ADR-0018-telemetry-metrics.md) | Operational metrics (low-cardinality, in-process) and optional OpenTelemetry bridge | REQ-TEL-001 | accepted |
| [0017](ADR-0017-cpu-time-budget.md) | Per-request CPU-time budget (cooperative), extraction wait bound and thread cap | REQ-BUD-004 (CPU part) | accepted |
| [0020](ADR-0020-source-discovery-and-hint-experiment.md) | Source-discovery experiment, experimental source hints, authoritative discovery | REQ-DISC-001, REQ-DISC-002 | accepted as experimental |
| [0021](ADR-0021-process-isolated-extraction.md) | Process-isolated extraction with platform resource limits | architecture decision (opt-in) | accepted |
| [0022](ADR-0022-pdf-extraction.md) | Opt-in PDF extraction in isolated workers, format routing, page attribution | REQ-EXT-006 | accepted |
| [0023](ADR-0023-office-extraction.md) | Opt-in DOCX, XLSX and PPTX extraction with ZIP and XML containment | REQ-EXT-006 | accepted |
| [0024](ADR-0024-ranking-calibration.md) | Ranking-weight calibration on a labelled candidate set; defaults retained; REG-026 | REQ-RANK-005 | accepted |
| [0025](ADR-0025-parser-sandbox.md) | Linux parser sandbox (no_new_privs + seccomp) | security-critical change | accepted |
| [0026](ADR-0026-strict-linux-profile.md) | Strict Linux profile | security-critical change | accepted |
| [0027](ADR-0027-oauth-resource-server.md) | Optional OAuth 2.1/OIDC resource server | security-critical change | accepted |
| [0028](ADR-0028-shared-resource-controls.md) | Optional shared resource controls on Redis/Valkey | architecture decision | accepted |
| [0029](ADR-0029-browser-admission-gate.md) | Conditional REQ-SEC-005; fail-closed browser admission gate; `CONDITIONALLY_SATISFIED` status | security-critical change; governance extension | accepted |
| [0030](ADR-0030-resource-control-acceptance-review.md) | Resource-control acceptance review (REQ-BUD-004 reopened), REG-035, default isolation proposal | verification policy; defect fix; proposed default | review accepted; default change proposed |
| [0031](ADR-0031-real-world-evidence-corrections.md) | Real-world evidence corrections (REG-040–REG-044) | defect fixes (evidence quality) | proposed (PR #35) |
| [0032](ADR-0032-bud004-enforcement-architecture.md) | Smallest enforcement architecture for REQ-BUD-004; bounded experimental prototype | architecture decision proposal (resource control) | proposed; nothing changed in the product |
| [0033](ADR-0033-strict-memory-envelope.md) | Strict-mode memory envelope and worker memory reservations (REG-039) | defect fix (resource control) | accepted (defect resolution directive §3) |
| [0034](ADR-0034-hybrid-stage-workers.md) | Opt-in hybrid stage workers (ADR-0032 option 4): passage scoring and fingerprints in supervised workers, request CPU ledger | resource control, opt-in | accepted as opt-in, experimental (PR #38 merged 2026-12-09) |
| [0035](ADR-0035-delegated-worker-cgroup.md) | Optional delegated worker cgroup (strict, cgroup v2, operator delegation): workers in a child group with its own `memory.max` | resource control (security-relevant), opt-in | implemented as opt-in, experimental (PR #41 merged 2026-12-09) |
| [0036](ADR-0036-hybrid-document-preparation.md) | Document bounding and injection screening in the hybrid stage worker (extends ADR-0034) | resource control, opt-in | implemented as opt-in, experimental (PR #42 merged 2026-12-09) |
| [0037](ADR-0037-whole-request-cpu-correction.md) | Whole-request CPU correction: passage dedup and evidence sizing in the hybrid stage worker, cooperative CPU window, post-scoring checkpoint, ledger headroom; REG-047 accounting fix | resource control, opt-in | implemented as opt-in, experimental (CPU-correction PR pending owner review) |
| [0038](ADR-0038-source-count-completion.md) | Source quantity alone does not establish sufficiency: without required facts, only full-text sources whose selected text addresses at least half of the objective's terms count toward the profile target (REG-049) | completion policy | implemented in a candidate PR pending owner review |

Assessments (no decision taken): [Apache-2.0 dependency-license compatibility](LICENSE_ASSESSMENT_APACHE-2.0.md)
(license choice is the owner's, REQ-GOV-007).
