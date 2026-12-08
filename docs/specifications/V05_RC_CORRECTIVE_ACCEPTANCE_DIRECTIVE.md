# DRE-MCP — v0.5-RC TARGETED CORRECTIVE ACCEPTANCE DIRECTIVE

## 1. Authority and scope

The repository owner has reviewed the v0.5-RC acceptance report, Fireworks benchmark results and independent GitHub verification.

Execute this directive as a narrowly scoped continuation of:

- V05_RC_ACCEPTANCE_DIRECTIVE.md
- FIREWORKS_BENCHMARK_DIRECTIVE.md
- All applicable original specifications and governance requirements.

This directive supersedes previous instructions only where the owner has explicitly authorized a change.

Maintain the feature freeze.

Do not initiate a v0.6 feature-development cycle.

Preserve deterministic execution, the single MCP research tool, transport independence, backward compatibility, canonical evidence, opt-in compact evidence and lightweight standalone operation.

No internal generative model, auxiliary model, browser, GPU dependency or new public research-tool contract is authorized.

## 2. Consolidate PRs #32–#33

The owner authorizes merging PRs #32 and #33 after conflict resolution and final verification.

Independently reviewed heads:

- #32: 3ae2fe8
- #33: b808395

At independent review, #32 was mergeable and #33 was not mergeable.

Before merging:

- Verify current heads, changes, dependencies and applicable CI.
- Inspect benchmark records for credential exposure and unauthorized third-party content.
- Merge #32 using reviewed-head safeguards.
- Synchronize #33 with the resulting main branch using a history-preserving merge.
- Resolve conflicts without discarding acceptance records or benchmark evidence.
- Correct #33's stale title, which still states that no paid request has occurred.
- Revalidate applicable CI, documentation and deterministic benchmarks.
- Merge #33 only after successful verification.

Do not force-push, rewrite shared history or bypass branch protection.

Preserve and document the previously disclosed force-push deviation.

Record the resulting main commit and verify post-merge workflows.

Authorization for these merges does not extend to newly created corrective PRs.

## 3. Complete PR #34: process isolation as default

The owner authorizes implementation of `process` isolation as the default extraction mode.

Synchronize draft PR #34 with the latest validated acceptance baseline.

Complete:

- Updates to tests that assume the old `off` default.
- Preservation of regression-test coverage for explicit `off` mode.
- Read-only container compatibility using appropriately bounded writable temporary storage.
- REG-037 worker-start failure handling.
- Cross-platform installation and execution verification.
- Cache compatibility and cold-cache behavior.
- Migration documentation.
- Worker lifecycle, cancellation and cleanup tests.
- Updated performance measurements.

Do not simply weaken failing assertions.

Preserve these execution profiles:

- `off`: explicitly selected trusted-input compatibility mode.
- `process`: default general research mode.
- `strict`: fail-closed Linux profile required for processing untrusted content within the accepted trusted-deployment scope.

Document the precise security and resource guarantees of each profile.

Do not describe portable process isolation as equivalent to strict Linux sandboxing.

Keep #34 open for final owner review after implementation and verification.

## 4. Keep BUD-004 open

The owner explicitly requires REQ-BUD-004 to remain incomplete until its authoritative acceptance criteria are satisfied.

Changing the default to `process` does not independently close this requirement.

Preserve the distinction between:

- Per-document CPU enforcement.
- Per-worker memory enforcement.
- Whole-request CPU enforcement.
- Aggregate service memory enforcement.
- Wall-clock termination.
- Cooperative accounting.
- Platform-specific guarantees.

Reproduce the pathological HTML workload and verify that default process isolation prevents abandoned parser computation from continuing after cancellation or request completion.

Measure total worker-group memory as well as service-process RSS where possible.

Do not compare service RSS with total process-group memory as if they were identical.

Verify bounded worker startup failures, restart behavior and concurrency.

If whole-request CPU or cross-platform memory guarantees remain incomplete, retain BUD-004 as IN_PROGRESS.

Do not reinterpret or weaken the requirement to obtain a higher completion percentage.

Avoid major architectural redesign under this directive. Document any remaining redesign required for full closure.

## 5. Prioritize real-world evidence quality

The existing realworld_v1 evaluation contains:

- 14 legally reusable documents.
- 32 objectives.
- Quick-mode fact recall: 0.379.
- Standard-mode fact recall: 0.431.
- Four incorrect COMPLETE classifications per mode.
- Primary-source candidate inclusion: 1.0.
- Primary-source packet inclusion: 0.90 quick, 1.0 standard.

The principal issue is recovering the required facts from sources that have already been discovered.

Investigate failures by pipeline stage:

1. Download.
2. Document extraction.
3. Analysis truncation.
4. Passage segmentation.
5. Passage ranking.
6. Evidence selection.
7. Subject-value association.
8. Coverage classification.
9. Resource exhaustion.

Produce a per-objective failure attribution matrix.

Distinguish actual engine defects from ambiguous labels, unavailable evidence and legitimate budget exhaustion.

Do not pursue generic ranking improvements without identifying their effect on the measured failures.

## 6. Correct false COMPLETE classifications

Investigate all four real-world incorrect COMPLETE cases in each mode.

Prioritize deterministic subject-value association and evidence sufficiency.

Required facts must not be marked resolved merely because:

- The subject appears in a title.
- An unrelated number appears nearby.
- A passage repeats the question.
- A value belongs to a different entity.
- A required document was truncated.
- Extraction was terminated before relevant evidence was recovered.
- A lexical match lacks adequate factual support.

Preserve REG-031 and REG-036.

Retain the original c04 ambiguous benchmark case and its documented interpretation.

Add corrected regression cases without deleting inconvenient historical results.

The acceptance objective is zero known reproducible, unambiguous false COMPLETE classifications in the established regression corpus.

If that objective is not achieved, report the exact residual cases.

Prefer truthful PARTIAL or INSUFFICIENT_EVIDENCE outcomes over unsupported completeness.

## 7. Correct long-document evidence recovery

Investigate the 200,000-character analysis ceiling that truncates long specifications.

Evaluate narrowly scoped deterministic improvements such as:

- Bounded document segmentation.
- Section-aware passage selection.
- Incremental extraction.
- Query-directed passage prioritization.
- Preservation of headings and local context.
- Page-aware evidence selection.

Do not simply increase every document-size limit.

Preserve hard input, decompression, output, CPU, memory and wall-clock limits.

Ensure that relevant sections appearing late in a document can be recovered within the declared resource budget where feasible.

Preserve source hashes and citation locators.

Disclose incomplete processing.

Do not represent a truncated document as fully analyzed.

## 8. Review legitimate document-processing budget failures

Investigate the real 58-page PDF that requires approximately 5.7 seconds of CPU against the current 2-second per-document allowance.

Evaluate whether bounded incremental processing, selective extraction or document-specific resource allocation can improve evidence recovery.

Do not remove resource limits or grant unlimited processing time.

Any budget adjustment must:

- Remain explicitly bounded.
- Preserve the overall research deadline.
- Preserve strict-profile enforcement.
- Account for concurrent requests.
- Be benchmarked against the existing policy.
- Disclose trade-offs.

Keep default research query and fetch budgets unchanged unless a demonstrated defect requires correction.

## 9. Evaluate evidence-quality improvements fairly

Preserve realworld_v1 as the historical baseline.

Maintain separate calibration and held-out partitions.

Do not tune against held-out expected answers.

Previously inspected held-out cases must be treated as regression cases if used for implementation decisions.

Where practical, create an additional untouched validation partition using legally reusable sources and independently authored objectives.

Report:

- Fact recall.
- False COMPLETE counts.
- Appropriate abstention.
- Primary-source inclusion.
- Citation grounding.
- Numeric integrity.
- Contradiction preservation.
- Extraction success.
- Evidence packet size.
- CPU and memory.
- Backend latency.

Use the following provisional engineering objectives:

- Eliminate known unambiguous false COMPLETE regressions.
- Improve real-world fact recall by at least 15 percentage points where feasible.
- Preserve citation integrity.
- Avoid material resource-control regressions.
- Preserve the lightweight deterministic architecture.

These are evaluation targets, not guaranteed achievements.

Do not repeatedly tune until a small benchmark appears favorable.

Report missed targets and unfavorable results.

## 10. Authorize bounded search-result snapshot acquisition

The owner authorizes storage of legally permitted search-result metadata and reusable content only.

Before storing provider-derived search data, verify applicable retention and reuse terms.

Store only authorized material, including where permitted:

- Research objective.
- Search query.
- Result rank.
- Source URL.
- Publisher.
- Retrieval timestamp.
- Content hash.
- Independently created relevance labels.
- Reuse-authorized snippets or document content.

Exclude credentials, personal information, confidential material, sensitive URLs and restricted third-party content.

Public accessibility does not establish redistribution permission.

Record provenance, applicable terms and required attribution.

Do not add a project license.

Do not introduce a paid search provider.

Expand the existing real-world snapshot corpus within a finite scope, prioritizing representative held-out evaluation over corpus size.

Distinguish actual search snapshots from simulated search.

Reconcile DEV-007 and DEV-008 only where the corresponding work has actually been completed.

## 11. Reconcile REQ-TST-006

The owner explicitly authorizes the following interpretation:

- Reproducible locally executed inference benchmarks are valid evidence.
- Baseline A remains mandatory.
- Baseline B remains mandatory.
- Canonical and compact DRE comparisons remain applicable.
- Baseline C is conditional on auxiliary-model activation.
- The 850-case evaluation requirement remains mandatory.
- CPU and memory measurements remain mandatory.

Preserve the original requirement wording and record this owner-authorized interpretation.

Do not activate auxiliary models merely to produce Baseline C.

Do not falsely describe Baseline C as implemented or evaluated.

Reconcile existing benchmark inventories against the authoritative 850-case requirement.

Count unique cases and legitimate predefined test permutations separately.

Do not inflate counts through repeated execution of identical cases or arbitrary permutations.

Complete missing deterministic evaluation components where feasible.

The 850-case evaluation need not consist of 850 paid inference sessions unless the authoritative specification explicitly requires that interpretation.

Keep actual model-driven evaluation separately identified.

If the authoritative wording remains inconsistent with this authorized interpretation, document the discrepancy rather than silently rewriting it.

Do not mark TST-006 VERIFIED until all currently applicable acceptance criteria are satisfied.

## 12. Preserve Fireworks benchmark history

The previous Fireworks evaluation used:

- GLM 5.3 Flash.
- 20 matched objectives.
- 81 sessions.
- 248 inference requests.
- Conservative settled ledger: $0.088012600.
- Outstanding reservations: $0.
- Operational ceiling: $0.80.
- Remaining operational allowance at report: $0.711987400.
- Absolute cumulative authorization: $1.00.

Historical comparison against the fair A8 conventional baseline:

| Metric | A8 | DRE full | DRE compact |
|---|---:|---:|---:|
| Correct answers | 15/20 | 15/20 | 15/20 |
| Input tokens | 96,404 | 80,951 | 62,137 |
| Output tokens | 16,494 | 22,554 | 20,898 |
| Reasoning tokens | 6,352 | 11,012 | 10,099 |
| Median tool calls | 6 | 1 | 1 |
| Median inference requests | 4 | 2 | 2 |
| Median latency | 6.528 s | 7.325 s | 6.856 s |
| Calculated cost | $0.015358 | $0.018382 | $0.015552 |

Preserve all original records.

Do not claim demonstrated cost savings.

The next inference experiment should investigate whether improved evidence sufficiency reduces follow-up research and unnecessary reasoning or output consumption.

## 13. Additional Fireworks inference authorization

The owner authorizes a maximum of nine additional Fireworks benchmark sessions.

This is not a new dollar of spending.

The original cumulative expenditure ceiling of $1.00 remains active across every previous and subsequent request.

The original $0.80 operational reservation ceiling also remains active.

Execution remains restricted to the existing Codespace.

Before any new paid request:

1. Reconcile actual provider billing with the persistent ledger.
2. Verify cumulative session and request records.
3. Verify current model availability and pricing.
4. Verify billing conditions and account spending controls.
5. Complete the evidence-quality corrections.
6. Complete deterministic verification of the modified pipeline.
7. Verify spending-control regression tests through GitHub Actions.

If actual billing reconciliation requires an owner action, stop and request that specific action.

Do not reset, recreate or replace the spending ledger to recover previously consumed allowance.

Do not interpret the remaining monetary balance as authorization for additional sessions beyond nine.

## 14. Correct spending-control claims

The previous independent review identified uncertainty about the Fireworks harness's description of its input-token reservation as guaranteed.

Provider-side formatting, model-specific tokenization and reasoning-token limits may not be fully established.

Review:

- Input-token upper bounds.
- Provider-added context.
- Tool-schema formatting.
- Maximum billable completion tokens.
- Reasoning-token inclusion.
- Failed-request accounting.
- Pricing changes.
- Ledger recovery.

Observed successful bounds do not establish a universal guarantee.

Correct documentation accordingly.

Use provider-enforced spending controls where available.

Preserve conservative pre-request reservations and the existing operational ceiling.

If a credible expenditure bound cannot be established, do not execute additional paid inference.

No automatic retries, credit purchases or alternative paid providers are authorized.

## 15. Design the nine-session corrective pilot

Use no more than three matched objectives across three conditions.

Recommended conditions:

- A: fair conventional research baseline.
- Bc-old: validated previous compact DRE.
- Bc-new: corrected compact DRE.

Use GLM 5.3 Flash unless the owner separately authorizes another model.

Use identical model settings, source snapshots, objective requirements, answer instructions and fair session limits across conditions.

Do not handicap conventional research through an artificially restrictive inference-round limit.

Select objectives before execution, prioritizing:

- A demonstrated evidence-recovery failure.
- A long-document or multi-source objective.
- An objective associated with repeated research or unnecessary reasoning.

If concise-answer instructions are evaluated, apply equivalent instructions across all three conditions.

Do not attribute improvements from changed prompts solely to DRE.

Record:

- Correctness.
- Required-fact coverage.
- Grounded citations.
- Primary-source quality.
- Follow-up research.
- Input tokens.
- Output tokens.
- Reasoning tokens.
- Inference requests.
- Tool calls.
- Latency.
- Calculated cost.
- Actual billed cost where available.

The sample is diagnostic, not statistically conclusive.

Stop if evidence-quality corrections are unverified, billing is unreconciled or spending guarantees cannot be established.

## 16. Verify the non-publishing release workflow

After merging the validated acceptance changes into main, verify the exact release workflow and its execution path.

The previous authorization for non-publishing execution remains active.

Confirm that the workflow cannot:

- Publish packages.
- Push container images.
- Create release tags.
- Create public releases.
- Upload unauthorized distributable artifacts.
- Deploy services.
- Modify licensing.

If the token still cannot dispatch the workflow, provide the owner with precise manual instructions and the validated commit reference.

Do not bypass permission restrictions.

Do not mark GOV-001 VERIFIED until the actual required workflow has executed successfully.

GOV-007 and applicable publication-dependent portions of GOV-008 remain blocked.

## 17. Preserve determinism and security findings

REG-011 remains unresolved.

Preserve the clock-pinned regression tests and diagnostic logging.

Do not claim the original flake has been fixed without evidence.

Continue investigating it only when new reproducible evidence is available.

Preserve the verified conditional treatment of SEC-005.

Browser activation must remain fail-closed.

Do not introduce browser functionality.

Retain all existing parser sandbox, SSRF, authentication, tenant isolation, shared resource-control and audit protections.

No paid independent security services are authorized.

Do not characterize automated engineering tests as an independent penetration test.

No public exposure is authorized.

## 18. Verification and repository governance

Continue GitHub Actions First for substantial builds, tests, deterministic benchmarks, packaging and documentation verification.

Paid Fireworks inference is prohibited in GitHub Actions.

Claude benchmark inference remains blocked.

Preserve:

- Continuous README governance.
- CLAUDE.md and AGENTS.md consistency.
- Requirement traceability.
- Historical benchmark results.
- Benchmark-validity classifications.
- Failed-run records.
- Architecture decision records.
- Known limitations.
- Deviation records.

Do not force-push.

Do not commit credentials.

Do not weaken tests to obtain passing CI.

Do not create unrelated requirements.

Do not classify environmental benchmark failures as successful measurements.

Use bounded retries for external-provider failures.

## 19. Final completion report

Create:

docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_REPORT.md

Include:

1. Merge outcomes for #32–#33 and resulting main commit.
2. PR #34 implementation and verification.
3. Default isolation migration and compatibility results.
4. BUD-004 enforcement guarantees and remaining gaps.
5. Real-world per-objective failure attribution.
6. Before-and-after recall and false COMPLETE results.
7. Long-document and PDF processing results.
8. CPU, memory and latency impacts.
9. Real-world snapshot acquisition and reuse records.
10. DEV-007 and DEV-008 status.
11. TST-006 interpretation and component-level verification.
12. Actual 850-case evaluation progress.
13. Fireworks billing reconciliation.
14. Additional inference sessions executed, if any.
15. Cumulative spending and outstanding reservations.
16. Paired inference results, if obtained.
17. Release-workflow verification or exact owner-action blocker.
18. All applicable CI references.
19. Updated mandatory and optional requirement classifications.
20. Remaining defects, deviations and blockers.
21. New corrective PRs awaiting review.
22. Final recommendation for internal v0.5-RC acceptance.
23. Explicit confirmation of no unauthorized spending, Claude benchmarking, licensing, publication or deployment.

Do not fabricate unavailable measurements.

Do not hide missed targets.

## 20. Execution order and stopping condition

Proceed in this order:

1. Verify and merge #32–#33.
2. Complete and verify #34.
3. Analyze real-world evidence failures.
4. Correct false COMPLETE and long-document recovery defects.
5. Acquire authorized search snapshots and perform bounded validation.
6. Reconcile and progress the 850-case evaluation.
7. Verify non-publishing release mechanics.
8. Reconcile Fireworks billing.
9. Execute up to nine additional sessions only if every prerequisite is satisfied.
10. Complete final regression, security and resource-control verification.
11. Update all engineering records.
12. Submit focused corrective PRs for owner review.
13. Produce the final corrective acceptance report.
14. Stop development.

Do not automatically merge new corrective PRs.

Do not automatically begin another optimization phase.

Do not introduce optional AI capabilities.

If a task is blocked, document it and continue independent authorized work.

The objective is a finite corrective acceptance milestone, not indefinite development.

Prioritize correctness before efficiency, enforceable guarantees before verification percentages, and measured evidence before architectural complexity.

Begin execution now.
