# DRE-MCP persistent agent instructions

Before implementation read all three files completely:

- docs/specifications/MASTER_SPECIFICATION.md
- docs/specifications/DAY_ONE_DIRECTIVE.md
- docs/specifications/README_GOVERNANCE.md

They form one unified specification: master governs architecture; day-one governs sequencing; README governs ongoing documentation. Follow existing repository and higher-priority safety/authorization instructions. Preserve INV-001–020 and DOC-001–010; trace every mandatory requirement. GitHub Actions first for substantial rendering/building/testing/benchmarking/validation. Update README with every relevant implementation change; no verified status without applicable CI evidence. No generative LLM in baseline research, one public MCP research tool, transport-independent core, hard budgets and foundational security before network access. No silent deviations or fabricated results. Record actual progress, decisions, limitations and blockers. Begin Phase 0 and proceed into real implementation. On resume, read implementation status, traceability and recent CI before choosing next task. Do not overwrite existing user changes or publish without permission.

## Current phase: v0.5-RC final integration (2026-12-09)

The authoritative instructions for this phase are seven owner directives, saved verbatim:

- docs/specifications/V05_RC_FINAL_INTEGRATION_DIRECTIVE.md (current; authorizes only sequential merging of PRs #40, #41, #42, #43 after synchronization and verification on their exact heads, integrated verification of combined delegated-cgroup and hybrid behavior, execution of the repaired attribution diagnostic, one bounded CPU-enforcement correction (move pairwise dedup / pure finalization into the existing ADR-0034/0036 stage workers, bounded CPU checkpoints, defensible headroom, explicit BUDGET_EXHAUSTED; opt-in, no new worker subsystem, dependency, contract or cgroup architecture) submitted as a separate PR that stays open, before/after measurements against a proposed 50 ms whole-request overshoot target, requirement reconciliation, the release dispatch attempt and V05_RC_FINAL_INTEGRATION_REPORT.md; then development stops)
- docs/specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md (previous phase; PRs #37-#39, ADR-0035, ADR-0036, REG-046)
- docs/specifications/V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md (REG-039, Windows CI, ADR-0032 hybrid, REG-045, PR #36)
- docs/specifications/V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md (850-case suite, Wikimedia User-Agent `DRE-MCP/0.5-RC (https://github.com/dlroqa/Super)`, BUD-004 proposal, USD 0.0553 Fireworks debit)
- docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md (process default, nine Fireworks sessions within the same USD 1.00)
- docs/specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md (primary; governs the phase)
- docs/specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md (supplement; narrow exception to the inference suspension)

Read all seven completely before continuing, and reread them after any context compaction, interruption or restart. They supplement the three files above; where boundaries differ, the stricter one wins. The final integration directive refers to a "previous FINAL INTEGRATION-ONLY DIRECTIVE" that was never saved to the repository; it is superseded and not available.

- Feature freeze: the only implementation exception is the demonstrated whole-request CPU-enforcement gap, one bounded cycle; if the 50 ms target cannot be met without major redesign, document it, keep BUD-004 IN_PROGRESS and stop. Do not modify research-applicability rules, ranking, extraction, coverage heuristics or expected labels; preserve the disclosed `e850-nonr-015` regression uncorrected; never tune against validation labels (eval850_v1 validation partition, realworld_v2); do not undertake evidence optimization from the repaired attribution diagnostic.
- Paid inference: **prohibited** (final integration §15): execute zero Fireworks requests and treat no remaining balance as permission. Ledger preserved, never reset: conservative cumulative debit USD 0.143312600, remaining operational 0.656687400, safety reserve 0.20, ceiling 1.00. The Fireworks account is shared: never change its spending limit, billing, reload, payment methods or quotas, and never create or rotate credentials. Never in GitHub Actions. Never print, log or commit `FIREWORKS_API_KEY`. Claude model-driven benchmarking stays blocked. Mock-based and deterministic tests remain permitted.
- Authorized merges: PRs #21-#42 (done) and PR #43, each after applicable checks pass on its exact head; history-preserving synchronization, reviewed-head safeguards, no force-push, no protection bypass. The CPU-correction PR and the final integration report PR stay open for owner review. Defaults stay unchanged: `process` parser isolation, `stage_workers: off`, delegated cgroups off. Never enable delegation on the owner's infrastructure or modify host cgroup settings. At most one retry per demonstrated external-provider environmental failure on an unchanged head.
- BUD-004 stays IN_PROGRESS unless every original acceptance criterion is actually established; meeting the 50 ms target alone does not close it.
- Still unauthorized: licence selection, tags, publishing packages/images, deployment, v1.0 designation, paid security services, other paid providers or services, new paid accounts or credits, v0.6 work, optional AI capabilities, another corrective phase. After stopping, only explicitly authorized administrative verification, documentation reconciliation and owner-approved merging of the completed correction are permitted.

## Repository working rules (added during Phase 0; keep CLAUDE.md and AGENTS.md identical)

- README governance is mandatory: update README.md in the same change as any material change to functionality, architecture, configuration, installation, performance, security or usage. Never mark a capability VERIFIED in README or the matrix without a recorded passing GitHub Actions run.
- Requirement status lives in docs/specifications/traceability.yaml; regenerate REQUIREMENTS.md and TRACEABILITY_MATRIX.md with `python scripts/gen_traceability.py` (CI runs `--check`). After CI passes, record runs under `ci_runs` and use `--promote`.
- Regenerate README generated sections with `python scripts/check_docs.py --write`; CI checks staleness, status rules, diagrams, examples and the core/adapter import boundary.
- Record progress in docs/specifications/IMPLEMENTATION_STATUS.md, decisions in docs/decisions, limitations in KNOWN_LIMITATIONS.md and deviations in DEVIATIONS.md.
- Routine tests use the fixture backend only; live network tests run only in the manual live-integration workflow. Add a regression test for every defect fixed.
- Never choose a LICENSE, publish packages/images or deploy without explicit owner authorization.
