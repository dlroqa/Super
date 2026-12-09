# DRE-MCP — v0.5-RC MANDATORY VERIFICATION AND CLOSURE DIRECTIVE

## 1. Authority and scope

The repository owner has reviewed the corrective acceptance report and independently verified PRs #34 and #35.

This directive supplements all existing authoritative specifications, including:

- V05_RC_ACCEPTANCE_DIRECTIVE.md
- FIREWORKS_BENCHMARK_DIRECTIVE.md
- V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md
- Original master specifications and governance directives.

Save this directive verbatim as:

docs/specifications/V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md

Update CLAUDE.md and AGENTS.md to reference it.

Maintain the feature freeze.

Do not initiate another major development cycle.

The primary objectives are:

1. Consolidate the validated corrective implementation.
2. Complete the mandatory 850-case deterministic evaluation.
3. Establish independent real-world validation.
4. Investigate the smallest feasible architecture for closing BUD-004.
5. Resolve remaining verification blockers.

Preserve the deterministic research core, single MCP super tool, transport independence, canonical evidence, opt-in compact representation and lightweight standalone operation.

No auxiliary models, embeddings, neural ranking, browser rendering, OCR, new public research tools or unrelated capabilities are authorized.

## 2. Merge PRs #34 and #35

The owner authorizes sequential merging after integrated verification.

Independently reviewed heads:

- #34: 61b789a
- #35: 7915101

Latest independently confirmed successful workflows:

### PR #34

- CI: 48136941085
- Documentation: 48136941094
- Benchmarks: 48136941216

### PR #35

- CI: 48140813397
- Documentation: 48140812937
- Benchmarks: 48140812882

Both PRs were mergeable at independent review. PR #34 remained a draft.

Before merging:

- Verify current heads and all subsequent changes.
- Inspect actual benchmark outcome classifications.
- Confirm applicable required checks pass on the exact reviewed heads.
- Complete PR #34's review status.
- Merge #34 first.
- Synchronize #35 with the resulting main using a history-preserving merge.
- Resolve any conflicts.
- Verify the integrated implementation under the new process-isolation default.
- Merge #35 only after applicable integrated verification succeeds.
- Verify post-merge CI and record the resulting main commit.

Do not bypass branch protections.

Do not force-push.

Do not merge on the basis of earlier equivalent code when the current required checks fail.

Record the earlier #32 merge despite failed current-head verification as a governance deviation. Preserve the subsequent successful main CI as separate evidence.

Authorization to merge #34 and #35 does not authorize merging newly created PRs.

## 3. Preserve corrected engineering baseline

Preserve the verified process-isolation default and REG-038 through REG-044.

Historical realworld_v1 results:

- Quick recall: 0.379 to 0.621.
- Standard recall: 0.431 to 0.672.
- Incorrect COMPLETE: 4 to 0 per mode.
- Former held-out improvement: approximately 11 percentage points.
- Remaining evidence-selection misses: 11 quick, 10 standard.

The existing realworld_v1 corpus is now primarily a regression corpus because its held-out labels were inspected during defect analysis.

Do not claim independent generalization from those results.

Freeze current ranking and evidence-selection behavior unless a newly demonstrated material defect requires correction.

Do not tune against the new independent validation set.

## 4. Complete the mandatory 850-case evaluation

The owner explicitly authorizes construction and execution of the structured deterministic evaluation suite.

The requirement remains mandatory.

Current inventory:

- 66 unique scored end-to-end cases.
- 784 additional cases required.
- 84 component-level ranking cases, counted separately.
- 16 unscored realworld_v2 objectives.

Use this proposed allocation as an initial planning structure:

| Category | Target |
|---|---:|
| Factual research | 100 |
| Numerical and quantitative facts | 100 |
| Dates, versions and temporal facts | 75 |
| Multi-source research | 100 |
| Technical documentation and specifications | 100 |
| Contradictory evidence | 75 |
| Unanswerable objectives | 75 |
| Long-document extraction | 75 |
| Authoritative source selection | 75 |
| Budget, failure and concurrency scenarios | 75 |
| Total | 850 |

Reconcile this allocation with the authoritative TST-006 acceptance criteria.

Adjust category allocations where technically justified, while preserving the total and required coverage.

Count existing qualifying cases toward the total without duplication.

## 5. Evaluation corpus integrity

Use a mixture of:

- Deterministically generated ground-truth fixtures.
- Independently authored objectives.
- Verified legally reusable real-world materials.
- Controlled provider-failure scenarios.
- Controlled resource-exhaustion scenarios.
- End-to-end concurrency scenarios.

Each counted case must represent a meaningful distinct research or operational scenario.

Do not inflate the inventory using:

- Repeated executions.
- Random seeds alone.
- Cosmetic question variations.
- Arbitrary configuration permutations.
- Unit-test counts.
- Load-test request counts.
- Unscored objectives.
- Duplicate expected answers disguised as independent scenarios.

Record stable case identifiers, category, provenance, expected facts, expected outcomes and evaluation criteria.

Keep synthetic, real-world, regression and independent-validation results separately identifiable.

Use automated integrity checks to detect duplicate cases, missing labels and incomplete evaluations.

Do not create 850 trivial cases merely to satisfy a numerical requirement.

## 6. Calibration and independent validation

Establish separate calibration, regression and untouched validation partitions.

Freeze independent-validation objectives and expected results before evaluating the candidate implementation.

Where practical:

- Record corpus hashes.
- Freeze the evaluated implementation revision.
- Keep validation labels out of implementation and tuning workflows.
- Score through a dedicated evaluator.
- Record any subsequent label inspection or partition contamination.

Once a validation case influences an implementation decision, identify it as calibration or regression evidence rather than untouched validation.

Do not claim independent third-party validation merely because the partition is held out.

A single-author evaluation has limitations that must remain disclosed.

## 7. Execute the deterministic suite

Use GitHub Actions as the authoritative substantial evaluation environment.

Do not execute 850 paid inference sessions.

Evaluate the applicable deterministic research pipeline and ordinary conventional baseline using reproducible captured or generated inputs.

Measure where relevant:

- Required-fact recall.
- Citation grounding.
- Primary-source inclusion.
- Numerical integrity.
- Contradiction preservation.
- Appropriate abstention.
- Incorrect COMPLETE classifications.
- Evidence packet size.
- Search and fetch counts.
- Backend latency.
- CPU consumption.
- Memory consumption.
- Cancellation.
- Budget enforcement.
- Concurrent-request behavior.
- Failure recovery.

Use category-appropriate metrics rather than applying irrelevant metrics to every case.

Preserve VALID_PASS, VALID_TARGET_MISS, INVALID_ENVIRONMENT, INCOMPLETE and EXECUTION_FAILURE classifications.

Report the actual number of uniquely scored valid cases.

Do not classify an evaluation as complete solely because 850 cases were generated.

Use bounded CI workloads and avoid unnecessary infrastructure costs.

## 8. Reconcile TST-006

Preserve the original requirement wording and the owner-authorized interpretation:

- Reproducible local actual inference evidence is acceptable.
- Baseline A remains mandatory.
- Baseline B remains mandatory.
- Canonical and compact comparisons remain applicable.
- Baseline C is conditional on auxiliary-model activation.
- The 850-case evaluation remains mandatory.
- CPU and memory measurements remain mandatory.

Do not activate auxiliary models merely to evaluate Baseline C.

Distinguish deterministic baseline comparisons from actual primary-model inference comparisons.

The earlier Claude and Fireworks pilots remain historical actual inference evidence.

Completing 850 deterministic cases does not automatically establish that every other TST-006 acceptance component is satisfied.

Promote the requirement only when its complete currently applicable acceptance criteria are supported by recorded evidence.

## 9. Complete authorized Wikimedia acquisition

The repository owner authorizes this User-Agent contact reference:

DRE-MCP/0.5-RC (https://github.com/dlroqa/Super)

Use it only for the authorized acquisition workflow and subject to applicable Wikimedia policies.

Verify current official access, identification, retention and rate-limit requirements.

Do not expose the owner's personal email address or other private information.

Ensure the project reference provides an appropriate operator contact mechanism where required.

Prefer documented access endpoints.

Use bounded concurrency, caching and conservative request rates.

Respect HTTP 403, HTTP 429, retry instructions and applicable access restrictions.

Do not circumvent access controls or repeatedly attempt prohibited access.

If Wikimedia requires additional contact information or refuses access, stop the affected acquisition and document the blocker.

Alternative legally reusable sources may be used within the existing corpus authorization.

## 10. Complete realworld_v2 validation

Preserve the 16 pre-authored objectives and 33 captured search-result lists.

Complete permitted document acquisition where possible.

Record:

- Source URLs.
- Retrieval timestamps.
- Content hashes.
- Applicable reuse rights.
- Attribution requirements.
- Acquisition failures.
- Search-result order.
- Exact replay conditions.

Preserve all required third-party notices.

Do not add a project license.

Score the new corpus against the frozen integrated implementation.

Compare real search-result replay with earlier simulated-search results.

Report evidence-quality weaknesses without immediately tuning the engine against the validation set.

If acquisition fails, retain DEV-007 as incomplete.

Do not represent unscored objectives as completed validation.

Preserve DEV-008 limitations concerning the absence of real DOCX and PPTX evaluation materials unless genuinely resolved.

## 11. BUD-004 architecture proposal

The repository owner authorizes a focused architecture proposal and bounded prototype.

Major architectural redesign is not authorized without further owner review.

BUD-004 remains IN_PROGRESS.

Current gaps include:

- No hard whole-request CPU ceiling.
- Cooperative in-process ranking, coverage, compression and serialization.
- Request CPU overshoot under concurrency.
- No equivalent hard memory guarantee on macOS or Windows.
- Service-wide memory enforcement limited to configured strict Linux environments.

Evaluate the smallest feasible enforcement architecture.

Compare at least:

1. Existing parser isolation with cooperative remaining stages.
2. Supervised per-request execution processes.
3. Linux cgroup-backed request or worker-group enforcement.
4. A minimal hybrid approach that preserves existing architecture.

For each option, document:

- Enforcement scope.
- CPU accounting and termination mechanism.
- Memory accounting and enforcement.
- Cancellation behavior.
- Process-tree cleanup.
- IPC requirements.
- Cache interaction.
- Authentication and tenant context.
- Concurrent-request behavior.
- Platform support.
- Startup and runtime overhead.
- Security implications.
- Packaging complexity.
- Compatibility and migration implications.

Recommend the smallest architecture that can satisfy the authoritative requirement.

Do not assume the most complex option is necessarily preferable.

## 12. Bounded BUD-004 prototype

Implement only a narrowly scoped experimental prototype, isolated from the production default.

Use synthetic controlled workloads.

The prototype should demonstrate whether supervised execution can bound CPU-intensive non-parser stages and terminate work reliably.

Measure:

- Cumulative request CPU consumption.
- Configured CPU allowance.
- Enforcement overshoot.
- Wall-clock termination.
- Process-group memory.
- Cancellation latency.
- Process cleanup.
- Startup overhead.
- Warm execution overhead.
- IPC overhead.

Include concurrent-request testing.

Preserve explicit distinctions between:

- CPU bandwidth and cumulative CPU-time limits.
- Virtual address space and resident memory.
- Per-process and process-group limits.
- Measured enforcement latency and exact kernel guarantees.

Do not describe the prototype as production-ready.

Do not introduce mandatory runtime dependencies.

Do not alter the public contract or default architecture.

Keep the prototype on a separate branch or experimental benchmark path.

Submit an architecture decision proposal and prototype results for owner review before proceeding with major implementation.

BUD-004 must remain open unless its full authoritative guarantees are actually satisfied.

## 13. Investigate REG-039

REG-039 concerns an intermittent unexplained strict-container termination.

Investigate using bounded controlled diagnostics.

Capture where available:

- Container exit status.
- Worker exit status.
- cgroup memory events.
- OOM counters.
- Resource-limit signals.
- Supervisor state.
- Last completed test stage.
- Process-group cleanup.
- Relevant runner resource conditions.

Do not increase container memory limits merely to suppress the failure.

Do not weaken strict-profile safeguards.

If the failure cannot be reproduced, retain REG-039 as open and preserve the diagnostic evidence.

REG-011 also remains open unless its original mechanism is established.

Do not claim either regression fixed solely because subsequent runs pass.

## 14. Fireworks cumulative spending reconciliation

The owner authorizes counting the unattributed USD 0.0553 conservatively against the original cumulative USD 1.00 allowance.

Do not attribute this usage to DRE's actual benchmark performance.

Record it as an owner-authorized conservative budget debit.

Historical accounting:

- Conservative DRE ledger: USD 0.088012600.
- Additional conservative debit: USD 0.055300000.
- Combined conservative consumption: USD 0.143312600.
- Original operational ceiling: USD 0.80.
- Remaining operational allowance: USD 0.656687400.
- Absolute cumulative ceiling: USD 1.00.

Do not reset the ledger.

Do not reclaim conservative write-offs or safety reservations merely to increase available spending.

Verify actual current account and ledger records before further inference.

## 15. Shared Fireworks account restrictions

The owner confirms that Fireworks is a shared account.

Do not change its account-wide spending limit.

Do not modify account billing, automatic reload settings, payment methods, organization-wide quotas or unrelated workloads.

Investigate whether Fireworks currently supports appropriately scoped spending controls through:

- Project-specific budgets.
- API-key-specific limits.
- Service-account-specific limits.
- Isolated authorized billing scopes.
- Other provider-supported mechanisms.

Verify current official documentation.

Do not assume these capabilities exist.

Do not create another paid account, purchase credits, create dedicated inference deployments or introduce paid infrastructure.

Do not create or rotate credentials without authorization.

If only account-wide limits are supported, document that finding.

Assess whether a project-specific enforceable spending boundary can be established without changing shared-account settings.

A local ledger alone must not be described as a provider-enforced hard cap.

If the authorized spending guarantee cannot be credibly enforced, keep additional inference blocked and request a specific owner decision.

## 16. Remaining nine-session Fireworks pilot

The original authorization for up to nine additional sessions remains unchanged.

The cumulative maximum remains USD 1.00, with the original USD 0.80 operational ceiling.

This is not a renewed spending authorization.

Preserve the previously frozen design:

- q03, q27 and q24.
- Fair conventional baseline.
- Previous compact DRE.
- Corrected compact DRE.

Execute only after:

1. PRs #34 and #35 are integrated and verified.
2. The updated real-world inference harness passes offline CI tests.
3. Previous billing and unattributed usage are reconciled.
4. Current model availability and pricing are verified.
5. A credible spending-enforcement mechanism is established.
6. All original credential and spending restrictions remain satisfied.

Use the same GLM 5.3 Flash model and equivalent experimental settings unless separately authorized otherwise.

All paid execution remains restricted to the existing Codespace.

No paid inference in GitHub Actions.

Claude inference remains blocked.

Do not exceed nine additional sessions or the cumulative monetary ceiling.

Report the pilot as diagnostic rather than statistically conclusive.

If any prerequisite remains unsatisfied, execute zero paid requests.

## 17. Non-publishing release verification

The previously authorized validation-only release workflow remains in scope.

After repository consolidation, verify the exact release.yml execution path.

Confirm it cannot publish, upload unauthorized release packages, push images, create tags, create releases or deploy services.

Attempt only authorized workflow dispatch.

If HTTP 403 persists, provide the owner with:

- Exact validated main commit.
- Workflow URL.
- Required manual execution steps.
- Safe input values, if any.

Do not bypass permissions.

GOV-001 remains incomplete until the actual required workflow executes successfully.

GOV-007 remains blocked by licensing.

GOV-008 retains its publication-dependent blockers.

## 18. Governance and feature freeze

Continue GitHub Actions First.

Maintain:

- Continuous README governance.
- CLAUDE.md and AGENTS.md consistency.
- Requirement traceability.
- Architecture decision records.
- Benchmark reports.
- Known limitations.
- Deviation records.
- Historical failed-run evidence.
- Security reviews.

Do not add unrelated mandatory or optional requirements.

Do not redesign working subsystems without demonstrated necessity.

Do not optimize against untouched validation labels.

Do not force-push.

Do not merge newly created PRs without owner authorization.

Do not weaken tests to achieve green CI.

No licensing changes, publication, public deployment, paid independent security services or additional unauthorized spending.

## 19. Required completion report

Create:

docs/specifications/V05_RC_MANDATORY_CLOSURE_REPORT.md

Include:

1. PR #34–#35 merge and integrated verification results.
2. Resulting main commit.
3. Governance deviation reconciliation.
4. Actual unique 850-case inventory.
5. Category and partition coverage.
6. Valid scored case count and remaining gap.
7. Deterministic evaluation results.
8. TST-006 component-level status.
9. Wikimedia acquisition outcome.
10. Independent real-world validation results.
11. DEV-007 and DEV-008 status.
12. BUD-004 architecture alternatives.
13. Recommended architecture and justification.
14. Bounded prototype results.
15. CPU, memory, cancellation and overhead measurements.
16. REG-039 and REG-011 status.
17. Fireworks conservative budget debit.
18. Project-specific spending-control findings.
19. Additional inference results, if all prerequisites were satisfied.
20. Release-workflow execution or exact owner-action blocker.
21. Updated mandatory and optional requirement classifications.
22. CI references and new PRs awaiting review.
23. Remaining technical and administrative blockers.
24. Explicit confirmation of no unauthorized expenditure, account-wide billing changes, Claude benchmarking, licensing, publication or deployment.
25. Finite recommendation for the next owner acceptance decision.

Do not fabricate evidence or conceal unfavorable results.

## 20. Execution order and stopping condition

Proceed as follows:

1. Verify and merge #34.
2. Synchronize, verify and merge #35.
3. Establish the validated integrated baseline.
4. Begin structured 850-case evaluation construction.
5. Complete permitted independent real-world acquisition.
6. Execute deterministic evaluation.
7. Reconcile TST-006.
8. Investigate REG-039.
9. Prepare the BUD-004 architecture proposal and bounded prototype.
10. Verify non-publishing release mechanics.
11. Reconcile Fireworks spending and investigate project-specific controls.
12. Execute the remaining nine-session pilot only if every prerequisite passes.
13. Complete CI, documentation and traceability.
14. Submit focused PRs and the completion report.
15. Stop development pending owner review.

Independent authorized workstreams may proceed in parallel.

Do not stop all engineering work because one task requires an owner action.

Do not automatically initiate another optimization phase.

Do not undertake major resource-control redesign without owner approval.

The purpose of this phase is to complete mandatory verification, establish credible evidence and present a finite engineering acceptance decision.

Begin execution now.
