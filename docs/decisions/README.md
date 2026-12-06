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
| [0019](ADR-0019-document-extraction-plan.md) | Plan for isolated, bounded document extraction (PDF, Office); nothing implemented | REQ-EXT-006 | proposed |
| [0018](ADR-0018-telemetry-metrics.md) | Operational metrics (low-cardinality, in-process) and optional OpenTelemetry bridge | REQ-TEL-001 | accepted |
| [0017](ADR-0017-cpu-time-budget.md) | Per-request CPU-time budget (cooperative), extraction wait bound and thread cap | REQ-BUD-004 (CPU part) | accepted |

Assessments (no decision taken): [Apache-2.0 dependency-license compatibility](LICENSE_ASSESSMENT_APACHE-2.0.md)
(license choice is the owner's, REQ-GOV-007).
