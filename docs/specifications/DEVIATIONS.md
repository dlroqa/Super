# Deviations

Material deviations from the specification require owner approval. None of the entries below
changes a security property, invariant or public contract; they are recorded so nothing is silent.

| ID | Specification text | What was done | Kind | Approval |
|---|---|---|---|---|
| DEV-001 | Workflow responsibilities ci, integration, mcp-compliance, security, build, container (separate) | Consolidated as jobs in `ci.yml` ("may consolidate files" is permitted) | implementation detail | not required |
| DEV-002 | Retain syndication lineage | Lineage disclosed in `limitations` instead of a new packet field, to keep the contract exact (ADR-0005) | implementation detail | not required |
| DEV-003 | BM25 via a library | Own implementation; `rank-bm25` unmaintained (ADR-0003) | implementation detail | not required |
| DEV-004 | `objective` echoed in packet | Echo shortened to 512 chars with disclosure (ADR-0005) | implementation detail | not required |
| DEV-005 | Release publishing | Not implemented; requires owner authorization and LICENSE | blocked item, not a substitution | pending owner |
| DEV-006 | Preserve meaningful conflicts | Conflicting near-duplicate passages are both kept and flagged in `limitations` ("Possible conflict: eX vs eY") rather than in a new packet field, keeping the contract exact (ADR-0008) | implementation detail | not required |
| DEV-007 | V05 §11: "Create a reproducible, appropriately sourced evaluation corpus using real search-result snapshots" | Methodology, schema and replay design only ([REAL_WORLD_SNAPSHOTS.md](../benchmarks/REAL_WORLD_SNAPSHOTS.md)); no corpus acquired | blocked item, not a substitution: storing third-party content in a public repository needs the owner's source and terms decision | pending owner |
| DEV-008 | V05 §20: "Expand real-world document validation using appropriately licensed or public-domain materials" | Generated fixtures and seeded fuzzing only; no third-party documents committed | blocked item: same owner decision as DEV-007 | pending owner |
| DEV-009 | V05 §43 step 22: focused PRs | PR #31 merges both open stacks so that the security review and one CI run cover the integrated code; its own change is the last commit | process: the stacks stay individually reviewable (#21–#30) | not required |

Review 2026-12-05: DEV-001 to DEV-005 were re-checked against MASTER_SPECIFICATION and are still
accurate. None weakens a security property, invariant or the public contract. The audit also
corrected one status misrepresentation that was not a deviation: REQ-PKG-002 (compose) had been
marked VERIFIED without any CI run of `compose.yaml`. It is now IMPLEMENTED until the
`compose-live` job passes.
