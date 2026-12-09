# DRE-MCP — REVISED FINAL v0.5-RC ENGINEERING CONSOLIDATION AND ACCEPTANCE DIRECTIVE

## 1. Authority and scope

The repository owner has revised the final v0.5-RC consolidation decisions.

This directive supersedes the previous final consolidation directive wherever they conflict.

Save this directive verbatim as:

docs/specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md

Update CLAUDE.md and AGENTS.md accordingly.

Preserve previous directive history and all applicable original specifications.

Maintain the feature freeze.

Authorized work is limited to:

1. Sequential consolidation of PRs #37–#39.
2. Optional delegated worker cgroup implementation.
3. Targeted migration of remaining expensive service-side stages.
4. Investigation and targeted correction of the remaining calibration false COMPLETE defect.
5. Final integrated verification.
6. Mandatory requirement reconciliation.
7. Internal v0.5-RC milestone acceptance.

These are narrowly scoped exceptions to the feature freeze for existing mandatory engineering objectives.

Do not initiate v0.6 or expand unrelated functionality.

## 2. Consolidate PRs #37–#39

The owner authorizes sequential merging after integrated verification.

Previously independently reviewed revisions:

- main: 8362014
- PR #37: 87f4349
- PR #38: 769095c
- PR #39: a35d415

Previously independently confirmed workflows:

- #37 CI 48212964456 and benchmarks 48215644550: PASSED.
- #38 CI 48215573283 and benchmarks 48215649303: PASSED.
- #39 CI 48219351662 and documentation 48219351610: PASSED.
- #39 benchmarks 48219351620: SKIPPED.

Refresh the current repository state and inspect subsequent changes.

Merge in this order:

1. Verify and merge #37.
2. Synchronize #38 with main through a history-preserving merge.
3. Verify the integrated REG-045 and ADR-0034 implementation.
4. Merge #38 after applicable checks pass.
5. Synchronize #39 with main.
6. Update its report and traceability to reflect the integrated baseline.
7. Verify and merge #39.
8. Verify the resulting main revision.

Use exact reviewed-head safeguards.

Do not force-push, bypass branch protection or merge a head with failed applicable required checks.

Authorization covers PRs #37–#39 only.

New implementation PRs require separate owner merge authorization.

## 3. Establish the final implementation baseline

Preserve the integrated results of REG-045:

- 784 newly evaluated cases.
- VALID_PASS: 744.
- VALID_TARGET_MISS: 40.
- Incorrect COMPLETE: 5.
- Fact recall: 0.928.
- Execution failures: 0.

Preserve the complete 850-case inventory.

Preserve ADR-0033 memory admission and ADR-0034 opt-in stage workers.

Retain `process` as the default parser isolation mode and `stage_workers: off` as the default stage-worker configuration.

Record a reproducible integrated baseline before modifying the resource-control or evidence-classification implementation.

Keep experimental and baseline measurements separate.

## 4. Implement optional delegated worker cgroups

The owner explicitly authorizes optional delegated worker cgroup implementation and verification.

The objective is stronger containment of parser-worker and stage-worker memory consumption without making privileged deployment or Linux-specific dependencies mandatory for ordinary DRE operation.

Use Linux cgroup v2 with operator-provided delegation.

Preserve the existing portable and strict execution profiles.

The new mechanism must:

- Remain opt-in.
- Require explicitly configured, validated delegation.
- Apply bounded memory limits to the worker subtree.
- Keep the service process outside the worker subtree.
- Preserve parent and ancestor cgroup limits.
- Integrate with existing memory reservations.
- Account for parser and stage-worker concurrency.
- Contain worker-induced memory pressure.
- Preserve cancellation and process cleanup.
- Refuse unsafe or unavailable configurations explicitly.

Do not require root execution, privileged containers or unrestricted cgroup access as the default deployment configuration.

Do not automatically modify host cgroup settings.

Do not enable delegation on the owner's infrastructure without authorization.

Do not silently fall back to weaker containment when the delegated mode is explicitly requested.

Preserve current strict memory-envelope admission rather than replacing it with unverified assumptions.

## 5. Delegated cgroup security and lifecycle

Validate:

- The delegated subtree belongs to the intended deployment.
- Required memory controllers are available.
- Effective ancestor ceilings are known.
- Configured worker limits fit the parent resource envelope.
- Untrusted workers cannot modify their own enforcement controls.
- Workers cannot escape the delegated subtree.
- Worker creation does not introduce an uncontained execution race.
- Failed startup leaves no orphaned worker or stale reservation.
- Cancellation and shutdown remove all associated processes.
- Concurrent service instances cannot manipulate one another's worker groups.

Use least-privilege access.

Preserve existing syscall, filesystem, network and credential protections.

Do not represent a separate worker cgroup as protection against every possible service-process OOM failure.

Service-side memory consumption remains a separate enforcement concern.

## 6. Verify delegated worker containment

Create controlled tests for:

- Valid delegation.
- Missing delegation.
- Unreadable or unwritable controllers.
- Insufficient ancestor capacity.
- Invalid resource configuration.
- Worker memory exhaustion.
- Multiple concurrent memory-intensive workers.
- Worker startup failure.
- Cancellation during memory pressure.
- Service survival.
- Worker replacement and reservation cleanup.
- Graceful shutdown.
- Process escape prevention.

Record:

- Configured memory ceilings.
- Effective ancestor ceilings.
- Worker-group memory usage.
- Service memory usage.
- OOM counters and events.
- Worker and service exit status.
- Remaining processes after cleanup.
- Startup and runtime overhead.

Reproduce the original REG-039 pathological workload under the delegated configuration.

Do not deliberately exhaust uncontrolled host resources.

Where CI lacks writable delegation, classify the affected verification as unavailable or incomplete.

Mock tests alone do not establish real kernel-level containment.

Do not bypass GitHub Actions or Codespace permission restrictions to obtain a passing result.

If real delegated execution cannot be verified using available infrastructure, preserve the implementation as experimental and report the precise blocker.

## 7. Targeted migration of remaining expensive stages

The owner authorizes targeted migration of the remaining demonstrated CPU-intensive service-side computations into supervised workers.

Previous profiling attributed residual CPU consumption approximately to:

- Document bounding and re-segmentation: 55%.
- Injection and alias screening: 40%.
- Other work: approximately 5%.

These are workload-specific measurements.

Reprofile the integrated baseline before selecting the final migration scope.

Prioritize document bounding, re-segmentation, injection screening and alias screening where their measured contribution justifies supervised execution.

Reuse the existing ADR-0034 worker infrastructure.

Avoid introducing another worker-management subsystem.

Preserve centralized ownership of authentication, tenancy, search providers, caches, audit records and request orchestration.

Keep the production default unchanged.

Do not migrate the entire engine or redesign unrelated subsystems under this directive.

## 8. Preserve request-wide resource accounting

Extend the existing shared request CPU ledger to all newly supervised stages.

Require:

- Atomic pre-execution CPU reservations.
- Prevention of concurrent over-reservation.
- Measured CPU charging.
- Correct settlement after completion or termination.
- Reservation retention until terminated work is reaped.
- Refusal of new work after exhaustion.
- Bounded IPC.
- Overall wall-clock deadlines.
- Explicit resource-exhaustion outcomes.

Preserve per-document limits.

Measure service-side CPU separately.

Distinguish:

- Actual CPU consumption.
- Configured allowance.
- Supervisor enforcement latency.
- Measured overshoot.
- Remaining cooperative computation.
- Kernel-enforced limits.

Do not characterize a polling-based supervisor as an exact zero-overshoot guarantee.

Do not claim whole-request hard enforcement if remaining in-service work can exceed the configured allowance.

Strict operation must fail closed when a required worker or enforcement mechanism is unavailable.

## 9. Verify the extended hybrid implementation

Compare the integrated baseline against the extended supervised implementation.

Measure:

- Total request CPU.
- Service-thread CPU.
- Worker CPU.
- Whole-request CPU overshoot.
- Cold and warm latency.
- IPC cost.
- Process-group memory.
- Concurrent-request behavior.
- Cancellation latency.
- Worker cleanup.
- Evidence packet equivalence.
- Canonical and compact representation compatibility.
- Citation and provenance preservation.
- Packaging footprint.

Previous CI whole-request overshoot at allowances of 0.5, 1, 2 and 4 seconds was approximately 364, 381, 372 and 829 ms.

Use these as historical reference measurements, not guaranteed reproducible limits.

Evaluate equivalent workloads under controlled conditions.

Preserve evidence quality when sufficient resource allowances permit complete processing.

Disclose timing-dependent partial outcomes.

Do not claim total CPU savings merely because CPU-intensive work moved out of the service process.

## 10. Reconcile BUD-004 without weakening it

The original BUD-004 wording remains authoritative.

The owner authorizes Linux-first strict enforcement while preserving portable operation on macOS and Windows.

Document the exact guarantees for each supported platform and execution profile.

Assess separately:

- Per-document CPU.
- Per-stage CPU.
- Whole-request CPU.
- Per-worker memory.
- Worker-group memory.
- Aggregate service memory.
- Wall-clock termination.
- Cancellation.
- Concurrent resource reservations.

Determine whether the new implementation satisfies every applicable acceptance criterion.

If residual service computation, supervisor overshoot, aggregate memory or platform limitations prevent full satisfaction, retain BUD-004 as IN_PROGRESS.

Do not promote the requirement merely because the authorized implementation is complete.

Do not silently reinterpret the original requirement.

Do not automatically initiate another architectural redesign if this implementation is insufficient.

Document the remaining gap and stop.

## 11. Investigate the remaining calibration false COMPLETE

The owner authorizes investigation of the remaining calibration defect only:

`e850-cont-058`

This is the contradiction-related calibration case remaining after REG-045.

Investigate the exact pipeline mechanism responsible for its incorrect COMPLETE classification.

Distinguish:

- Conflicting source values.
- Evidence selection.
- Subject-value association.
- Contradiction preservation.
- Coverage resolution.
- Ambiguous expected labels.
- Legitimate incomplete evidence.

If a reproducible implementation defect is demonstrated, apply the smallest deterministic correction justified by the evidence.

Add regression tests that fail without the correction.

Preserve the original case and historical output.

Do not alter expected labels merely to improve the result.

Do not introduce auxiliary models, semantic judges or broad ranking changes.

If the defect cannot be resolved through a narrowly scoped correction, document it and stop investigating.

## 12. Preserve untouched validation partitions

The remaining four frozen-validation incorrect COMPLETE cases and two realworld_v2 incorrect COMPLETE cases are not authorized for individual investigation or tuning.

Preserve their labels, recorded outputs and historical results.

Use only calibration and existing regression evidence to implement the authorized correction.

After the implementation is frozen, execute one aggregate validation comparison.

Report:

- Valid passes.
- Valid target misses.
- Fact recall.
- Incorrect COMPLETE counts.
- Contradiction preservation.
- Appropriate abstention.
- Citation grounding.
- Evidence size.
- Resource overhead.

Do not tune repeatedly against aggregate validation results.

Do not expand the correction scope when additional validation defects appear.

Record remaining limitations for future owner-authorized work.

## 13. Integrated mandatory evaluation

Execute applicable GitHub Actions verification for the consolidated baseline and new implementation candidates.

Include:

- Cross-platform unit coverage.
- Integration tests.
- MCP compliance and host interoperability.
- Security regression tests.
- Container and packaging tests.
- Default execution mode.
- Existing strict execution.
- Opt-in hybrid execution.
- Optional delegated containment where supported.
- The complete 850-case deterministic evaluation.
- Existing real-world regression and frozen-validation evaluations.
- Documentation and traceability checks.

Inspect actual benchmark classifications.

Preserve:

- VALID_PASS.
- VALID_TARGET_MISS.
- INVALID_ENVIRONMENT.
- INCOMPLETE.
- EXECUTION_FAILURE.

Use bounded retries for demonstrated external-provider failures.

Do not weaken tests or relabel invalid results to obtain passing CI.

Do not execute paid inference.

## 14. Preserve TST-006 verification

The owner has accepted:

- 850 unique scored deterministic end-to-end cases.
- Historical actual-inference Claude and Fireworks pilots.
- Conventional Baseline A.
- Deterministic Baseline B.
- Canonical and compact representation comparisons.
- CPU and memory measurements.
- Conditional Baseline C.

Preserve TST-006's VERIFIED classification only where integrated evidence continues to satisfy its applicable acceptance criteria.

Evaluation completion does not establish that every quality or efficiency target has been achieved.

Preserve historical target misses and incorrect COMPLETE results.

Report revised measurements separately.

No additional actual-model inference is required or authorized.

## 15. Fireworks and Claude benchmarking remain blocked

Execute zero paid inference requests.

Preserve the original Fireworks ledger:

- Cumulative authorization: USD 1.00.
- Conservative cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400.
- Safety reserve: USD 0.20.

The unused balance is not executable spending authorization.

Do not reset the ledger or modify shared-account billing, quotas, credentials or reload settings.

Claude model-driven benchmarking remains blocked.

No additional spending, paid infrastructure or paid independent security services are authorized.

## 16. Non-publishing release verification

The existing authorization for validation-only release-workflow execution remains active.

Inspect the exact workflow on the consolidated main revision.

Confirm it contains no publishing, package upload, image push, tagging, public release or deployment operations.

Attempt authorized dispatch.

If HTTP 403 persists, provide:

- Exact main commit.
- Direct workflow URL.
- Manual execution instructions.
- Confirmation that the workflow is validation-only.

Do not bypass permissions.

GOV-001 remains incomplete until the required workflow actually executes successfully and its evidence is recorded.

GOV-007 remains blocked by the undecided license.

GOV-008 retains publication-dependent blockers.

No publication, tag creation, licensing change or deployment is authorized.

## 17. Final README and requirement records

Maintain continuous README governance.

Clearly distinguish:

- Implemented capabilities.
- Verified guarantees.
- Experimental and opt-in mechanisms.
- Measured performance.
- Documented limitations.
- Deferred architecture options.

Preserve the established limitations concerning:

- Unproven consistent inference-cost savings.
- Model-dependent latency.
- Limited real-world generalization.
- Remaining incorrect COMPLETE outcomes.
- Platform-dependent enforcement.
- Residual resource-control gaps.
- Absence of independent security assessment.

Preserve REG-011 and all historical governance deviations.

Do not claim v1.0 readiness.

Reconcile all 131 mandatory and eight optional requirements using actual evidence.

Do not promote requirements to reach a predetermined percentage.

## 18. Final internal milestone acceptance

The owner authorizes v0.5-RC acceptance as an internal engineering milestone following successful consolidation and applicable validation.

Acceptance remains scoped to controlled, trusted deployments with appropriate operator configuration and documented limitations.

The newly authorized resource-control and evidence-correction work must remain separately reviewable.

Do not merge new PRs automatically.

If those PRs remain open, distinguish:

- The accepted integrated main baseline.
- The separately verified candidate improvements.
- Remaining owner merge decisions.

Do not represent unmerged implementation as functionality already present on main.

Internal milestone acceptance does not establish public production readiness or complete mandatory requirement satisfaction.

## 19. Final consolidation report

Create:

docs/specifications/V05_RC_FINAL_CONSOLIDATION_REPORT.md

Include:

1. PR #37–#39 merge outcomes.
2. Final integrated main revision.
3. Baseline verification results.
4. Delegated worker cgroup implementation and real-kernel verification.
5. Cgroup security and deployment prerequisites.
6. Extended supervised-stage implementation.
7. Before-and-after CPU, memory and latency measurements.
8. Remaining whole-request enforcement gaps.
9. BUD-004 reconciliation.
10. Calibration defect root cause and correction outcome.
11. Aggregate validation and regression results.
12. Final 850-case evaluation status.
13. TST-006 reconciliation.
14. Release-workflow result or manual-action blocker.
15. Updated requirement classifications.
16. All relevant CI references.
17. New PRs awaiting owner review.
18. Remaining defects and deviations.
19. Internal milestone acceptance scope.
20. Explicit confirmation of no unauthorized spending, inference, account changes, merges, licensing, publication or deployment.

Distinguish measurements, estimates, guarantees and unavailable evidence.

Do not fabricate successful verification.

## 20. Explicit finite stopping condition

Proceed in this order:

1. Verify and merge #37–#39.
2. Establish the consolidated main baseline.
3. Implement optional delegated worker containment.
4. Verify actual containment where supported.
5. Migrate the remaining justified expensive stages.
6. Verify resource accounting and enforcement.
7. Investigate and narrowly correct the authorized calibration defect.
8. Freeze the implementation.
9. Execute final deterministic and aggregate validation.
10. Reconcile BUD-004, TST-006 and applicable governance requirements.
11. Verify non-publishing release mechanics.
12. Complete documentation.
13. Submit focused PRs and the final report.
14. Stop development.

Limit work to one bounded implementation and verification cycle for each newly authorized workstream.

If a workstream cannot establish its intended guarantees, document the blocker and stop that workstream.

Do not repeatedly redesign the architecture to force BUD-004 closure.

Do not expand the calibration investigation into validation tuning.

Do not automatically begin another corrective phase.

Do not begin v0.6.

Do not introduce optional AI capabilities.

Do not execute inference.

After stopping, perform only explicitly authorized administrative verification or documentation reconciliation.

All newly created PRs require owner review before merging.

Any further engineering development requires a new explicit owner directive.

Consolidate the verified baseline. Implement only the three authorized corrective workstreams. Validate. Document. Stop.

Begin execution now.
