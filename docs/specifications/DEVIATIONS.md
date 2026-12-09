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
| DEV-007 | V05 §11: "Create a reproducible, appropriately sourced evaluation corpus using real search-result snapshots" | Methodology, schema and replay design only ([REAL_WORLD_SNAPSHOTS.md](../benchmarks/REAL_WORLD_SNAPSHOTS.md)); no corpus acquired. **2026-12-08 (V05-RC §17):** owner authorized storage; `realworld_v1` acquired: 14 real documents with verified reuse terms, 32 objectives, hash-checked replay ([REAL_WORLD_EVAL.md](../benchmarks/REAL_WORLD_EVAL.md)). **Still open:** real search-result snapshots (search is fixture BM25 over the documents); live SearXNG result storage and its terms are not done **Corrective §10 (2026-12-08):** `realworld_v2`: 33 real search result lists (150 results, English Wikipedia via a local SearXNG `mediawiki` engine, CC BY-SA 4.0, recorded with timestamps) and a record/replay harness (`benchmarks/snapshot_realworld.py`); page acquisition refused by Wikimedia's robot policy (HTTP 403, contact User-Agent needs owner approval), so no page-level replay is scored | partially reconciled: real documents yes; real search result lists yes; replayable pages for them no | open (pages, owner action) |
| DEV-008 | V05 §20: "Expand real-world document validation using appropriately licensed or public-domain materials" | Generated fixtures and seeded fuzzing only; no third-party documents committed. **2026-12-08:** real EIA PDF (58 pages) and XLSX (28 sheets) validated: fact recall 3/3 and 2/2 with page/sheet attribution; the PDF needs 5.7 s CPU (> 2 s default allowance) and the XLSX hits the 1M-character cap ([REAL_WORLD_EVAL.md](../benchmarks/REAL_WORLD_EVAL.md)). No real DOCX/PPTX with clear terms found. **Corrective §8:** the real PDF now yields its first pages within the CPU allowance instead of being killed (REG-043) | partially reconciled: PDF and XLSX yes; DOCX and PPTX on generated fixtures only | open (DOCX, PPTX) |
| DEV-009 | V05 §43 step 22: focused PRs | PR #31 merges both open stacks so that the security review and one CI run cover the integrated code; its own change is the last commit | process: the stacks stay individually reviewable (#21–#30) | not required |
| DEV-010 | MASTER "GitHub Actions first": no force pushes | Two disclosed process deviations: PR #22's branch was rebased and force-pushed (`021f55b` -> `d5d964a`, a CHANGELOG line), and `feature/rc-fireworks-benchmark` (PR #33) was pushed with `--force-with-lease` after a rebase (GitHub event 2026-12-08T13:46:41Z). Only unreviewed commits by the same session were replaced; nothing was merged or lost. Since then stacked branches are updated by merge. The corrective phase (PRs #32–#34 consolidation) used no force-push | process deviation, disclosed | recorded for owner review (corrective §2) |

Review 2026-12-05: DEV-001 to DEV-005 were re-checked against MASTER_SPECIFICATION and are still
accurate. None weakens a security property, invariant or the public contract. The audit also
corrected one status misrepresentation that was not a deviation: REQ-PKG-002 (compose) had been
marked VERIFIED without any CI run of `compose.yaml`. It is now IMPLEMENTED until the
`compose-live` job passes.
