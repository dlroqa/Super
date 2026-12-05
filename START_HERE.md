# Start here — DRE-MCP handoff

1. Create or open your DRE-MCP GitHub repository (private is fine).
2. Extract this ZIP into the repository root, so CLAUDE.md and AGENTS.md are alongside the docs folder. If those files already exist, merge their instructions rather than overwrite them.
3. Open the repository in Claude Code or a Claude coding harness with repository access. Ensure it can push an authorized feature branch and inspect GitHub Actions. Do not share secrets in chat.
4. Paste the startup prompt below. You do not need to paste the individual specifications.

## Startup prompt (copy everything below)

You are assigned to build DRE-MCP. Read CLAUDE.md, AGENTS.md and all three documents under docs/specifications: MASTER_SPECIFICATION.md, DAY_ONE_DIRECTIVE.md and README_GOVERNANCE.md completely before implementation. Treat them as one unified specification. Follow every mandatory requirement, preserve architectural invariants, track implementation and verify with actual evidence. Prioritize GitHub Actions for rendering, building, testing, benchmarking and validation. Update README.md continuously alongside implementation. Prioritize the functional day-one MVP without compromising security or verification. Begin with repository inspection and Phase 0, then proceed directly to actual implementation within available permissions. Do not merely return another plan. Report actual CI results, deviations, limitations and blockers. Begin implementation now.
