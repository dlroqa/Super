# DRE-MCP — FINAL v0.5-RC ENGINEERING ACCEPTANCE AND MANDATORY REQUIREMENT CLOSURE DIRECTIVE

## 1. Repository-owner authorization

The repository owner has reviewed the v0.5 completion report and independent GitHub verification.

The following actions are explicitly authorized:

- Dependency-aware merging of PRs #21 through #31 after final integrated verification.
- Conditional treatment of REQ-SEC-005 according to browser activation.
- Implementation and verification of a fail-closed browser admission gate.
- Preservation of the original browser-security requirement and its traceability.
- Verified non-publishing execution of the release workflow.
- Acquisition of legally reusable real-world evaluation materials.
- Resolution of outstanding engineering defects.
- Verification of computational resource-control guarantees.
- Closure of applicable outstanding mandatory requirements.
- Preparation of the v0.5-RC engineering acceptance milestone.

The following remain unauthorized:

- Additional model-driven inference benchmark sessions.
- Additional paid API usage.
- New paid services.
- Usage-credit purchases.
- Additional subscription charges.
- Paid independent security services.
- Introduction of external credentials without approval.
- Selecting or applying a project license.
- Public release tagging.
- Publishing packages or container images.
- Public deployment.
- Stable v1.0 release designation.

All original master specifications, architectural invariants, mandatory requirements, GitHub Actions First obligations, continuous README governance and requirement traceability requirements remain active.

This directive supplements previous directives.

Where a stricter authorization boundary exists, the stricter boundary takes precedence.

## 2. Final engineering convergence policy

DRE-MCP has reached the final engineering acceptance phase.

Maintain the feature freeze.

This directive is not authorization for another broad capability-expansion cycle.

Accept new implementation work only when it:

1. Closes an outstanding mandatory requirement.
2. Corrects a demonstrated defect.
3. Resolves a documented security or resource-control weakness.
4. Supplies missing verification evidence.
5. Improves reproducibility or compatibility necessary for acceptance.
6. Completes previously authorized real-world evaluation.

Defer unrelated enhancements.

Do not create additional requirements merely to extend the development roadmap.

Do not repeatedly redesign working components without demonstrated necessity.

The objective is a finite, verifiable release-candidate acceptance process.

## 3. Preserve the original project architecture

DRE-MCP must remain a standalone, deterministic, transport-independent research coprocessor.

The primary intelligent model remains responsible for:

- Deciding whether research is necessary.
- Defining research objectives.
- Reasoning over evidence.
- Generating the final answer.

DRE remains responsible for bounded research execution:

- Query planning.
- Query normalization and deduplication.
- Source discovery.
- Parallel retrieval.
- Ranking.
- Caching.
- Extraction.
- Evidence selection.
- Compression.
- Provenance.
- Computational resource enforcement.

Preserve the ordinary single MCP research tool:

`dre_web_research`

Maintain support for:

- MCP stdio.
- MCP Streamable HTTP.
- REST.
- Python SDK.
- CLI.
- Conventional software integrations.

Preserve the canonical evidence contract.

Preserve the opt-in `dre-compact/1` representation.

Do not introduce an internal generative reasoning model.

Do not require GPU hardware.

Do not convert DRE into an autonomous multi-agent research system.

## 4. Record the final independently verified v0.5 evidence

The independently inspected integrated PR is:

- PR #31.
- Head: `c181d97`.
- Branch: `feature/v05-security-review`.
- Status at review: open, non-draft, unmerged and mergeable.

The latest independently confirmed workflow results on that head are:

| Workflow | Run | Result |
|---|---|---|
| CI | 47986724727 | Success |
| Documentation | 47986724693 | Success |
| Benchmarks | 47986724758 | Success |
| Live integration | 47986724701 | Skipped |

Benchmark run 47986724758 completed all four jobs successfully:

- live-discovery;
- fixture-benchmark;
- load-test;
- live-benchmark.

The earlier integrated benchmark run 47985756526 failed because four live reports were INVALID_ENVIRONMENT.

Preserve that failure in the historical record.

Update the completion report, implementation status, README and applicable traceability records to incorporate the subsequent successful workflow.

Inspect the actual benchmark reports and their outcome classifications before asserting that every individual measurement is valid.

Do not equate workflow success alone with evidence of every required guarantee.

The earlier independent review confirmed workflow and job outcomes but did not independently reproduce the measurements.

## 5. Dependency-aware merging of PRs #21–#31

The repository owner authorizes merging the existing v0.5 pull requests:

- #21 — requirement closure and readiness gate.
- #22 — parser sandbox.
- #23 — strict Linux isolation.
- #24 — OAuth/OIDC.
- #25 — shared resource controls.
- #26 — release mechanics.
- #27 — audit retention.
- #28 — COMPLETE classification correction.
- #29 — parser fuzzing.
- #30 — quick-mode authoritative discovery.
- #31 — integrated security review and RESP hardening.

These PRs form multiple dependent stacks.

PR #31 already contains the integration of the relevant stacks.

Do not assume that simply merging all eleven PRs numerically is the correct strategy.

Before any merge:

1. Retrieve every current PR head.
2. Inspect its current base branch.
3. Construct the actual dependency graph.
4. Confirm applicable required checks pass.
5. Inspect changes since the last reviewed commits.
6. Confirm that no unauthorized changes have appeared.
7. Confirm that the integrated tree contains every authorized implementation.
8. Identify commits already included through previous stack merges.
9. Confirm the intended final tree.
10. Verify that repository permissions and branch protections permit the operation.

Choose a dependency-aware, history-preserving merge strategy.

Where sequential stack merging is appropriate, retarget dependent PRs carefully.

Where the integrated PR provides the safer merge path, document that decision and prove that no authorized change is omitted.

Do not duplicate commits unnecessarily.

Do not falsely report that a PR was merged if its changes were incorporated through another merge.

Distinguish:

- Directly merged PRs.
- PRs incorporated through an integrated merge.
- Superseded PRs.
- PRs requiring closure or retargeting.

Use reviewed-head matching or equivalent safeguards where supported.

Do not bypass branch protections.

Do not delete feature branches while dependent PRs require them.

If permissions prevent the required operation, document the exact owner action required.

## 6. Establish the validated v0.5 baseline

After the authorized merge operation:

- Synchronize main.
- Record the resulting commit history.
- Confirm the final tree matches the validated integrated implementation, except for explicitly reviewed acceptance-record changes.
- Verify applicable post-merge CI.
- Verify documentation checks.
- Verify required benchmark evidence.
- Execute applicable live integration verification if needed.
- Update README.md and all engineering records.
- Record the accepted v0.5 engineering baseline.

Do not publish, tag or deploy.

This is acceptance of a development milestone.

It is not authorization to release software publicly.

Authorization to merge PRs #21–#31 does not authorize automatically merging new acceptance-phase PRs.

Leave new PRs open for owner review.

## 7. Reconcile the mandatory requirement register

The v0.5 completion report lists:

- Mandatory requirements: 131.
- VERIFIED: 126.
- IMPLEMENTED: 1.
- IN_PROGRESS: 2.
- NOT_STARTED: 1.
- BLOCKED: 1.
- Optional requirements: 8.

The reported outstanding mandatory requirements are:

| Requirement | Reported status |
|---|---|
| REQ-GOV-001 | IMPLEMENTED |
| REQ-GOV-007 | BLOCKED |
| REQ-GOV-008 | IN_PROGRESS |
| REQ-SEC-005 | NOT_STARTED |
| REQ-TST-006 | IN_PROGRESS |

Retrieve the authoritative requirement definitions and acceptance criteria.

Independently reconcile the reported counts.

Do not rely exclusively on abbreviated descriptions or previous completion reports.

Also reassess any previously VERIFIED requirement where known limitations may contradict its acceptance criteria.

In particular, review REQ-BUD-004.

Preserve the existing requirement denominator unless an explicitly authorized specification change requires otherwise.

Do not delete requirements.

Do not silently weaken their acceptance criteria.

Do not reclassify mandatory requirements as optional to increase the completion percentage.

## 8. Implement the authorized conditional interpretation of REQ-SEC-005

The repository owner explicitly authorizes the following interpretation:

REQ-SEC-005 applies to browser rendering when browser rendering is implemented and enabled.

The original requirement remains preserved.

The existing requirement summary includes:

"Revalidate browser subrequests; sandbox browsers."

Do not delete or replace the original requirement.

Document its conditional applicability through an architecture decision and the authoritative traceability records.

The existing static research baseline does not require a browser.

Do not implement a browser merely to satisfy a requirement that is conditional on browser activation.

Do not represent a browser sandbox as implemented if no browser implementation exists.

## 9. Verify a fail-closed browser admission gate

Implement or verify an enforceable admission gate preventing browser rendering from being activated without the required protections.

The gate must ensure:

- Browser rendering remains unavailable in the existing baseline.
- Unsupported browser configuration cannot silently activate a browser.
- Missing browser isolation causes activation refusal.
- Missing browser-subrequest validation causes activation refusal.
- A future browser adapter cannot bypass the applicable security requirements.
- Browser-related configuration errors are explicit.
- Static extraction remains unaffected.

Test:

- Attempts to enable an unavailable browser.
- Attempts to enable browser rendering without isolation.
- Attempts to enable a browser adapter without subrequest validation.
- Attempts to bypass the admission configuration.
- Normal static extraction with browser rendering disabled.

Do not rely solely on README statements or comments.

The gate must be enforceable through the applicable configuration and execution paths.

Record the exact verified guarantee.

If browser functionality remains absent, classify the requirement as conditionally satisfied, conditionally applicable or not currently applicable according to the established governance framework.

Do not classify it as an implemented browser sandbox.

If the existing status taxonomy cannot represent conditional applicability accurately, introduce the smallest necessary governance extension and document its semantics.

Report conditionally satisfied requirements separately from implemented-and-tested capabilities.

## 10. Review REQ-BUD-004 against its authoritative acceptance criteria

The independent review retrieved the requirement summary:

"Estimated spend and CPU/memory limits; unknown cost not zero."

The v0.5 report marks BUD-004 VERIFIED.

However, the report also states:

- The default `off` extraction mode is cooperative.
- A pathological HTML document can consume approximately 9.2 seconds of CPU.
- Background thread computation may continue after the request expires.
- Process and strict modes provide stronger termination behavior.
- In-process stages are structurally bounded rather than universally kernel-enforced.
- macOS and Windows have weaker guarantees.
- Strict Linux provides additional kernel-backed controls.

Conduct a precise acceptance review.

Determine which guarantees the original specification actually requires for:

- Default operation.
- Portable operation.
- Process-isolated operation.
- Strict Linux operation.
- Per-document processing.
- Whole-request processing.
- Service-wide resource consumption.

Do not equate a verified worker CPU limit with a verified hard whole-request CPU ceiling.

Do not equate a cgroup CPU bandwidth quota with a finite accumulated CPU-time allowance.

Do not equate RLIMIT_AS with aggregate resident-memory enforcement.

Do not describe a measured upper bound as a formal kernel guarantee.

If existing evidence does not satisfy the requirement's actual acceptance criteria, return the requirement to the appropriate incomplete status.

A temporary reduction in verified requirement counts is acceptable when necessary for accuracy.

## 11. Resolve the default extraction resource-control concern

Investigate the pathological HTML workload reported during the v0.5 security review.

The current `off` isolation mode may allow a parser thread to continue running after its parent request expires.

Reproduce the issue using the existing controlled regression fixture.

Measure:

- Request deadline.
- CPU consumption.
- Parser completion time.
- Cancellation behavior.
- Background work after cancellation.
- Concurrent-request impact.
- Worker or thread resource release.
- Memory consumption.

Compare:

- Existing `off` mode.
- Process-isolated mode.
- Strict Linux mode.

Evaluate whether process isolation should become:

- The recommended mode for untrusted web content.
- A required mode for specified security profiles.
- A candidate default configuration.

This directive does not automatically authorize a compatibility-breaking global default change.

If a default change is necessary to satisfy a mandatory safety requirement, document the exact requirement, security rationale, compatibility implications and migration behavior.

Prepare the change for owner review.

Do not preserve an unsafe default merely to retain favorable benchmark numbers.

Do not silently remove an existing configuration option.

## 12. Verify strict Linux resource enforcement

Retain and verify the strict Linux profile.

Review the existing mechanisms:

- CPU supervisor.
- Per-document CPU reservations.
- RLIMIT_CPU.
- RLIMIT_AS.
- Operator-provided cgroup v2 memory ceiling.
- Worker termination.
- Worker replacement.
- Seccomp restrictions.
- No-new-privileges.
- Bounded queues and IPC.

Verify:

- Startup fails closed when required protections are missing.
- CPU-intensive workers are terminated.
- Memory-intensive workers are contained.
- Cancelled workers do not continue indefinitely.
- Worker failures release reservations.
- Resource ceilings remain effective across concurrent requests.
- Worker restarts remain bounded.
- Parser output remains bounded.
- Shutdown leaves no uncontrolled worker processes.

Measure actual CPU enforcement overshoot.

Document enforcement granularity and supported Linux environments.

Distinguish:

- Per-worker limits.
- Per-document limits.
- Per-request limits.
- Aggregate service limits.
- Wall-clock termination.
- Cooperative accounting.

Preserve portable macOS and Windows operation.

Do not claim strict Linux guarantees on unsupported platforms.

## 13. Investigate whole-request computational bounds

Review CPU-intensive work outside isolated parsers:

- Ranking.
- Deduplication.
- Evidence selection.
- Compression.
- Integrity validation.
- Serialization.
- Cache processing.
- Document routing.

The earlier REG-030 improvement reduced pathological in-process execution substantially.

Verify the actual algorithmic and structural limits that now prevent recurrence.

Use controlled synthetic workloads.

Measure:

- Worst observed CPU time.
- Cancellation responsiveness.
- Maximum input size.
- Maximum candidate count.
- Maximum passage count.
- Serialization size.
- Concurrent workload effects.

Where a whole-request hard CPU guarantee is required but not implemented, identify the exact gap.

Implement the smallest justified correction.

If closure requires a material architectural redesign, document the blocker instead of beginning an unrelated indefinite refactor.

## 14. Resolve remaining incorrect COMPLETE classifications

The reported REG-031 improvement reduced false COMPLETE outcomes from 69 to 3 across 384 benchmark cases.

Preserve this improvement.

Investigate the remaining c04 cases individually.

Determine whether the issue arises from:

- An underspecified required fact.
- An ambiguous evaluation label.
- Missing entity association.
- Incorrect value matching.
- Insufficient coverage semantics.
- An actual unsupported claim.

Do not simply modify expected results to eliminate a failing benchmark.

If a benchmark requirement is underspecified, preserve the original case and document why its interpretation is ambiguous.

Add a separately labelled corrected regression case.

For h02, investigate the sixteen cases that changed from COMPLETE to BUDGET_EXHAUSTED.

Determine whether this correctly reflects insufficient evidence or reveals a legitimate lexical coverage limitation.

Maintain the prohibition against resolving facts through question echoes.

Do not restore false completeness to improve apparent success rates.

The preferred outcome is:

- No known reproducible incorrect COMPLETE classification on the established regression corpus.
- Truthful PARTIAL or INSUFFICIENT_EVIDENCE outcomes where evidence is inadequate.
- No material regression in fact recall or citation integrity.

These are provisional acceptance objectives, not authorization to hide unresolved defects.

## 15. Resolve the REG-011 determinism flake

The v0.5 completion report identifies an unexplained determinism failure associated with CI run 47943126450.

This issue is particularly important because determinism is a foundational architectural invariant.

Investigate the actual failure mechanism.

Evaluate:

- Concurrent fetch completion order.
- Scheduler timing.
- Cache state.
- Candidate ordering.
- Stable tie-breaking.
- Dictionary or set iteration.
- Hash randomization.
- Ranking ties.
- Deadline boundaries.
- Retry behavior.
- Provider variability.
- Serialization differences.

Distinguish legitimate differences caused by changing external data or deadlines from unintended nondeterministic evidence selection under equivalent inputs.

Use captured fixtures and deterministic replay.

Test multiple seeds and controlled completion-order permutations.

Record failing seeds and differing execution paths.

Do not merely increase the number of retries until CI passes.

Do not suppress flaky assertions without identifying their cause.

If a definitive cause cannot be reproduced, retain the issue explicitly and document the diagnostic evidence.

Do not claim the defect is resolved solely because subsequent runs pass.

## 16. Investigate worker startup variance

Reported cold worker startup measurements varied approximately between:

- 424 ms.
- 495 ms.
- 664 ms.
- 736 ms.

The current explanation is likely runner variance, but that explanation is unproven.

Conduct a controlled comparison where practical.

Separate:

- Process creation.
- Python interpreter initialization.
- Parser imports.
- PDF dependency loading.
- Sandbox initialization.
- Worker warm-up.
- IPC handshake.
- CI runner scheduling.

Measure repeated cold and warm starts within the same runner job.

Do not compare unrelated runner measurements as though they were controlled experiments.

Do not claim a startup optimization unless a reproducible improvement exists.

Retain startup overhead as a documented limitation if no defect is identified.

Do not introduce unnecessary worker-pool complexity merely to improve one noisy metric.

## 17. Execute the authorized real-world corpus acquisition

The repository owner authorizes storage of:

- Source metadata.
- Research objectives.
- Independently created evaluation labels.
- Verified legally reusable documents.
- Appropriately authorized excerpts.

The previous real-world evaluation methodology exists, but corpus acquisition was deferred.

Complete the authorized acquisition within a finite scope.

Prefer sources with clear reuse rights, including:

- Public-domain materials.
- Government publications with verified applicable reuse status.
- Permissively licensed technical documentation.
- Openly licensed specifications.
- Appropriately licensed research materials.
- Independently generated test documents.

Do not assume that public accessibility establishes reuse permission.

Do not assume that all government documents are public domain.

Do not assume that a permissive software repository license necessarily applies to every associated document.

Verify the actual reuse terms for each stored document.

## 18. Corpus storage and provenance policy

For every stored evaluation source, record:

- Source URL.
- Publisher.
- Document title.
- Retrieval date.
- Applicable reuse basis.
- License identifier where available.
- License or terms reference.
- Attribution requirements.
- Content hash.
- Stored material scope.
- Any required notices.
- Applicable modifications.

Preserve required third-party notices.

Do not add a project license.

Third-party attribution and license compliance must not be represented as licensing DRE-MCP itself.

Do not commit:

- Unauthorized complete copyrighted articles.
- Restricted database contents.
- Paywalled materials obtained through unauthorized means.
- Confidential information.
- Personal information unnecessary for evaluation.
- Authentication credentials.
- Signed access URLs.
- Sensitive query parameters.
- Provider data whose storage violates applicable terms.

Where reuse permission is uncertain, store only permitted metadata and independently created labels, or exclude the source.

Document exclusions.

Do not attempt to obtain restricted materials through access-control circumvention.

## 19. Real-world evaluation corpus design

Create a representative but bounded corpus.

Suggested initial scope:

- Approximately 40–60 independently authored research objectives.
- Approximately 20–30 verified legally reusable real-world documents.
- A mixture of technical documentation, official specifications, government publications, research material and software release information.

These are provisional scope limits.

A smaller corpus is acceptable if source rights or quality prevent responsible expansion.

Include examples involving:

- Simple factual research.
- Numerical facts.
- Dates.
- Versions.
- Official documentation.
- Standards.
- Conflicting information.
- Multiple source alternatives.
- Unanswerable objectives.
- Primary and secondary source distinctions.
- Misleading or incomplete search results.
- PDF and Office document extraction where legally reusable material is available.

Separate:

- Calibration.
- Held-out evaluation.
- Regression cases.

Avoid evaluation leakage.

Do not use the held-out labels to tune ranking weights.

Preserve source provenance and document reuse conditions.

## 20. Evaluate real-world retrieval quality

Use the acquired corpus to measure:

- Candidate-level fact recall.
- Final evidence recall.
- Primary-source candidate inclusion.
- Primary-source packet inclusion.
- Citation correctness.
- Numeric integrity.
- Evidence sufficiency.
- Incorrect COMPLETE outcomes.
- Appropriate abstention.
- Contradiction preservation.
- Quick-mode retrieval effectiveness.
- Standard-mode retrieval effectiveness.
- Evidence packet size.
- Backend latency.
- CPU consumption.
- Memory consumption.

Distinguish deterministic replay from live retrieval.

Record live search-result acquisition variability.

Where provider terms restrict snapshot storage, use permitted metadata and appropriately sourced document fixtures.

Do not claim generalized performance from a modest corpus.

Compare the results with the existing synthetic evaluation.

Document where synthetic benchmarks appear unrepresentative.

Preserve unfavorable findings.

## 21. Complete authorized real-world document validation

Use verified legally reusable documents to expand PDF and Office extraction testing.

Include, where available:

- Multi-page PDFs.
- Technical specifications.
- Reports.
- Tables.
- Footnotes.
- Numerical data.
- Multi-section DOCX files.
- Multi-sheet XLSX files.
- Multi-slide PPTX files.

Measure:

- Extracted text quality.
- Expected fact recall.
- Page and section attribution.
- Sheet and slide attribution.
- Numerical integrity.
- Citation usability.
- Partial extraction disclosure.
- Resource consumption.
- Parser failure behavior.

Distinguish real-document results from generated fixtures.

Do not enable OCR.

Do not introduce visual document models.

Do not execute spreadsheet formulas, macros or embedded document actions.

Maintain the existing format-support boundaries.

Reconcile DEV-007 and DEV-008 after the authorized corpus and real-document work.

Do not mark the deviations resolved if only their methodology documents have been updated.

## 22. Preserve source-discovery admission boundaries

The reported quick-mode authoritative discovery improvement is +9.1 percentage points on the held-out fixture corpus.

The previously established admission target was 15 percentage points.

The source-hint public contract remains unadmitted.

Do not introduce a public source-hint field.

Authoritative discovery remains experimental unless existing acceptance criteria are independently satisfied.

Use the new real-world corpus to evaluate current behavior.

Do not launch another broad source-discovery development cycle.

Implement only demonstrated defect corrections necessary for acceptance.

Do not alter default query budgets merely to improve benchmark results.

Do not enable experimental discovery by default solely because one small benchmark improves.

## 23. Authorize non-publishing release-workflow validation

The repository owner explicitly authorizes execution of the release workflow only when non-publishing behavior has been verified.

The objective is to supply direct verification evidence for REQ-GOV-001.

This is not authorization to publish the software.

Before execution, inspect:

- Workflow triggers.
- Workflow permissions.
- Every job.
- Every step.
- Referenced reusable workflows.
- Referenced actions.
- Shell scripts.
- Conditional execution.
- Artifact handling.
- Credential requirements.
- Release creation logic.
- Package publishing logic.
- Container publishing logic.

Confirm that the selected validation path cannot:

- Create a public release.
- Create or push release tags.
- Publish packages.
- Publish container images.
- Upload unauthorized distributable release artifacts.
- Use external publishing credentials.
- Change project licensing.
- Deploy a service.

Do not assume a workflow is non-publishing because it is described as a dry run.

Verify its actual execution path.

## 24. Non-publishing release verification requirements

Where supported, execute the release workflow in an explicit validation-only mode.

Use the minimum necessary workflow permissions.

Prefer read-only repository permissions.

Disable publishing steps through enforceable workflow design rather than informal instructions.

Verify:

- Source-distribution creation.
- Wheel creation.
- Package metadata.
- Version consistency.
- Reproducible builds.
- Checksums.
- SBOM generation.
- Build provenance where applicable.
- Clean installation.
- Dependency integrity.
- Forbidden-path checks.
- Release validation without publication.

Keep build artifacts ephemeral unless explicitly authorized otherwise.

The repository is public.

Do not assume uploaded CI artifacts are private.

Do not upload distributable release packages to public-accessible artifact storage.

If the existing workflow necessarily uploads such artifacts, modify or introduce an explicit non-uploading validation path before execution.

Do not weaken verification to avoid publication restrictions.

## 25. Handle release-workflow permission blockers

The prior report states that the available token receives HTTP 403 for workflow dispatch.

Do not bypass this restriction.

After establishing a verified non-publishing execution path:

- Attempt only the authorized trigger mechanism.
- If dispatch remains unavailable, identify the exact workflow and safe input values.
- Provide the repository owner with precise manual execution instructions.
- Preserve the workflow verification requirement as incomplete until actual execution occurs.

Do not mark GOV-001 VERIFIED based solely on preparing a workflow.

Do not substitute unrelated packaging checks for the actual release-workflow requirement without explicit justified reconciliation.

If the owner must manually initiate the run, continue independent engineering work.

## 26. Preserve licensing and publication blockers

The repository owner has explicitly deferred project licensing.

REQ-GOV-007 remains blocked.

Do not:

- Add Apache-2.0.
- Add MIT.
- Add GPL.
- Add any other project license.
- Change project licensing terms.
- Represent public repository visibility as permission to redistribute the project.

REQ-GOV-008 remains subject to license and publication authorization.

Verify all permitted release mechanics.

Do not mark the publication requirement complete if its acceptance criteria require an actual unauthorized publication.

Distinguish:

- Implemented release mechanics.
- Verified non-publishing workflow execution.
- License approval.
- Publication authorization.
- Actual publication.

Do not conflate them.

## 27. Maintain the inference-testing suspension

The repository owner has not verified additional paid usage settings.

Therefore:

- Execute zero additional model-driven benchmark sessions.
- Do not execute the prepared six-session v0.4 pilot.
- Do not initiate additional Claude Code benchmark sessions.
- Do not configure API credentials.
- Do not enable extra usage.
- Do not purchase credits.
- Do not incur separate API charges.
- Do not transfer subscription credentials into CI.

Preserve HOST_PILOT_V04.md and its prepared benchmark design.

Preserve the existing historical model-driven measurements.

The latest completed actual inference evaluation remains the v0.3 pilot.

REQ-TST-006 must retain the appropriate incomplete or blocked status unless its authoritative acceptance criteria are independently satisfied through already authorized evidence.

Do not substitute simulations for actual inference measurements.

Do not claim new primary-model token savings.

Do not claim new financial savings.

Normal Claude Code implementation work does not authorize nested model-driven benchmarking.

## 28. Reconcile outstanding benchmark requirements

The independently retrieved requirement summary for REQ-TST-006 includes:

"Baselines A and C; host inference rounds/tokens; CPU/memory; 850-case suite."

Do not reduce this requirement to the six-session inference pilot alone.

Retrieve and inspect its full authoritative definition.

Identify which portions are:

- Already implemented.
- Already verified.
- Independently executable without inference.
- Blocked by inference authorization.
- Dependent on optional capabilities.
- Not yet implemented.

Complete applicable deterministic evaluation portions where they fall within the authorized feature freeze.

Do not enable heavyweight optional models solely to produce Baseline C results.

Do not falsely represent a smaller benchmark suite as the required 850-case suite.

If a requirement component needs a separate owner decision, document it explicitly.

Preserve all historical results.

## 29. Final security and residual-risk review

Reassess the v0.5 security findings and known limitations.

Prioritize:

- Parser resource exhaustion.
- Strict Linux enforcement.
- Seccomp sandbox boundaries.
- SSRF protections.
- DNS rebinding.
- Redirect validation.
- JWT validation.
- JWKS endpoint trust.
- Tenant isolation.
- Shared resource controls.
- Valkey/Redis protocol handling.
- Malformed backend responses.
- Fail-closed behavior.
- Audit retention.
- Cache boundaries.
- Evidence archive isolation.
- Dependency vulnerabilities.
- Secret handling.
- Graceful shutdown.

Preserve REG-034 and its bounded RESP parsing protections.

Verify that malformed backend replies enter the configured outage policy.

Review the accepted JWKS trust-boundary exception.

Confirm that operator-configured JWKS destinations cannot be changed by ordinary research requests or untrusted token claims.

Do not begin an unrelated security-architecture expansion.

Correct demonstrated material defects.

Document accepted residual risks with explicit scope.

## 30. Independent security testing remains outside authorization

The repository owner has not authorized paid independent security services.

Do not purchase a penetration test.

Do not contact or contract a third-party security provider.

Do not incur security-service fees.

Continue using authorized:

- Automated security tests.
- Static analysis.
- Dependency scanning.
- Threat-model reviews.
- Controlled local security probes.
- Deterministic parser fuzzing.
- GitHub Actions security validation.

Do not describe these activities as an independent professional penetration test.

Record independent external security validation as an outstanding consideration before any future public or multi-tenant production exposure.

Do not expose DRE publicly.

## 31. Preserve benchmark-integrity controls

Continue using the established benchmark outcome classifications:

- VALID_PASS.
- VALID_TARGET_MISS.
- INVALID_ENVIRONMENT.
- INCOMPLETE.
- EXECUTION_FAILURE.

Invalid or incomplete measurements must not satisfy verification gates.

Preserve:

- Failed historical runs.
- Provider outages.
- Valid unfavorable results.
- Missed targets.
- Diagnostic artifacts where authorized.

Do not repeatedly rerun live benchmarks indefinitely to obtain favorable environmental conditions.

Use a bounded retry policy.

Separate environmental invalidity from software failure.

Prefer deterministic captured-source evidence for regression verification.

Live benchmarks remain supplemental evidence of actual external retrieval behavior.

## 32. Execute final regression verification

Create a finite acceptance test matrix covering applicable:

- Core research execution.
- MCP stdio.
- MCP Streamable HTTP.
- REST.
- Python SDK.
- CLI.
- Canonical evidence.
- Compact evidence.
- Cache freshness.
- Cache isolation.
- Evidence provenance.
- Contradiction preservation.
- Coverage status.
- HTML extraction.
- PDF extraction.
- Office extraction.
- Portable operation.
- Process-isolated operation.
- Strict Linux operation.
- Authentication.
- OAuth/OIDC.
- Shared controls.
- Audit retention.
- Telemetry.
- Cancellation.
- Shutdown.
- Resource exhaustion.
- Clean installation.
- Release-workflow validation.

Use representative risk-based combinations.

Avoid unnecessary combinatorial test expansion.

Verify supported platforms separately where guarantees differ.

Preserve the existing cross-platform baseline.

Do not mark unsupported capabilities as verified.

## 33. Preserve lightweight operation

The project must remain practical as a standalone research module.

Do not require:

- Redis or Valkey for ordinary local operation.
- An external identity provider.
- A browser.
- An auxiliary LLM.
- Embedding models.
- A GPU.
- A paid service.
- A distributed compute framework.

Keep optional components independently selectable.

Verify that missing optional dependencies produce explicit supported errors.

Preserve clean core installation.

Do not increase baseline dependencies without documented necessity.

Measure package footprint and startup changes where relevant.

## 34. Maintain the feature freeze

The following remain deferred unless a mandatory requirement explicitly requires them:

- Crawl4AI.
- Browser rendering.
- LLMLingua.
- Neural ranking.
- Embedding models.
- Generative compression.
- Autonomous agents.
- OCR.
- Visual document models.
- Additional public tool endpoints.
- New source-hint contract fields.
- Additional search-provider integrations.
- Unnecessary transport adapters.

Do not make compact representation the global default.

Do not introduce another major release roadmap.

Do not invent a v0.6 feature phase merely because optional requirements remain.

Optional capabilities must not block acceptance unless the authoritative specification explicitly establishes that dependency.

## 35. GitHub Actions First

Continue using GitHub Actions as the authoritative environment for substantial:

- Builds.
- Packaging.
- Rendering.
- Unit tests.
- Integration tests.
- Regression tests.
- MCP compliance.
- Security tests.
- Parser fuzzing.
- Resource enforcement.
- Cross-platform verification.
- Load testing.
- Deterministic benchmarking.
- Documentation validation.
- Non-publishing release verification.

Local execution remains appropriate for lightweight targeted diagnostics.

Do not perform unauthorized inference testing locally or in CI.

Do not introduce paid infrastructure.

If runner limitations prevent verification, record the actual blocker.

Do not weaken security controls to obtain green checks.

Do not configure privileged or publicly exposed runners without explicit authorization.

## 36. Continuous README governance

Update README.md alongside implementation and acceptance work.

Accurately document:

- Accepted merged v0.5 baseline.
- v0.5-RC acceptance status.
- Actual supported interfaces.
- Portable and strict Linux execution guarantees.
- Default extraction-mode limitations.
- CPU and memory enforcement.
- Conditional browser requirement.
- Verified browser admission refusal.
- Document extraction support.
- Real-world evaluation results.
- Benchmark validity.
- Historical inference measurements.
- Current inference suspension.
- Authentication.
- Shared controls.
- Security limitations.
- Release-workflow verification.
- Licensing status.
- Remaining administrative blockers.

Continue maintaining:

- CLAUDE.md
- AGENTS.md
- REQUIREMENTS.md
- TRACEABILITY_MATRIX.md
- traceability.yaml
- IMPLEMENTATION_STATUS.md
- IMPLEMENTATION_PLAN.md
- KNOWN_LIMITATIONS.md
- DEVIATIONS.md
- Architecture decision records
- Security reviews
- Benchmark reports
- Changelog
- Readiness register

Keep applicable governance instructions consistent.

Preserve historical results.

Do not rewrite prior reports to hide unfavorable measurements.

Add dated corrections or subsequent evidence references where necessary.

## 37. Repository integrity

Investigate unexpected worktree changes.

Inspect exact differences.

Establish attribution and authorization where possible.

Do not silently commit unexplained modifications.

Do not overwrite unrelated user work.

Avoid system Python dependency installation.

Use the repository's established isolated dependency-management workflow.

Do not introduce new credentials.

Do not expose secrets through logs or committed benchmark records.

Preserve reproducible builds and pinned dependencies.

## 38. Final mandatory requirement verification policy

A mandatory requirement may transition to VERIFIED only when:

1. Its authoritative acceptance criteria are satisfied.
2. The required implementation exists.
3. Applicable verification tests pass.
4. Evidence references are recorded.
5. Verification applies to the correct code revision.
6. Platform limitations are accurately documented.
7. Known defects do not contradict the claimed guarantee.

For conditional requirements:

- Preserve the original requirement.
- Record the activation condition.
- Verify that the condition is currently absent or safely controlled.
- Verify the fail-closed admission gate.
- Distinguish conditional satisfaction from full implementation.

For blocked requirements:

- Record the exact blocker.
- Identify the owner action required.
- Preserve any independently completed portions.
- Do not falsely report closure.

Do not optimize the verification percentage at the expense of accuracy.

## 39. Establish the final v0.5-RC acceptance decision

At completion, provide separate acceptance conclusions for:

### A. Functional readiness

Research interfaces, extraction, evidence handling and deterministic execution.

### B. Evidence-quality readiness

Fact recall, citation integrity, primary-source behavior, coverage correctness and real-world evaluation.

### C. Resource-control readiness

CPU, memory, cancellation and isolation guarantees by execution profile and platform.

### D. Security readiness

Implemented and verified controls, unresolved risks and independent-validation limitations.

### E. Operational readiness

Authentication, shared controls, reliability, audit, telemetry and installation.

### F. Deterministic performance readiness

Verified backend latency, CPU, memory, caching and output-size behavior.

### G. Actual inference-efficiency readiness

Historical model-driven evidence and outstanding authorized evaluation.

### H. Administrative release readiness

License, publication and deployment authorization.

The v0.5-RC engineering milestone may be recommended only within its documented operational scope.

Do not declare stable v1.0 readiness merely because most mandatory requirements are closed.

Do not describe an internal engineering milestone as a publicly released product.

## 40. Required final acceptance report

Create:

`docs/specifications/V05_RC_ACCEPTANCE_REPORT.md`

The report must include:

1. Exact reviewed v0.5 integrated head.
2. Final benchmark evidence reconciliation.
3. Actual PR dependency graph.
4. Authorized merge strategy.
5. Merge outcomes for PRs #21–#31.
6. Resulting main commit.
7. Final integrated tree verification.
8. Post-merge GitHub Actions results.
9. Starting mandatory requirement classifications.
10. Final mandatory requirement classifications.
11. Conditional treatment of SEC-005.
12. Verified fail-closed browser admission behavior.
13. BUD-004 acceptance review.
14. Default extraction resource-control investigation.
15. Strict Linux CPU and memory verification.
16. Whole-request resource-control limitations.
17. REG-031 remaining coverage findings.
18. REG-011 determinism investigation.
19. Worker startup variance investigation.
20. Real-world corpus acquisition.
21. Source reuse and provenance records.
22. Real-world retrieval evaluation results.
23. Real-world document extraction results.
24. DEV-007 and DEV-008 reconciliation.
25. Non-publishing release-workflow inspection.
26. Actual release-workflow execution result.
27. GOV-001 verification status.
28. TST-006 component-level reconciliation.
29. Remaining security findings.
30. Final regression test results.
31. Benchmark validity results.
32. All relevant GitHub Actions references.
33. New acceptance-phase PRs.
34. Remaining defects and limitations.
35. Explicit owner-decision blockers.
36. Explicit confirmation of zero additional model-driven benchmark sessions.
37. Explicit confirmation of no additional paid API usage.
38. Explicit confirmation of no paid independent security services.
39. Explicit confirmation of no project license selection.
40. Explicit confirmation of no publication or deployment.
41. Separate readiness conclusions for categories A–H.
42. Final finite list of remaining actions before v1.0.
43. Recommendation for acceptance or rejection of the v0.5-RC engineering milestone.

Do not omit unfavorable results.

Do not fabricate verification evidence.

If work is incomplete, state precisely what remains incomplete.

## 41. Final requirement-accounting summary

The anticipated administrative blockers are:

- REQ-GOV-007: license approval.
- REQ-GOV-008: publication authorization and any remaining publication-dependent acceptance criteria.
- Applicable portions of REQ-TST-006: suspended model-driven inference evaluation.

REQ-GOV-001 may be closed only after its actual release-workflow acceptance criteria are satisfied.

REQ-SEC-005 must be handled according to the owner-authorized conditional interpretation and verified admission gate.

REQ-BUD-004 must retain or regain VERIFIED status only when its authoritative guarantees are demonstrably satisfied.

Do not assume that these actions will produce a predetermined verification count.

Report the actual result.

Distinguish:

- Verified mandatory implementation.
- Verified conditional safeguards.
- Conditionally inapplicable functionality.
- Implemented but unverified functionality.
- In-progress functionality.
- Owner-blocked requirements.

## 42. Finite development stopping condition

After completing the authorized acceptance work:

- Stop initiating additional feature work.
- Do not automatically start another optimization phase.
- Do not create an indefinite backlog of speculative improvements.
- Do not introduce further optional requirements.
- Do not repeatedly rerun successful verification without a concrete reason.
- Do not begin another inference benchmark.
- Do not publish or deploy.

Submit the acceptance report and focused PRs.

Identify only:

- Unresolved mandatory requirements.
- Demonstrated material defects.
- Required owner decisions.
- Necessary future independent verification.

The next decision must be whether the engineering release candidate is accepted.

It must not automatically become another major development cycle.

## 43. Execution order

Proceed in this order unless documented dependencies require adjustment:

1. Verify the latest integrated PR and benchmark evidence.
2. Reconcile and merge the authorized PR stack using a dependency-aware strategy.
3. Establish validated main.
4. Reconcile the mandatory requirement register.
5. Implement and verify the conditional browser admission gate.
6. Review BUD-004 and the default extraction resource-control concern.
7. Verify strict Linux computational guarantees.
8. Investigate remaining incorrect COMPLETE cases.
9. Investigate the determinism flake.
10. Investigate worker startup variance.
11. Acquire the authorized real-world corpus.
12. Execute bounded real-world retrieval and document evaluations.
13. Inspect and execute the non-publishing release workflow where permitted.
14. Reconcile remaining benchmark requirement components.
15. Perform final security and regression verification.
16. Update all documentation and traceability records.
17. Produce the final v0.5-RC acceptance report.
18. Submit focused acceptance PRs for owner review.
19. Stop major development activity pending owner acceptance.

Independent work may proceed in parallel when appropriate.

If an authorized task is blocked, document the exact blocker and continue independent authorized work.

Do not stop after merely producing a conceptual plan.

Do not pursue indefinite feature expansion.

Preserve the single-tool architecture, deterministic execution, portability, resource efficiency, evidence integrity, security and backward compatibility.

Verify what exists.

Correct what is defective.

Close what can legitimately be closed.

Disclose what remains blocked.

Begin execution now.
