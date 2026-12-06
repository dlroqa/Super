# Continuous README governance
README.md is the living public representation of actual software. Update it in the same logical change as material functionality, architecture, configuration, installation, performance, security or usage. Never postpone until release.

| ID | Requirement |
|---|---|
| DOC-001 | Accurate current implementation |
| DOC-002 | Documentation accompanies relevant changes |
| DOC-003 | Planned distinct from implemented |
| DOC-004 | Performance claims cite measured evidence |
| DOC-005 | Installation and examples validated |
| DOC-006 | GitHub Actions validates documentation |
| DOC-007 | README synchronized with public interfaces |
| DOC-008 | Diagrams reflect architecture |
| DOC-009 | Known limitations visible |
| DOC-010 | No misrepresentation of status |

Add these IDs to traceability. Classify capabilities PLANNED / IN DEVELOPMENT / IMPLEMENTED / VERIFIED / EXPERIMENTAL / BLOCKED / DEPRECATED. VERIFIED requires applicable CI success. Maintain consistency with implementation status and traceability.

README sections: identity/overview, development status, objectives, architectural principles, system diagram, traditional vs DRE workflow, current and planned capabilities, supported interfaces, system requirements, install, quick start, MCP/REST/SDK/CLI examples, provider config, profiles and budgets, cache/retrieval policies, security, benchmarks, GitHub Actions, repository structure, roadmap, limitations, contributions, license/acknowledgments. Clearly label unavailable sections; no hypothetical commands presented as working.

Phase updates: 0 mission/roadmap/governance/CI/status; 1 contracts/state machine/budgets/query/core; 2 provider/parallel/extraction/ranking/provenance/security; 3 cache/coalescing/dedup/compression/token/coverage; 4 actual MCP schema and transports/REST/SDK/CLI/tested hosts; 5 optional browser/semantic/LLMLingua/dependencies/measured gains; 6 auth/tenant/resource/deployment/security/reliability; 7 verified installation/platforms/package/Docker/capability matrix/benchmark/release/limitations.

CI documentation checks: markdown formatting, internal links, bounded separate external link checks, Mermaid syntax and rendering, code/config examples, JSON/YAML validation, install smoke tests, MCP/REST/SDK/CLI examples, public contract consistency, status consistency, benchmark artifact references and required sections. Upload rendered previews/diagnostics where useful. Routine PR checks must not depend on unreliable live websites. Never claim rendering success without successful CI.

Derive shared technical facts from schemas/config/profiles/package metadata/CLI help/MCP definitions/status/benchmark artifacts where practical; mark generated sections and detect staleness in CI. Avoid unnecessary codegen. Version-controlled Mermaid diagrams for system/pipeline/MCP/cache/budgets/evidence/security; distinguish implemented/planned/optional. README may link detailed diagrams rather than duplicate them.

Performance: distinguish targets, hypothetical examples, simulations, measured backend/end-to-end and verified inference savings. Claims link commit, config, runner/hardware, dataset, baseline, date, cold/warm and limitations. Unmeasured = NOT MEASURED.

PR checklist: requirements, invariants, tests, README (or justified no change), diagrams, examples, statuses, traceability, limitations, CI. Documentation-only changes also validated. Update CLAUDE.md and AGENTS.md to enforce this policy.

Milestone VERIFIED only with implemented behavior, passing tests, current README/architecture/examples/status/limitations, applicable GitHub Actions and updated traceability. Documentation failure blocks verification; never bypass for deadline. Accuracy over marketing, evidence over claims, synchronization over duplication.
