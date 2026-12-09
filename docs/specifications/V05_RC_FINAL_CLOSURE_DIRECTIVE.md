# DRE-MCP — REVISED FINAL MERGE, COMPLETION-POLICY CORRECTION AND ENGINEERING CLOSURE DIRECTIVE

## 1. Authority and scope

The repository owner authorizes:

1. Sequential integration of PRs #44 and #45.
2. One narrowly scoped deterministic correction of the known incorrect COMPLETE defect.
3. Integrated verification and documentation reconciliation.
4. Internal v0.5-RC milestone acceptance.
5. Formal termination of the current engineering development cycle.

This directive supersedes conflicting instructions in the previous FINAL MERGE AND ENGINEERING CLOSURE DIRECTIVE.

Save it as:

`docs/specifications/V05_RC_FINAL_CLOSURE_DIRECTIVE.md`

Preserve previous directive history and update CLAUDE.md and AGENTS.md.

The feature freeze remains active. The completion-policy correction defined below is the sole additional implementation exception.

## 2. Integrate PRs #44 and #45

Previously independently reviewed revisions:

- main: `0392672`
- PR #44: `10fda1b`
- PR #45: `b1ee234`

Both PRs passed their applicable CI and documentation workflows. PR #44 also passed its benchmark workflow.

Refresh repository state and inspect subsequent changes.

Proceed in order:

1. Verify and merge #44.
2. Synchronize #45 using a history-preserving merge.
3. Reconcile its report and traceability with the integrated implementation.
4. Verify and merge #45.
5. Verify the resulting main revision.

If these merges have already completed, verify their outcomes and continue from the resulting main.

Use exact-head merge safeguards.

Do not force-push, bypass branch protection or merge a head with failed applicable required checks.

## 3. Sole additional correction: unjustified COMPLETE

Investigate the known calibration defect:

`e850-nonr-015`

Objective:

"Pick a random number between one and ten."

After REG-046, this non-research objective incorrectly receives COMPLETE because sufficient full-text sources are retrieved.

The documented underlying rule permits objectives without determinable required facts to receive COMPLETE based on reaching a source-count threshold.

The structural principle to establish is:

**Source quantity alone must not establish research sufficiency.**

Investigate the precise completion-policy mechanism and implement the smallest general deterministic correction justified by the evidence.

Do not hardcode the calibration objective, its wording or its expected result.

## 4. Required completion semantics

The correction must distinguish:

### Non-research objectives

Do not report research COMPLETE merely because external sources were retrieved.

Use existing applicability mechanisms and response statuses where appropriate.

### Objectives without determinable required facts

Do not infer research completion from source quantity alone.

Return an appropriately qualified status unless sufficient relevant evidence can otherwise be established through an existing deterministic mechanism.

### Legitimate exploratory research

Preserve legitimate open-ended and exploratory research.

Do not require artificial factual objectives merely to obtain useful evidence.

Useful research packets must remain available even when exhaustive completion cannot be established.

### Explicit factual research

Preserve existing evidence-based completion criteria, fact coverage, citation grounding and contradiction handling.

### Insufficient or conflicting evidence

Prefer appropriately qualified outcomes over unsupported certainty.

Preserve and disclose contradictions rather than resolving them through source count.

Do not introduce a new public response contract unless the existing contract makes a safe narrow correction impossible. If that is the case, document the blocker and stop.

## 5. Strict implementation boundaries

Permitted:

- Narrow deterministic completion-policy correction.
- Existing applicability and evidence-sufficiency mechanisms.
- Existing response statuses and limitations fields.
- Targeted regression tests.
- Necessary documentation and traceability updates.

Prohibited:

- Auxiliary models or semantic judges.
- New runtime dependencies.
- Broad intent-classification architecture.
- General ranking or extraction optimization.
- Changes to unrelated coverage heuristics.
- Benchmark-specific exceptions.
- Expected-label manipulation.
- New public capabilities.
- Further CPU or memory architecture development.

Preserve canonical and compact evidence compatibility.

If the correction cannot be implemented safely within this narrow scope, document why and stop the workstream.

## 6. Regression and acceptance tests

Add targeted tests covering:

1. The known `e850-nonr-015` defect.
2. Non-research objectives retrieving many irrelevant sources.
3. Objectives without determinable required facts.
4. Legitimate exploratory research with relevant evidence.
5. Explicit factual research with sufficient evidence.
6. Explicit factual research with insufficient evidence.
7. Contradictory evidence.
8. Canonical and compact response compatibility.
9. Budget-exhausted and partial-result behavior.

Demonstrate that the defect-specific regression tests fail before the correction.

Confirm that the correction does not simply replace false COMPLETE outcomes with indiscriminate PARTIAL or INCOMPLETE classifications.

Measure any increase in unnecessary incomplete outcomes and resulting evidence-quality regressions.

Preserve useful evidence even where completion cannot be justified.

## 7. Preserve evaluation independence

Use only the known calibration defect, calibration partition and established regression evidence to develop the correction.

Do not individually inspect or tune against:

- The remaining frozen generated-validation incorrect COMPLETE case.
- The two realworld_v2 incorrect COMPLETE cases.
- Other untouched validation failures.

Preserve all historical cases, labels and outputs.

Freeze the implementation before executing one aggregate validation comparison.

Report:

- VALID_PASS and VALID_TARGET_MISS.
- Incorrect COMPLETE.
- Incorrect incomplete outcomes where assessable.
- Fact recall.
- Appropriate abstention.
- Contradiction preservation.
- Citation grounding.
- Exploratory research usefulness.
- Evidence size.
- Resource and latency overhead.

Do not tune repeatedly against aggregate validation results.

The objective is a defensible completion policy, not a predetermined benchmark score.

## 8. Preserve the accepted engineering baseline

Preserve the historical REG-046 results:

- 784 generated scored cases.
- 771 VALID_PASS.
- 13 VALID_TARGET_MISS.
- Fact recall 0.973.
- Two incorrect COMPLETE.
- Zero execution failures.

Preserve the complete 850-case evaluation inventory.

Preserve historical real-world results and all previously identified limitations.

Keep:

- REG-047 CPU-accounting correction.
- REG-048 open and deferred.
- REG-011 unresolved.
- BUD-004 IN_PROGRESS.
- TST-006 VERIFIED where integrated evidence remains sufficient.

Preserve existing defaults:

- Parser isolation: `process`.
- Stage workers: `off`.
- Delegated worker cgroups: `off`.

Do not implement further CPU-enforcement or memory-containment corrections.

Preserve the finding that the proposed 50 ms whole-request CPU overshoot target was not achieved when supervisor and IPC CPU were included.

Do not claim universal hard resource guarantees.

## 9. Integrated verification

Use GitHub Actions First.

Execute applicable verification, including:

- Linux, macOS and Windows tests.
- Integration, security and MCP compliance tests.
- Container and packaging tests.
- Combined delegated-cgroup and hybrid-stage execution.
- Corrected asynchronous attribution diagnostic.
- Completion-policy regression tests.
- Canonical and compact equivalence.
- Complete 850-case deterministic evaluation.
- Existing real-world regression evaluations.
- Single aggregate frozen-validation comparison.
- Documentation and traceability checks.

Inspect actual benchmark results and validity classifications.

Preserve genuine target misses and unfavorable findings.

Do not weaken tests or repeatedly rerun genuine failures until they pass.

Allow at most one retry per demonstrated external-provider environmental failure on an unchanged head.

## 10. Separate owner-reviewed correction PR

Submit the completion-policy correction as one focused PR.

Include:

- Root cause.
- Exact implementation scope.
- Regression evidence.
- Before-and-after calibration results.
- Aggregate validation results.
- Effects on legitimate exploratory research.
- Any increase in incorrect incomplete outcomes.
- Remaining limitations.
- Exact-head CI references.

Do not automatically merge this new PR.

The existing merge authorization covers PRs #44 and #45 only.

Obtain explicit owner authorization before integrating the completion-policy correction.

Once authorized, merge using exact-head safeguards and verify the resulting main revision.

If a narrow correction proves infeasible or produces unacceptable regressions, report that outcome and stop without initiating another corrective cycle.

## 11. Final requirement and release reconciliation

Preserve all authoritative requirement wording.

Expected mandatory classifications, subject to actual evidence:

- 126 VERIFIED.
- SEC-005 CONDITIONALLY_SATISFIED.
- GOV-001 IMPLEMENTED pending release validation.
- BUD-004 and GOV-008 IN_PROGRESS.
- GOV-007 BLOCKED.

Preserve all eight optional requirement classifications.

Inspect the final release workflow and confirm it remains validation-only.

Attempt the previously authorized dispatch.

If HTTP 403 persists, provide:

- Exact final main commit.
- Workflow URL.
- Manual execution instructions.

Do not bypass permissions.

Promote GOV-001 only after successful execution and recorded evidence.

An outstanding manual release-workflow action does not authorize further engineering development.

## 12. Absolute spending and governance restrictions

Execute zero paid inference requests.

Fireworks and Claude benchmarking remain blocked.

Preserve the existing Fireworks ledger:

- Original cumulative ceiling: USD 1.00.
- Conservative cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400.
- Safety reserve: USD 0.20.

The remaining allowance is not spending authorization.

No additional spending, account changes, licensing, publication, tagging, deployment or paid security services.

No further optional capabilities.

No unauthorized merges.

## 13. Final closure report

Create or update:

`docs/specifications/V05_RC_FINAL_CLOSURE_REPORT.md`

Record concisely:

1. PR #44–#45 integration outcomes.
2. Completion-policy defect root cause.
3. Correction implementation or precise infeasibility finding.
4. Regression and aggregate validation results.
5. Effects on exploratory research and incorrect incomplete outcomes.
6. Final integrated revision and CI references.
7. Final requirement classifications.
8. Remaining evidence-quality and resource-control limitations.
9. Release-validation outcome or owner-action blocker.
10. Confirmation of no unauthorized changes or expenditure.
11. Explicit engineering closure status.

Update README, KNOWN_LIMITATIONS, IMPLEMENTATION_STATUS and traceability accurately.

Distinguish integrated functionality from any unmerged candidate.

Accept v0.5-RC as an internal engineering milestone for controlled, trusted deployments with appropriate configuration and documented limitations.

Do not claim public production readiness or v1.0 certification.

## 14. Absolute final stopping condition

Execute only this finite sequence:

1. Integrate PRs #44 and #45.
2. Establish the consolidated baseline.
3. Investigate the known completion-policy defect.
4. Perform one bounded deterministic correction.
5. Execute regression and aggregate validation.
6. Submit the correction for owner review.
7. Stop implementation.
8. Following explicit merge authorization, integrate and verify the correction.
9. Complete administrative reconciliation.
10. Formally close v0.5-RC engineering development.

If the correction cannot be safely completed within the authorized scope, document the precise blocker and formally conclude the engineering cycle with the limitation preserved.

Do not automatically begin another corrective phase.

Do not investigate additional validation failures.

Do not revisit CPU enforcement, REG-048, REG-011 or deferred architectural work.

Do not execute inference or begin v0.6.

No further engineering implementation is authorized after this completion-policy correction.

Any future development requires a new explicit owner directive.

**Integrate. Correct unjustified completion. Verify. Document. Close.**

Begin execution now.

---

# SUPPLEMENTARY INSTRUCTION — GITHUB ACTIONS FIRST

Amend Section 9 of the revised final closure directive with the following mandatory execution policy:

- Prioritize GitHub Actions for all comprehensive testing, security verification, integration testing, benchmark execution, cross-platform validation and acceptance checks.
- Use Codespaces/local execution only for narrowly targeted development tests, defect reproduction, preflight checks and diagnostics that genuinely require local execution.
- Do not duplicate full CI workloads locally without documented technical justification.
- GitHub Actions results on the exact reviewed commit remain the authoritative acceptance evidence.
- Local success does not override failed applicable CI checks.

Persist this amendment in the final closure directive, CLAUDE.md and AGENTS.md so it survives context compaction and session restarts.

This clarification does not expand the authorized engineering scope, permit additional spending or modify the final stopping condition.

All other instructions remain unchanged.

Continue execution under the amended directive.
