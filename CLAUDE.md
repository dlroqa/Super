# DRE-MCP persistent agent instructions

Before implementation read all three files completely:

- docs/specifications/MASTER_SPECIFICATION.md
- docs/specifications/DAY_ONE_DIRECTIVE.md
- docs/specifications/README_GOVERNANCE.md

They form one unified specification: master governs architecture; day-one governs sequencing; README governs ongoing documentation. Follow existing repository and higher-priority safety/authorization instructions. Preserve INV-001–020 and DOC-001–010; trace every mandatory requirement. GitHub Actions first for substantial rendering/building/testing/benchmarking/validation. Update README with every relevant implementation change; no verified status without applicable CI evidence. No generative LLM in baseline research, one public MCP research tool, transport-independent core, hard budgets and foundational security before network access. No silent deviations or fabricated results. Record actual progress, decisions, limitations and blockers. Begin Phase 0 and proceed into real implementation. On resume, read implementation status, traceability and recent CI before choosing next task. Do not overwrite existing user changes or publish without permission.

## Current phase: v0.5-RC mandatory verification and closure (2026-12-09)

The authoritative instructions for this phase are four owner directives, saved verbatim:

- docs/specifications/V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md (current; authorizes merging #34 and #35 only, the 850-case deterministic suite, Wikimedia acquisition with User-Agent `DRE-MCP/0.5-RC (https://github.com/dlroqa/Super)`, a BUD-004 architecture proposal and a bounded experimental prototype, and a conservative USD 0.0553 Fireworks debit)
- docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md (continuation; process default, nine Fireworks sessions within the same USD 1.00)
- docs/specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md (primary; governs the phase)
- docs/specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md (supplement; narrow exception to the inference suspension)

Read all four completely before continuing, and reread them after any context compaction, interruption or restart. They supplement the three files above; where boundaries differ, the stricter one wins.

- Feature freeze: only requirement closure, demonstrated defects, security/resource-control weaknesses, missing verification evidence, acceptance-required reproducibility, and authorized real-world evaluation. Freeze ranking and evidence selection unless a newly demonstrated material defect requires correction; never tune against validation labels (eval850_v1 validation partition, realworld_v2).
- Paid inference: at most 9 further sessions, only after every closure §16 prerequisite (including a credible spending-enforcement mechanism); Fireworks.ai standard serverless only, GLM 5.3 Flash, from this Codespace only; cumulative ceiling USD 1.00 (operational 0.80) with the conservative debit counted (combined 0.1433126, remaining operational 0.6566874). The Fireworks account is shared: never change its spending limit, billing, reload, payment methods or quotas, and never create or rotate credentials. Never in GitHub Actions. Never print, log or commit `FIREWORKS_API_KEY`. Claude model-driven benchmarking stays blocked.
- Authorized merges: PRs #21–#35 only (#34 merged 2026-12-09 as 5534cb0). Newly created PRs stay open for owner review. The BUD-004 prototype stays experimental, off the default path, and is not a major redesign.
- Still unauthorized: licence selection, tags, publishing packages/images, deployment, v1.0 designation, paid security services, other paid providers or services, new paid accounts or credits.

## Repository working rules (added during Phase 0; keep CLAUDE.md and AGENTS.md identical)

- README governance is mandatory: update README.md in the same change as any material change to functionality, architecture, configuration, installation, performance, security or usage. Never mark a capability VERIFIED in README or the matrix without a recorded passing GitHub Actions run.
- Requirement status lives in docs/specifications/traceability.yaml; regenerate REQUIREMENTS.md and TRACEABILITY_MATRIX.md with `python scripts/gen_traceability.py` (CI runs `--check`). After CI passes, record runs under `ci_runs` and use `--promote`.
- Regenerate README generated sections with `python scripts/check_docs.py --write`; CI checks staleness, status rules, diagrams, examples and the core/adapter import boundary.
- Record progress in docs/specifications/IMPLEMENTATION_STATUS.md, decisions in docs/decisions, limitations in KNOWN_LIMITATIONS.md and deviations in DEVIATIONS.md.
- Routine tests use the fixture backend only; live network tests run only in the manual live-integration workflow. Add a regression test for every defect fixed.
- Never choose a LICENSE, publish packages/images or deploy without explicit owner authorization.
