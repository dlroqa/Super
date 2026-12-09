# DRE-MCP — v0.5-RC MANDATORY DEFECT RESOLUTION DIRECTIVE

## 1. Authority and scope

The repository owner has reviewed the mandatory closure report, ADR-0032, the 850-case evaluation and independent GitHub verification of PR #36.

This directive supplements all existing authoritative specifications.

Save it verbatim as:

docs/specifications/V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md

Update CLAUDE.md and AGENTS.md accordingly.

Maintain the feature freeze.

Authorized work is restricted to:

- REG-039 memory containment.
- Windows CI failure resolution.
- ADR-0032 minimal hybrid resource enforcement.
- Question-echo false COMPLETE correction.
- Mandatory verification and requirement reconciliation.
- Conditional merging of PR #36.

Do not initiate v0.6 development.

Preserve deterministic execution, transport independence, the single MCP super tool, canonical evidence, opt-in compact representation and lightweight standalone operation.

No auxiliary models, browser rendering, embeddings, neural ranking, OCR, new public tools or unrelated capabilities are authorized.

## 2. Establish the reviewed baseline

Independently reviewed repository state:

- main: ff1220b
- PR #36: 09f41b7
- Branch: feature/closure-eval850

Independent verification identified:

- Pull-request CI 48204108219: FAILED.
- Push CI 48204097123: FAILED.
- Documentation 48204108402: PASSED.
- Benchmarks 48204108418: still running at review.
- Both latest CI failures occurred in Windows unit tests.
- Linux container checks passed on those two runs.
- REG-039 remains independently demonstrated by earlier strict-container failures.

Refresh the current repository and workflow state.

Inspect actual failed test output.

Do not assume that all failed CI runs are caused by REG-039.

Preserve historical failed-run evidence.

## 3. Resolve REG-039: strict memory containment

The owner authorizes conservative startup memory-capacity validation and memory reservations as the first implementation approach.

The known failure mechanism is:

- A worker exhausts the shared container memory allowance.
- The kernel kills the worker.
- Approximately 0.6–1.6 ms later, the service is also killed.

Worker OOM priority is not sufficient to guarantee service survival.

Implement fail-closed strict-mode admission based on a conservative resource envelope.

Account for:

- Effective cgroup memory ceiling, including applicable ancestor limits.
- Service-process memory.
- Parser-worker reservations.
- Stage-worker reservations when enabled.
- Maximum concurrent workers.
- IPC buffers and queued inputs.
- Cache and temporary allocations.
- Other memory consumers within the same enforcement scope.
- Explicit safety headroom.

Validate configuration before admitting strict-mode work.

Reject configurations that cannot fit within the declared resource envelope.

Do not automatically raise the container memory limit, reduce safeguards or silently downgrade strict isolation.

Use atomic memory admission and reservation accounting where concurrency requires it.

Release reservations only when the corresponding resources are safely reclaimed.

Document that startup validation alone is not a kernel-level memory-isolation guarantee.

## 4. Verify REG-039 containment

Create controlled regression tests covering:

- Unsafe startup configuration rejection.
- Valid startup configuration.
- Worker allocation failure.
- Concurrent memory-intensive workers.
- Worker termination and replacement.
- Service survival.
- Cancellation during memory pressure.
- Reservation cleanup.
- Missing or unreadable memory-limit information.
- Nested cgroup limits where applicable.

Reproduce the original pathological workload under the corrected resource envelope.

Record actual memory usage, limits, OOM events, exit status and service health.

Exercise multiple controlled repetitions rather than relying on a single passing run.

Do not declare REG-039 fixed merely because it becomes less frequent.

If conservative admission is insufficient, evaluate separate delegated worker cgroups as the stronger containment alternative.

Do not automatically introduce privileged deployment requirements or major architectural changes.

Report the alternative and its measured feasibility for owner review if required.

Keep REG-039 open if adequate containment cannot be established.

## 5. Resolve Windows CI failures

Investigate the exact failures from the latest Windows unit-test jobs and any subsequent equivalent failures.

Determine whether they arise from:

- Platform-specific filesystem behavior.
- Line-ending differences.
- Process lifecycle handling.
- Path handling.
- Fixture integrity.
- Timing assumptions.
- Unsupported platform mechanisms.
- Other demonstrated causes.

Do not assume a cause before examining the evidence.

Implement focused fixes with regression tests.

Preserve existing Windows and macOS functionality.

Do not disable affected tests, weaken assertions or remove platform coverage to achieve passing CI.

Where a mechanism is genuinely Linux-specific, test explicit unsupported-platform behavior instead of claiming equivalent enforcement.

## 6. Implement ADR-0032 minimal hybrid

The owner approves implementation of ADR-0032 option (4), behind an opt-in configuration setting.

The production default must remain unchanged.

Preserve centralized service ownership of:

- Authentication.
- Tenant isolation.
- Search providers.
- Caching.
- Audit records.
- Request orchestration.
- Resource admission.

Move only justified CPU-intensive pure stages into supervised workers.

Candidate stages include:

- Passage ranking.
- Deduplication.
- Coverage computation.
- Evidence selection.
- Compression.
- Serialization where justified.

Select the smallest necessary implementation scope based on measured workloads.

Reuse existing worker infrastructure where practical.

Avoid unnecessary runtime dependencies and duplicated worker-management systems.

The experimental feature must not introduce a new public research-tool contract.

## 7. Atomic request-wide CPU reservations

Implement a shared request CPU ledger across parser and stage workers.

Before work begins:

- Determine remaining request CPU allowance.
- Atomically reserve the stage allowance.
- Reject work when no sufficient allowance remains.
- Prevent concurrent workers from reserving the same remaining budget.

Account for measured worker CPU consumption.

Reconcile reservations after completion, cancellation or termination.

Do not prematurely release reservations while computation may still continue.

Verify that parser and stage-worker accounting cannot double-count or omit CPU usage.

Preserve per-document CPU limits and overall wall-clock deadlines.

Measure residual service-side CPU consumption.

Do not describe cooperative service-side accounting as a hard whole-request ceiling.

## 8. Strict fail-closed operation

When the opt-in hybrid architecture is enabled with strict isolation:

- Unsupported enforcement mechanisms must cause explicit rejection or a bounded partial outcome.
- Worker startup failure must not silently trigger cooperative execution.
- Worker failure must not result in unbounded in-process execution.
- Malformed IPC responses must fail safely.
- Cancellation must terminate and reap affected work.
- Exhausted resource allowances must prevent additional work.

Portable configurations may retain explicitly documented cooperative behavior.

Never advertise portable fallback as equivalent to strict enforcement.

Use bounded IPC message sizes, sanitized worker environments and validated structured messages.

Preserve existing network, filesystem, credential and sandbox restrictions.

## 9. Linux-first platform scope

The owner authorizes Linux-first strict enforcement.

Preserve portable operation on Windows and macOS.

Document separately:

- Linux enforcement guarantees.
- macOS enforcement guarantees and limitations.
- Windows enforcement guarantees and limitations.
- Required operator configuration.
- Unsupported configurations.
- Per-worker versus aggregate memory enforcement.
- Measured CPU enforcement overshoot.
- Residual cooperative execution.

Do not claim universal hard resource guarantees.

Preserve the original BUD-004 wording.

Record the owner-authorized platform scope without silently weakening its acceptance criteria.

BUD-004 remains IN_PROGRESS unless all applicable guarantees are actually established.

## 10. Verify the production hybrid implementation

The earlier prototype measured:

- CPU overshoot: 9–28 ms.
- Cancellation: approximately 1–9 ms.
- Cold startup: 25 ms in CI.
- Warm round trip: 0.064 ms.
- 1 MB IPC round trip: 6.9 ms.

These are experimental reference results, not production guarantees.

Measure the actual implementation using real DRE stage inputs.

Evaluate:

- Canonical and compact evidence equivalence.
- Citation and provenance preservation.
- Resource accounting.
- Atomic reservation behavior.
- CPU overshoot.
- Process-group memory.
- Cancellation.
- Worker restart.
- Process cleanup.
- Concurrent requests.
- Cold and warm latency.
- IPC overhead.
- Packaging footprint.

Compare against the existing default architecture.

Do not optimize benchmark workloads to conceal production overhead.

Preserve deterministic output where resource conditions permit equivalent execution.

Disclose any timing-dependent partial-result behavior.

## 11. Correct the question-echo defect

The owner authorizes a targeted correction using calibration and regression data only.

The demonstrated defect allows a required fact to be marked resolved when retrieved evidence merely repeats the question without supplying the answer.

Use the known calibration example e850-unan-012 and relevant existing regression cases.

Implement deterministic evidence-sufficiency checks that distinguish:

- Questions from asserted facts.
- Subject mentions from actual answers.
- Unrelated values from associated values.
- Lexical overlap from genuine factual support.

Do not introduce generative judging or auxiliary models.

Preserve REG-025, REG-031, REG-036 and REG-040–REG-044.

Add regression tests that fail without the correction.

Avoid broad ranking or evidence-selection redesign.

Prefer truthful incomplete outcomes when evidence cannot establish the required fact.

## 12. Preserve independent validation

Do not inspect individual validation failures for implementation tuning.

Preserve:

- eval850_v1 validation partition.
- realworld_v2 untouched objectives.
- Original expected labels.
- Historical benchmark outputs.

Use calibration and regression cases for the authorized correction.

After implementation, rerun the frozen validation suite against the corrected candidate.

Report aggregate validation results without repeatedly tuning against them.

Retain the original nine incorrect COMPLETE results in historical records.

Do not silently change labels to improve performance.

If new defects appear, document them for owner review rather than automatically expanding the authorized work.

## 13. Reconcile TST-006

The owner accepts the following evaluation framework:

- 850 unique scored deterministic end-to-end cases.
- Historical actual-inference Claude and Fireworks pilots.
- Conventional Baseline A.
- Deterministic Baseline B.
- Canonical and compact representation comparison.
- CPU and memory measurements.
- Baseline C conditional on auxiliary-model activation.

No additional paid inference is required solely to expand the numerical evaluation count.

Preserve the original authoritative requirement.

Distinguish completion of evaluation from attainment of performance targets.

The previous 784-case new-suite results were:

- 740 VALID_PASS.
- 44 VALID_TARGET_MISS.
- Zero invalid cases.
- Fact recall 0.928.
- Nine incorrect COMPLETE results.

The remaining 66 cases constitute the existing scored corpus.

Do not report 740/850 as the entire suite's pass rate.

Re-execute the applicable suite against the final candidate and reconcile all applicable acceptance criteria.

If TST-006 requires evaluation and reporting, promote it only after those obligations are verified.

If it mandates unmet performance thresholds, retain the appropriate incomplete status.

Preserve all target misses, regardless of the final requirement classification.

## 14. Fireworks remains blocked

The owner explicitly prohibits additional paid inference during this phase.

Preserve the existing ledger:

- Conservative cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400.
- Original cumulative authorization ceiling: USD 1.00.
- Previously authorized additional sessions: maximum nine, not executable under the present suspension.

Execute zero paid Fireworks requests.

Do not modify shared-account quotas, billing, credentials or automatic reload settings.

Do not reset the ledger.

Do not treat the remaining balance as permission to execute inference.

Claude model-driven benchmarking remains blocked.

Mock-based and deterministic CI tests remain permitted.

## 15. Non-publishing release workflow

The existing authorization for validation-only release execution remains active.

The independently inspected workflow on ff1220b contains read-only permissions and no publication or artifact-upload steps.

Verify the exact workflow again before any authorized dispatch.

If dispatch returns HTTP 403, provide the owner with the current validated revision and precise manual instructions.

Do not bypass permissions.

Promote GOV-001 only after successful execution of the required workflow.

GOV-007 remains blocked by the undecided project license.

GOV-008 retains its publication-dependent blockers.

## 16. Conditional authorization to merge PR #36

The owner authorizes merging PR #36 only after:

1. REG-039 is adequately resolved and verified.
2. Windows CI failures are resolved.
3. Applicable required checks pass on the exact reviewed head.
4. Benchmark reports satisfy validity requirements.
5. Historical failures and deviations remain documented.

Keep PR #36 open if any prerequisite fails.

Do not merge merely because GitHub reports it as mergeable.

Use reviewed-head safeguards.

Do not force-push or bypass branch protection.

Prefer a focused PR structure:

- PR #36 contains closure evidence and fixes required for its acceptance.
- The opt-in hybrid implementation remains separately reviewable.
- The question-echo correction remains separately reviewable where practical.

Authorization to merge #36 does not authorize merging new PRs.

After merging #36, synchronize subsequent work through history-preserving merges and revalidate it.

## 17. Final verification and governance

Continue GitHub Actions First for substantial builds, tests and deterministic benchmarks.

Preserve:

- Continuous README governance.
- CLAUDE.md and AGENTS.md consistency.
- Requirement traceability.
- Architecture decision records.
- Benchmark validity classifications.
- Historical failures.
- Deviation records.
- Known limitations.
- Security regression tests.

REG-011 remains unresolved unless new evidence establishes its mechanism.

Preserve SEC-005 conditional satisfaction and browser admission safeguards.

Do not weaken tests to achieve passing CI.

Do not introduce optional AI capabilities.

No licensing, publication, public deployment or paid independent security services are authorized.

## 18. Required completion report

Create:

docs/specifications/V05_RC_DEFECT_RESOLUTION_REPORT.md

Include:

1. Current repository and PR state.
2. REG-039 root cause and implemented containment.
3. Memory-envelope calculation and admission behavior.
4. Controlled service-survival verification.
5. Windows CI failure causes and fixes.
6. ADR-0032 production implementation scope.
7. Atomic CPU reservation verification.
8. Strict fail-closed tests.
9. Platform-specific resource guarantees.
10. Production CPU, memory, latency and IPC measurements.
11. BUD-004 remaining gaps and status.
12. Question-echo correction and regression tests.
13. Before-and-after calibration and validation results.
14. Remaining incorrect COMPLETE outcomes.
15. Updated 850-case evaluation results.
16. TST-006 acceptance reconciliation.
17. PR #36 conditional merge outcome.
18. New PRs awaiting owner review.
19. Release-workflow verification or manual-action blocker.
20. Updated mandatory and optional requirement counts.
21. All relevant CI references.
22. Remaining defects, deviations and administrative blockers.
23. Explicit confirmation of no paid inference, account changes, licensing, publication, deployment or unauthorized merges.

Do not fabricate unavailable measurements.

Distinguish measured results from estimates and guarantees.

## 19. Execution order and finite stopping condition

Proceed in this order:

1. Refresh PR #36 and inspect actual CI failures.
2. Resolve REG-039 using conservative memory admission.
3. Resolve Windows CI failures.
4. Complete PR #36 verification.
5. Merge #36 only if every authorized prerequisite is satisfied.
6. Implement the opt-in ADR-0032 hybrid architecture.
7. Verify resource enforcement and production overhead.
8. Correct the question-echo defect using calibration and regression data.
9. Re-execute applicable frozen benchmarks.
10. Reconcile TST-006 and BUD-004.
11. Verify release mechanics.
12. Update engineering documentation and traceability.
13. Submit remaining focused PRs for owner review.
14. Produce the completion report.
15. Stop development.

Independent authorized work may proceed when another workstream is blocked.

Do not automatically begin another optimization phase.

Do not pursue optional capabilities.

Do not repeatedly redesign the architecture to eliminate every documented limitation.

The objective is a finite, verifiable internal release-candidate milestone with accurately documented guarantees.

Prioritize service survival, truthful evidence classification, enforceable resource limits and reproducible verification.

Begin execution now.
