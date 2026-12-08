# DRE-MCP persistent agent instructions

Before implementation read all three files completely:

- docs/specifications/MASTER_SPECIFICATION.md
- docs/specifications/DAY_ONE_DIRECTIVE.md
- docs/specifications/README_GOVERNANCE.md

They form one unified specification: master governs architecture; day-one governs sequencing; README governs ongoing documentation. Follow existing repository and higher-priority safety/authorization instructions. Preserve INV-001–020 and DOC-001–010; trace every mandatory requirement. GitHub Actions first for substantial rendering/building/testing/benchmarking/validation. Update README with every relevant implementation change; no verified status without applicable CI evidence. No generative LLM in baseline research, one public MCP research tool, transport-independent core, hard budgets and foundational security before network access. No silent deviations or fabricated results. Record actual progress, decisions, limitations and blockers. Begin Phase 0 and proceed into real implementation. On resume, read implementation status, traceability and recent CI before choosing next task. Do not overwrite existing user changes or publish without permission.

## Current phase: v0.5-RC corrective acceptance (2026-12-08)

The authoritative instructions for this phase are three owner directives, saved verbatim:

- docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md (current; narrowly scoped continuation of the two below; authorizes the process default in PR #34, nine more Fireworks sessions within the same USD 1.00, and merges of #32-#33 only)
- docs/specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md (primary; governs the phase)
- docs/specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md (supplement; narrow exception to the inference suspension)

Read all three completely before continuing, and reread them after any context compaction, interruption or restart. They supplement the three files above; where boundaries differ, the stricter one wins.

- Feature freeze: only requirement closure, demonstrated defects, security/resource-control weaknesses, missing verification evidence, acceptance-required reproducibility, and authorized real-world evaluation.
- Paid inference: at most 9 further sessions, only after every corrective §13 prerequisite; Fireworks.ai standard serverless only, from this Codespace only, cumulative ceiling USD 1.00 (operational reservation ceiling 0.80), enforced by the persistent ledger before every request. Never in GitHub Actions. Never print, log or commit `FIREWORKS_API_KEY`. Claude model-driven benchmarking stays blocked.
- Authorized merges are PRs #21–#33 only (#32 and #33 merged 2026-12-08, main 1372e37); #34 and new corrective PRs stay open for owner review.
- Still unauthorized: licence selection, tags, publishing packages/images, deployment, v1.0 designation, paid security services, other paid providers or services.

## Repository working rules (added during Phase 0; keep CLAUDE.md and AGENTS.md identical)

- README governance is mandatory: update README.md in the same change as any material change to functionality, architecture, configuration, installation, performance, security or usage. Never mark a capability VERIFIED in README or the matrix without a recorded passing GitHub Actions run.
- Requirement status lives in docs/specifications/traceability.yaml; regenerate REQUIREMENTS.md and TRACEABILITY_MATRIX.md with `python scripts/gen_traceability.py` (CI runs `--check`). After CI passes, record runs under `ci_runs` and use `--promote`.
- Regenerate README generated sections with `python scripts/check_docs.py --write`; CI checks staleness, status rules, diagrams, examples and the core/adapter import boundary.
- Record progress in docs/specifications/IMPLEMENTATION_STATUS.md, decisions in docs/decisions, limitations in KNOWN_LIMITATIONS.md and deviations in DEVIATIONS.md.
- Routine tests use the fixture backend only; live network tests run only in the manual live-integration workflow. Add a regression test for every defect fixed.
- Never choose a LICENSE, publish packages/images or deploy without explicit owner authorization.
