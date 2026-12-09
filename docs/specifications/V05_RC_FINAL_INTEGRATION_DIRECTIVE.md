# DRE-MCP — FINAL INTEGRATION AND BOUNDED CPU-ENFORCEMENT DIRECTIVE

## 1. Authority and scope

The repository owner authorizes final integration of PRs #40–#43, one additional narrowly scoped CPU-enforcement correction, and acceptance of the consolidated v0.5-RC as an internal engineering milestone following successful verification.

This directive supersedes conflicting instructions in the previous FINAL INTEGRATION-ONLY DIRECTIVE.

Save it as:

docs/specifications/V05_RC_FINAL_INTEGRATION_DIRECTIVE.md

Preserve previous directive history and update CLAUDE.md and AGENTS.md.

All other existing specifications remain applicable.

Maintain the feature freeze.

The sole implementation exception is the remaining demonstrated whole-request CPU-enforcement gap.

No broader architectural redesign or unrelated development is authorized.

## 2. Sequential PR integration

Previously independently reviewed baseline:

- main: `601f651`
- PR #40: `cf593e8`
- PR #41: `2b644e1`
- PR #42: `82afdce`
- PR #43: `1d28309`

All four PRs passed their applicable CI and documentation workflows at independent review.

Refresh the repository state and inspect subsequent changes.

Integrate in this order:

1. Verify and merge #40 — REG-046.
2. Synchronize, verify and merge #41 — ADR-0035.
3. Synchronize, verify and merge #42 — ADR-0036.
4. Synchronize, verify and merge #43 — final report and attribution-diagnostic correction.

Use history-preserving synchronization and exact reviewed-head merge safeguards.

Do not force-push, bypass branch protection or merge a head with failed applicable required checks.

If some authorized merges have already completed, verify their outcomes and continue from the resulting main revision.

Merge authorization covers PRs #40–#43 only.

The new CPU-enforcement correction must be submitted as a separate PR for owner review.

## 3. Preserve REG-046 and its disclosed limitation

The owner accepts REG-046's measured improvements:

- VALID_PASS: 744 → 771.
- VALID_TARGET_MISS: 40 → 13.
- Fact recall: 0.928 → 0.973.
- Incorrect COMPLETE: 5 → 2.
- Real-world evaluation results unchanged.

These measurements concern the 784-case generated evaluation, not the entire 850-case suite.

Preserve the disclosed non-research false COMPLETE regression, `e850-nonr-015`, without further correction.

Do not modify research-applicability rules, ranking, extraction, coverage heuristics or expected labels.

Preserve frozen validation partitions and historical results.

Do not inspect validation failures for tuning.

## 4. Verify combined resource-control behavior

Preserve existing defaults:

- Parser isolation: `process`.
- Stage workers: `off`.
- Delegated worker cgroups: `off`.

Delegated containment and supervised stage execution remain opt-in.

After synchronizing #41 and #42, execute integrated verification of:

- Real-kernel delegated worker containment.
- Combined parser and stage-worker execution.
- Atomic CPU and memory reservations.
- Strict fail-closed behavior.
- Worker memory exhaustion and service survival.
- Cancellation, reaping and reservation cleanup.
- Canonical and compact evidence equivalence.
- Existing default behavior.

Re-run the delegated-cgroup CI job against the combined implementation.

Do not enable delegation or modify host resource settings on the owner's infrastructure.

Preserve the documented systemd and container-delegation verification limitations.

## 5. Mandatory attribution-diagnostic verification

Integrate the existing correction in PR #43 for the unawaited asynchronous evidence-extraction call in:

`benchmarks/attribute_realworld.py`

Execute the repaired diagnostic against the integrated implementation.

Verify:

- Evidence extraction actually executes.
- No unawaited-coroutine warnings remain.
- The regression test passes.
- Attribution results are generated correctly.
- Affected historical diagnostic results are identified and qualified.
- The separately scored `eval_realworld.py` results remain valid.

Preserve historical records rather than silently replacing them.

Do not undertake evidence optimization based on the repaired diagnostic.

This is a mandatory verification-integrity gate.

## 6. Establish the CPU-enforcement baseline

Before implementing the final correction, establish a reproducible baseline on the consolidated engine.

The previously demonstrated whole-request CPU overshoot includes:

- 7–27 ms when exhaustion occurs within supervised stages.
- Up to approximately 555 ms when exhaustion occurs after scoring and cooperative stages continue.

The 555 ms figure is an observed workload result, not a universal maximum.

Previous profiling identifies the remaining expensive computations as:

- Pairwise deduplication.
- Evidence finalization.
- Residual service-side computation.

Reproduce these findings using controlled workloads.

Measure the actual CPU contribution of the remaining stages.

Keep baseline and candidate measurements separate.

## 7. One final bounded CPU-enforcement correction

The owner explicitly authorizes one additional narrowly scoped implementation cycle to reduce the remaining demonstrated whole-request CPU overshoot.

Permitted implementation approaches:

- Move expensive pairwise deduplication into the existing supervised stage workers.
- Move expensive pure finalization operations into the existing supervised stage workers.
- Introduce bounded CPU checkpoints around remaining service-side computation.
- Reserve defensible CPU headroom for predictably bounded finalization.
- Return an explicitly incomplete or BUDGET_EXHAUSTED response when insufficient allowance remains.

Select the smallest justified combination based on profiling and measured behavior.

Reuse the existing ADR-0034 and ADR-0036 infrastructure.

Preserve centralized ownership of authentication, tenancy, search providers, caching, audit records and orchestration.

Do not introduce:

- A new worker-management subsystem.
- A whole-engine process redesign.
- Additional mandatory dependencies.
- New public tool contracts.
- Additional cgroup architectures.
- New optional capabilities.

Preserve existing default configurations.

The correction must remain part of the opt-in supervised execution architecture, except for necessary shared accounting or safety corrections.

## 8. Resource-accounting and safety requirements

Preserve and extend the existing atomic CPU reservation ledger.

Verify that:

- Concurrent stages cannot reserve the same remaining allowance.
- Actual worker CPU is charged exactly once.
- Reservations remain active until terminated workers are reaped.
- Exhausted allowances prevent additional expensive work.
- Cancellation terminates abandoned computation.
- IPC inputs and outputs remain bounded and validated.
- Strict mode never silently falls back to unbounded cooperative execution.
- Existing wall-clock deadlines remain effective.
- Memory admission and delegated containment remain intact.

Bound remaining service-side work wherever feasible.

Do not present cooperative checkpoints or CPU headroom estimates as exact kernel guarantees.

Distinguish configured allowances, measured CPU, supervisor latency and enforcement overshoot.

## 9. Final CPU acceptance measurements

Evaluate the consolidated baseline and corrected candidate under equivalent controlled conditions, preferably on the same runner.

Include:

- 0.5, 1, 2 and 4-second CPU allowances.
- Allowances near completion of passage scoring.
- Allowances equal to approximately 90% and 97% of the request's measured total CPU requirement.
- Exhaustion during deduplication and finalization.
- Concurrent research requests.
- Cancellation during worker startup and execution.
- Worker failures and malformed IPC.
- Combined delegated-cgroup and hybrid execution.

Measure:

- Total request CPU.
- Service-thread CPU.
- Worker CPU.
- Whole-request CPU overshoot.
- Process-group memory.
- Cold and warm latency.
- IPC overhead.
- Cancellation and reaping latency.
- Remaining processes and reservations.
- Canonical and compact evidence equivalence.

### Proposed engineering acceptance targets

- Whole-request CPU overshoot: no more than 50 ms across controlled acceptance workloads.
- Concurrent CPU over-reservation violations: zero.
- Abandoned computation after cancellation: zero.
- Orphaned worker processes: zero.
- Evidence equivalence with sufficient resource allowance: preserved.
- Default configurations: unchanged.
- New mandatory runtime dependencies: none.

The 50 ms threshold is a proposed engineering target, not a universal hard resource guarantee or a replacement for BUD-004's original acceptance criteria.

Report the worst observed result and unfavorable measurements.

Do not cherry-pick workloads that exhaust their allowance only inside already-supervised stages.

## 10. Finite implementation boundary

The owner authorizes one bounded implementation and verification cycle for this CPU correction.

If the proposed targets cannot be achieved without major redesign:

- Preserve the verified improvements, if any.
- Document the remaining overshoot and its cause.
- Record the architectural work that would still be required.
- Keep BUD-004 IN_PROGRESS.
- Stop implementation.

Do not repeatedly migrate additional stages or redesign the system to force requirement closure.

Do not relax resource controls or weaken tests to meet the proposed targets.

Do not claim total CPU savings merely because computation moved from the service into supervised workers.

## 11. Reconcile BUD-004 accurately

Preserve the original authoritative requirement wording.

The owner-authorized Linux-first scope remains applicable.

Evaluate separately:

- Per-document CPU enforcement.
- Per-stage CPU enforcement.
- Whole-request CPU enforcement.
- Per-worker memory limits.
- Delegated worker-group memory containment.
- Aggregate service memory limitations.
- Cancellation and wall-clock termination.
- Platform-specific guarantees.

Meeting the proposed 50 ms controlled-workload target does not automatically establish complete BUD-004 satisfaction.

If residual cooperative work, service memory risk, platform limitations or other applicable acceptance gaps remain, retain BUD-004 as IN_PROGRESS.

Do not promote the requirement solely because this final implementation cycle is complete.

## 12. Final integrated verification

Use GitHub Actions First.

Verify the integrated main baseline and the separate CPU-correction candidate through applicable:

- Linux, macOS and Windows tests.
- MCP compliance and host interoperability.
- Integration and security tests.
- Container and packaging tests.
- Combined delegated-cgroup and hybrid-stage tests.
- Corrected attribution diagnostic.
- Complete 850-case deterministic evaluation.
- Existing real-world regression and aggregate frozen-validation evaluations.
- Documentation and traceability checks.

Inspect actual benchmark reports and validity classifications.

Preserve known valid target misses.

Allow at most one retry per demonstrated external-provider environmental failure on an unchanged head.

Do not repeatedly rerun genuine failures until they pass.

Do not tune the engine using frozen validation results.

If an unrelated material defect prevents integration, document the blocker and stop the affected workstream.

## 13. Requirement reconciliation

Preserve TST-006 as VERIFIED where supported by integrated evidence.

The owner-accepted evaluation framework remains unchanged:

- 850 unique scored deterministic end-to-end cases.
- Historical actual-inference Claude and Fireworks pilots.
- Baselines A and B.
- Canonical and compact representation comparisons.
- CPU and memory measurements.
- Conditional Baseline C.

Preserve the current mandatory classifications unless new verified evidence justifies a change.

Do not promote requirements to achieve a predetermined percentage.

Preserve all eight optional requirement classifications.

Retain REG-011, remaining incorrect COMPLETE outcomes and historical governance deviations.

## 14. Non-publishing release validation

Inspect the exact release workflow on the final integrated main revision.

Confirm it remains validation-only, with no publication, artifact distribution, tagging, image push or deployment operations.

Attempt the previously authorized dispatch.

If HTTP 403 persists, provide:

- Exact main commit.
- Workflow URL.
- Manual execution instructions.

Do not bypass permissions.

Promote GOV-001 only after successful execution and recorded evidence.

GOV-007 remains blocked by the undecided license.

GOV-008 retains its publication-dependent blockers.

An outstanding manual workflow action must not restart engineering development.

## 15. Spending and publication restrictions

Execute zero paid inference requests.

Fireworks and Claude benchmarking remain blocked.

Preserve the existing Fireworks ledger:

- Conservative cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400.
- Original cumulative ceiling: USD 1.00.

The remaining allowance is not authorization to spend.

No account changes, additional spending, licensing decisions, publication, deployment or paid security services are authorized.

## 16. Final acceptance record

Create:

docs/specifications/V05_RC_FINAL_INTEGRATION_REPORT.md

Record:

1. PR #40–#43 merge outcomes and exact heads.
2. Final integrated main revision.
3. Applicable CI and benchmark references.
4. Combined cgroup and hybrid verification.
5. Corrected attribution-diagnostic results.
6. Reproduced CPU-overshoot baseline.
7. Final CPU correction and implementation scope.
8. Before-and-after resource measurements.
9. Proposed acceptance targets met and missed.
10. Remaining resource-enforcement limitations.
11. Final 850-case evaluation results.
12. BUD-004 and TST-006 reconciliation.
13. Mandatory and optional requirement classifications.
14. Non-publishing release result or manual-action blocker.
15. New CPU-correction PR and its exact reviewed head.
16. Confirmation of no unauthorized changes or spending.
17. Explicit confirmation that engineering development has stopped.

Update README and traceability to accurately distinguish integrated functionality from unmerged candidate improvements.

Accept the successfully consolidated main baseline as an internal v0.5-RC engineering milestone.

The CPU-correction PR must remain separately reviewable and must not be merged without additional owner authorization.

Do not claim public production readiness, universal hard resource guarantees or v1.0 certification.

## 17. Strict final stopping condition

Proceed in this order:

1. Integrate PRs #40–#43.
2. Verify combined resource-control behavior.
3. Execute and reconcile the repaired attribution diagnostic.
4. Establish the consolidated CPU-enforcement baseline.
5. Implement the one authorized bounded CPU correction.
6. Complete controlled resource-enforcement measurements.
7. Execute applicable integrated deterministic verification.
8. Reconcile requirements and remaining limitations.
9. Verify non-publishing release mechanics.
10. Submit the CPU-correction PR and final integration report.
11. Stop engineering development.

If the correction cannot achieve the proposed targets without broader redesign, document the limitation and stop.

Do not automatically:

- Begin another corrective phase.
- Implement further resource-control mechanisms.
- Tune remaining false COMPLETE cases.
- Investigate speculative optimizations.
- Introduce optional capabilities.
- Execute inference.
- Begin v0.6.

After stopping, only explicitly authorized administrative verification, documentation reconciliation and owner-approved merging of the completed correction are permitted.

Any further engineering development requires a new owner directive.

Integrate. Repair verification. Perform one bounded CPU-enforcement correction. Validate. Document. Stop.

Begin execution now.
