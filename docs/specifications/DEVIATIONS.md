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

Review 2026-12-05: DEV-001 to DEV-005 were re-checked against MASTER_SPECIFICATION and are still
accurate. None weakens a security property, invariant or the public contract. The audit also
corrected one status misrepresentation that was not a deviation: REQ-PKG-002 (compose) had been
marked VERIFIED without any CI run of `compose.yaml`. It is now IMPLEMENTED until the
`compose-live` job passes.
