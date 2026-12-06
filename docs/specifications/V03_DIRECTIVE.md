# DRE-MCP — v0.3 COMPACT EVIDENCE, INFERENCE EFFICIENCY AND ENGINEERING MATURITY DIRECTIVE

Persisted verbatim on 2026-12-06 from the repository owner's handoff. It supplements, and does
not replace, MASTER_SPECIFICATION, DAY_ONE_DIRECTIVE and README_GOVERNANCE. Requirements it
introduces are traced in `traceability.yaml` with `src: V03/...`.

## 1. Repository-owner authorization

The repository owner has reviewed the v0.2 implementation report and independent GitHub verification.

The following actions are explicitly authorized:

- Sequential merging of PRs #2, #3, #4 and #5 after final verification.
- Implementation of a versioned, backward-compatible, opt-in compact evidence representation.
- Preservation of the complete canonical evidence packet.
- Bounded matched-objective inference benchmarking after compact-packet optimization, using existing Claude Code access only.
- Continued implementation of outstanding engineering requirements.

The following remain unauthorized:

- Selecting or applying a project license.
- Additional paid API usage.
- New paid services.
- Additional subscription charges.
- Introduction of external credentials without approval.
- Package or container publication.
- Public deployment.

All original master specifications, architectural invariants, mandatory requirements, GitHub Actions First obligations, continuous README governance and requirement traceability remain active.

This directive supplements, rather than replaces, all previous specifications.

## 2. Preserve the project's fundamental objective

DRE-MCP exists to reduce the computational burden of research on the primary intelligent model.

The objective is not merely to reduce retrieved document size or consolidate tool calls.

The objective is to improve the combined system's:

- Actual primary-model inference consumption.
- Cumulative input tokens.
- Tool invocation count.
- Inference rounds.
- End-to-end latency.
- Total computational efficiency.
- Evidence accuracy.
- Source quality.
- Citation reliability.
- Operational reliability.

Do not optimize an isolated backend metric at the expense of overall system efficiency.

The primary model remains responsible for deciding what requires research, reasoning over evidence and generating the final answer.

DRE remains a bounded, deterministic, transport-independent research coprocessor.

## 3. Sequentially merge the v0.2 PR stack

The reviewed PR heads are:

- PR #2: 96374ac
- PR #3: 10a686b
- PR #4: a7a0e0b
- PR #5: d26513d

Before merging:

1. Verify each current head against the reviewed commit.
2. Inspect any subsequent changes.
3. Confirm required checks pass.
4. Confirm no unresolved critical defects.
5. Confirm no unexpected or unauthorized changes.
6. Confirm the stack's dependency relationships.
7. Confirm the repository's supported merge strategies.

Merge in dependency order:

1. PR #2.
2. PR #3.
3. PR #4.
4. PR #5.

Use a history-preserving merge strategy where supported and appropriate.

After each merge:

- Verify the resulting main branch.
- Check the base and head of the next dependent PR.
- Retarget or synchronize it where necessary.
- Inspect the resulting diff to prevent duplicated or omitted commits.
- Revalidate applicable GitHub Actions checks.

Do not delete parent branches while dependent PRs still require them.

Do not bypass branch protection or failed required checks.

If a substantive change or unresolved conflict is discovered, stop the affected merge, document the issue and resolve it through the normal verification process.

After successful completion:

- Synchronize main.
- Record all merge commits.
- Verify post-merge CI and documentation workflows.
- Confirm the complete v0.2 implementation exists on main.
- Update README.md and engineering records.
- Establish the merged v0.2 code as the authoritative comparison baseline.

This is a development milestone, not a public release.

Do not tag, publish or deploy the software.

## 4. Establish focused v0.3 development branches

Create focused feature branches from validated main.

Suggested organization:

- feature/v03-benchmark-integrity
- feature/v03-compact-evidence
- feature/v03-ranking-calibration
- feature/v03-cpu-budget
- feature/v03-observability
- feature/v03-load-reliability

Adjust branch organization where engineering dependencies justify it.

Avoid unnecessarily large pull requests.

Keep independently reviewable changes separate.

Authorization to merge PRs #2–#5 does not authorize automatically merging newly created PRs.

Leave subsequent PRs open for owner review unless separately authorized.

## 5. Priority zero: benchmark integrity

Correct the known verification defect in which the live benchmark job can report success when SearXNG returns no usable results.

This must be addressed before relying on further benchmark evidence.

Introduce explicit benchmark outcomes:

- VALID_PASS
- VALID_TARGET_MISS
- INVALID_ENVIRONMENT
- INCOMPLETE
- EXECUTION_FAILURE

A successful workflow must not be interpreted as a valid measurement unless the required benchmark data exists.

Ensure:

- Required objectives are actually executed.
- Minimum valid sample counts are enforced.
- Empty result sets cannot silently pass.
- Provider availability is checked.
- Missing or malformed metrics are detected.
- Timeouts are classified accurately.
- Incomplete measurements are reported.
- Invalid benchmark artifacts cannot satisfy requirement verification gates.
- Performance-target failures remain distinguishable from environmental failures.

A valid benchmark that misses a performance target must not be hidden or discarded.

An invalid benchmark may preserve diagnostic artifacts, but its verification gate must fail.

Add regression tests reproducing the previously voided benchmark condition.

Reconcile the historical status of run 47600079635 without deleting evidence of the failure.

Preserve GitHub Actions as the authoritative automated benchmark environment.

## 6. Preserve and audit the v0.2 reference measurements

The previously reported Claude Code pilot establishes the following reference results:

| Metric | Conventional research | DRE |
|---|---:|---:|
| Correct answers | 9/9 | 9/9 |
| Expected primary sources cited | 8/8 | 5/8 |
| Median tool calls | 2 | 1 |
| Median inference rounds | 3 | 2 |
| Total input tokens | 122,588 | 111,789 |
| Cache-creation tokens | 38,073 | 46,451 |
| Output tokens | 4,631 | 5,033 |
| Median estimated tool-result tokens | 715 | 1,864 |
| Median response duration | 5,800 ms | 6,037 ms |
| Estimated inference cost | $0.207 | $0.243 |

These results are a small initial pilot, not a conclusive performance guarantee.

Preserve the original raw sanitized records.

Do not overwrite historical benchmark results with later measurements.

Verify the formulas used to aggregate cached, uncached and cache-creation input tokens.

Ensure provider-specific token categories are not double-counted.

Preserve the distinction between measured token counts, computed aggregate metrics and estimated costs.

The original pilot predates some v0.2 optimizations. Do not represent it as a measurement of every subsequently merged v0.2 capability.

## 7. Compact evidence architecture

Implement an optional LLM-optimized representation derived from the canonical evidence packet.

The architecture must maintain two distinct layers:

### Canonical evidence layer

The complete, authoritative evidence representation.

Preserve:

- Full provenance.
- Source URLs.
- Content hashes.
- Retrieval timestamps.
- Evidence identifiers.
- Relevance metadata.
- Extraction and compression metadata.
- Coverage information.
- Contradictions.
- Limitations.
- Budget and execution metrics.
- Schema versioning.
- Integrity verification.

### Compact evidence layer

A deterministic projection optimized for model consumption.

Its purpose is to remove avoidable structural overhead while retaining sufficient evidence for accurate reasoning and citation.

The compact representation must be derived from validated canonical evidence.

It must not introduce generative rewriting, invented facts, altered quotations or unsupported conclusions.

The compact representation is not a replacement for canonical evidence.

Do not maintain two independent research pipelines.

## 8. Compact representation contract

Create an architecture decision record defining:

- Representation format.
- Schema version.
- Configuration mechanism.
- Negotiation or selection mechanism.
- Canonical-to-compact transformation.
- Compatibility guarantees.
- Provenance mapping.
- Integrity validation.
- Budget accounting.
- Host behavior.
- Failure behavior.

Evaluate a small number of sensible formats, including:

- Compact structured JSON.
- Normalized source-reference tables.
- Shared metadata.
- Omission of explicitly defined default values.
- Stable short evidence and source identifiers.
- Concise deterministic limitation codes where intelligible.
- Alternative citation-friendly text encoding if justified.

Prefer formats that are easy for both models and conventional software to consume.

Do not choose a format solely because it uses fewer characters.

Measure actual tokenization effects.

Avoid opaque positional structures unless their semantics remain sufficiently clear and their advantages are demonstrated.

Do not silently reinterpret existing schema fields.

Preserve existing full-packet behavior by default.

Compact mode must be explicitly selectable.

Version the compact representation independently where appropriate.

Maintain the existing canonical contract for current clients.

## 9. Information preservation requirements

The compact representation must retain all information materially necessary for answering the research objective.

Mandatory preservation includes:

- Evidence text sufficient to support factual claims.
- Citation-ready source URLs.
- Stable evidence-to-source associations.
- Relevant publication or retrieval dates.
- Material numbers and units.
- Versions.
- Negations.
- Qualifications.
- Conditions and exceptions.
- Contradictory evidence.
- Snippet-only or incomplete-source warnings.
- Unresolved required facts.
- Research completion status.
- Material limitations.
- Uncertainty affecting the answer.

Do not remove security-relevant or decision-relevant qualifications merely because they increase packet size.

Operational metadata that is not needed for reasoning may remain outside the model-facing projection.

However, canonical evidence must remain available to the authorized application or audit mechanism.

Define explicitly how canonical evidence is retained and accessed.

Any canonical retention mechanism must have bounded storage, tenant isolation, access controls and an appropriate retention policy.

Do not introduce an unbounded evidence archive.

Do not expose cross-client evidence retrieval.

Do not add a second primary-model tool invocation merely to recover metadata routinely.

## 10. Single-representation delivery

The ordinary research operation must continue to use one MCP super tool:

dre_web_research

Ensure that model-facing responses contain only the selected representation.

Do not send:

- The full canonical packet plus an equivalent compact packet.
- Duplicate textual and structured representations.
- A compact representation followed by unnecessary canonical metadata.
- Redundant source passages solely for formatting purposes.

Verify actual host behavior rather than assuming that MCP serialization prevents duplicate injection.

Preserve interoperability through:

- MCP stdio.
- MCP Streamable HTTP.
- REST.
- Python SDK.
- CLI.

Where transports require different representation handling, preserve equivalent semantics and clearly document the differences.

Do not compromise transport-independent research execution.

## 11. Compact-mode resource budgets

The existing evidence-token allowance must apply to the actual selected model-facing representation.

Enforce the serialized output limit after compact transformation.

Account for:

- Evidence text.
- Source references.
- Citation URLs.
- Status.
- Limitations.
- Coverage.
- Representation-specific metadata.
- Transport-visible duplication, if applicable.

Do not report a packet as within budget merely because its evidence passages fit.

Preserve a separate hard internal resource ceiling for canonical evidence construction.

Compact output must not create permission for unlimited internal retrieval or memory consumption.

Maintain hard limits on:

- Search queries.
- Page fetches.
- Download bytes.
- Decompressed bytes.
- CPU consumption where implemented.
- Wall-clock execution.
- Memory-related workloads.
- Output size.
- Retries.
- Concurrency.

Preserve cancellation and explicit partial results.

## 12. Compact encoding acceptance criteria

Before conducting another real-model inference pilot, complete deterministic offline and CI-based validation.

Measure compact versus full representations using identical canonical evidence.

Include:

- Serialized bytes.
- Estimated token counts.
- Available actual tokenizer counts.
- Structural overhead.
- Evidence text preservation.
- Source-reference correctness.
- Citation reconstruction.
- Numeric integrity.
- Required-fact preservation.
- Contradiction preservation.
- Status and limitation preservation.
- Encoding latency.
- Decoding latency where applicable.
- CPU overhead.
- Memory overhead.

Use the following provisional engineering targets:

- At least 30% median model-facing token reduction on representative full packets.
- No loss of materially relevant evidence caused solely by representation conversion.
- No degradation of citation mapping.
- No degradation of numeric integrity.
- No change in canonical research status.
- Negligible transformation overhead relative to retrieval execution.

The 30% target is a proposed engineering target, not an existing measured result.

Report misses transparently.

Do not manufacture smaller packets by silently removing required facts or material limitations.

If a compact representation cannot satisfy correctness and compatibility requirements, retain it as experimental.

## 13. Deterministic comparison before inference

Evaluate at least the following variants without generative inference:

- A: traditional host-controlled research simulation.
- B1: existing full canonical DRE representation.
- B2: adaptive full DRE representation.
- B3: adaptive compact DRE representation.

Use equivalent objectives and captured evidence where practical.

Separate improvements caused by:

- Adaptive evidence selection.
- Representation compaction.
- Ranking changes.
- Cache changes.
- Retrieval differences.

This separation is required to identify the actual cause of performance changes.

Do not attribute every observed improvement to compact encoding.

Use GitHub Actions to execute reproducible comparisons.

Preserve historical baseline reports.

## 14. Bounded actual Claude Code pilot

The repository owner authorizes a second matched-objective inference pilot only after compact representation optimization and deterministic validation.

Authorization remains limited to existing Claude Code access and available included usage.

Do not:

- Configure separate paid API access.
- Obtain additional API keys.
- Enable paid overages.
- Increase subscription charges.
- Transfer subscription credentials into CI.
- Launch uncontrolled recursive model sessions.
- Attempt to bypass usage restrictions.

Verify that the existing authenticated environment remains within authorized usage.

Stop inference testing if additional charges cannot be ruled out or included access becomes unavailable.

Begin with three matched research objectives.

Expand only if necessary and justified.

Maximum authorization for this directive:

- Ten distinct matched objectives.
- Thirty model-driven sessions in total, including probes and failure-handling sessions.

Prefer fewer sessions when they are sufficient.

A three-condition comparison may use fewer distinct objectives to stay within this session ceiling.

Reuse the original nine-objective benchmark where appropriate, but do not automatically repeat every historical session.

## 15. Actual inference comparison design

Prioritize the following model-driven conditions:

### A — Conventional research

The primary model directly controls ordinary search and fetch tools.

### B-full — DRE full representation

The primary model invokes DRE using the current full evidence representation.

### B-compact — DRE compact representation

The primary model invokes the same DRE research pipeline using its compact representation.

The principal new comparison is B-full versus B-compact.

This isolates the effect of encoding more effectively than comparing only with historical conventional results.

Where budget permits, retain a matched conventional condition to assess the project's overall objective.

Use equivalent:

- Model.
- Model configuration.
- Prompts.
- Research objectives.
- Available sources.
- Retrieval permissions.
- Research constraints.
- Answer requirements.
- Citation requirements.
- Evaluation criteria.

Use separate clean sessions.

Randomize or alternate execution order.

Account for prompt caching and session initialization overhead.

Prefer captured-source tests for isolating representation effects.

Include limited live research only where appropriate.

Do not deliberately handicap the conventional baseline.

If the conventional model can directly fetch a known authoritative URL, preserve that legitimate capability and document the comparison difference.

## 16. Actual inference metrics

Record raw per-objective results and aggregates for:

- Answer correctness.
- Required-fact coverage.
- Grounded citations.
- Primary-source citations.
- Tool invocation count.
- Inference rounds.
- Actual uncached input tokens.
- Actual cache-creation tokens.
- Actual cache-read tokens.
- Actual output tokens.
- Reasoning tokens if exposed.
- Serialized tool-result size.
- End-to-end duration.
- DRE backend duration.
- Estimated inference cost.
- Actual billed cost only if available without additional authorization.

Classify each metric as:

- MEASURED
- COMPUTED
- ESTIMATED
- UNAVAILABLE

Do not fabricate unavailable telemetry.

Do not substitute tokenizer estimates for provider-reported consumption.

Document cache behavior and model-version differences.

Separate total input-token consumption from newly processed or differently priced input-token categories.

Do not claim real financial savings based only on an API-price estimator.

## 17. Inference optimization acceptance

Assess whether compact representation provides measurable improvements over full representation.

The preferred outcome is:

- Equal answer correctness.
- Equal or better citation quality.
- Fewer model-facing evidence tokens.
- Lower cache-creation input.
- Lower cumulative primary-model input.
- No increase in tool calls.
- No increase in inference rounds.
- Lower or comparable end-to-end latency.
- Lower estimated cost.

These are evaluation objectives, not guaranteed outcomes.

Do not declare success solely because compact packets are smaller.

A compact representation that reduces tokens but causes more follow-up calls, weaker answers or poorer citations may not improve the combined system.

Report negative results.

Keep the compact representation opt-in unless and until a separate decision authorizes a default change.

Do not make statistically conclusive claims from the bounded pilot.

## 18. Primary-source discovery and ranking calibration

Continue REQ-RANK-005.

The previous pilot revealed a primary-source citation deficiency:

- Conventional research: 8 of 8.
- DRE: 5 of 8.

The current subject-domain heuristic has not demonstrated a measurable live advantage.

Do not increase its weight without supporting evidence.

Investigate:

- Primary-source discovery.
- Authoritative documentation identification.
- Standards-body recognition.
- Official organizational sources.
- Original publications.
- Canonical source relationships.
- Source lineage.
- Search-result diversity.
- Exact fact relevance.
- Cross-source corroboration.

Separate candidate discovery quality from ranking quality.

A ranking algorithm cannot select an authoritative source that was never retrieved.

Construct larger labelled evaluation datasets containing:

- Simple factual objectives.
- Technical documentation.
- Standards.
- Version-specific questions.
- Numerical questions.
- Multi-source comparisons.
- Conflicting evidence.
- Unanswerable questions.
- Current and historical information.
- Primary and secondary source alternatives.

Use distinct calibration and held-out sets.

Prevent benchmark-specific hardcoding.

Evaluate ranking improvements against both recall and source quality.

Reconcile the reported primary-source comparison discrepancy:

- KNOWN_LIMITATIONS.md reported 1/6 versus 2/6 for an earlier comparison.
- The completion report reported 2/6 versus 2/6.

Identify the corresponding runs and document both if they represent separate measurements.

## 19. Evaluate source hints without silently changing the contract

Investigate whether an optional source-hint mechanism could allow a primary model to provide known authoritative URLs or domains within the existing single research invocation.

This could address the legitimate advantage of conventional agents that directly fetch familiar official sources.

For this directive:

- Analyze the design.
- Evaluate it through internal experiments or benchmark-only adapters.
- Document security implications.
- Prepare a proposed architecture decision.

Do not introduce a new public source-hint contract field without separate owner authorization.

Any eventual source-hint mechanism must be subject to the existing SSRF, redirect, DNS, fetch-budget, source-validation and provenance controls.

A hint must not be treated as proof of authority.

## 20. Strengthen evaluation quality

Investigate the observed fixture numeric_recall reduction from 1.0 to 0.9.

Do not remove inconvenient benchmark cases.

Distinguish:

- Objective-relevant numerical recall.
- Irrelevant numerical retention.
- Numeric integrity.
- Completeness of required facts.

Preserve the historical metric and its results.

If an improved metric is necessary, introduce it as a separately versioned evaluation definition.

Use regression examples where numerical values, units, dates, versions or qualifiers are essential.

Evaluate coverage failures where irrelevant mentions incorrectly resolve required facts.

Do not optimize purely against expected-substring matching.

Strengthen evaluation of:

- Claim-to-evidence support.
- Citation correctness.
- Material contradictions.
- Required-fact completeness.
- Appropriate abstention.
- Incorrect COMPLETE status.

## 21. Implement CPU-time budgeting

Prioritize mandatory requirement BUD-004.

Inspect CPU-intensive stages, particularly:

- Document parsing.
- Extraction.
- Ranking.
- Deduplication.
- Compression.
- Evidence serialization.
- Integrity validation.

Implement a bounded resource-control strategy appropriate to the runtime.

Account for the distinction between:

- Wall-clock deadlines.
- Cooperative cancellation.
- Thread cancellation limitations.
- Process CPU consumption.
- Per-request accounting.
- Cross-request resource isolation.

Do not claim a hard CPU limit if the implementation only measures elapsed wall time.

Where worker-process isolation is necessary for enforceable resource termination, evaluate its startup, memory and portability costs.

Preserve deterministic behavior and cross-platform support.

Add pathological-input and concurrency regression tests.

Verify that CPU-intensive work cannot continue indefinitely after the caller's cancellation or deadline.

Clearly document any limits that remain cooperative rather than hard-enforced.

## 22. Load testing and reliability

Progress TST-007 using controlled GitHub Actions workloads.

Evaluate:

- Concurrent research requests.
- Multiple authenticated clients.
- Cache isolation.
- Single-flight behavior.
- Global concurrency caps.
- Per-client concurrency caps.
- Rate-limit enforcement.
- Quota enforcement.
- Deadline propagation.
- Cancellation cleanup.
- Memory growth.
- Per-domain state growth.
- Provider failures.
- Database contention.
- Worker saturation.
- Graceful shutdown.

Use bounded workloads suitable for GitHub-hosted runners.

Do not conduct unrestricted stress tests against public search services or unrelated websites.

Prefer fixture-backed or privately controlled services for substantial load testing.

Report throughput, latency distributions, error rates, CPU and memory.

Do not infer production capacity from small CI workloads.

## 23. OpenTelemetry and observability

Progress TEL-001.

Introduce optional, lightweight telemetry where appropriate.

Prefer useful operational measurements:

- Request duration.
- Search duration.
- Fetch duration.
- Extraction duration.
- Ranking duration.
- Encoding duration.
- Cache hits and misses.
- Budget exhaustion.
- Cancellation.
- Provider errors.
- Response status.
- Evidence size.
- Concurrency.
- Resource consumption.

Avoid high-cardinality identifiers in metric labels.

Do not export:

- Authentication tokens.
- Subscription credentials.
- Raw objectives.
- Full evidence passages.
- Sensitive URLs or query parameters without appropriate safeguards.
- Unnecessary user-identifying information.

Keep telemetry optional.

Do not require an external paid monitoring service.

Test using local or CI-controlled collectors.

Document the operational overhead.

## 24. Security and repository integrity

Preserve all existing security fixes.

Continue progressing outstanding mandatory security requirements.

Review:

- Tenant isolation.
- Cache boundaries.
- Compact-to-canonical evidence access.
- Authentication.
- Authorization.
- Rate limits.
- Global resource limits.
- Restart behavior.
- Audit-log privacy.
- Audit retention.
- Denial-of-service resistance.
- Resource cleanup.
- Token entropy requirements.

Unexpected worktree changes must be investigated before incorporation.

If another process or unidentified contributor modifies files:

- Inspect the exact diff.
- Establish attribution where possible.
- Verify authorization.
- Preserve provenance.
- Do not silently commit unexplained modifications.
- Do not overwrite or discard unrelated user work.

Document unresolved ownership or provenance questions.

The server must not be exposed publicly.

Existing static-token access controls must not be described as production-grade multi-tenant security.

## 25. Remaining mandatory extraction requirements

Continue planning and implementing EXT-006 in accordance with the authoritative specification.

Prioritize secure, bounded document extraction.

Evaluate PDF and Office document extraction for:

- Dependency footprint.
- Parser isolation.
- File-size limits.
- Decompression limits.
- Malformed inputs.
- Archive bombs.
- CPU limits.
- Memory consumption.
- Timeouts.
- Citation provenance.
- Page or section attribution.

Do not execute document macros, embedded scripts or external relationships.

Do not enable unrestricted browser rendering.

Address applicable SEC-005 requirements before enabling browser access to untrusted live content.

Maintain static extraction as the lightweight baseline.

## 26. Optional auxiliary-model policy

Continue keeping Crawl4AI, semantic rankers, embedding models and LLMLingua disabled by default.

The current engineering evidence indicates that representation overhead and source discovery require attention before additional model-based compression.

Do not introduce an auxiliary model merely because it is available or appears sophisticated.

Admission requires demonstrated net improvement in:

- Combined inference efficiency.
- Evidence quality.
- Resource consumption.
- Latency.
- Reliability.
- Security.

Preserve independent optional dependency installation.

Do not force GPU requirements into the baseline.

Baseline C remains deferred until an optional capability has a justified implementation and evaluation plan.

## 27. GitHub Actions First

Continue prioritizing GitHub Actions for:

- Builds.
- Packaging.
- Rendering.
- Unit tests.
- Integration tests.
- MCP compliance.
- Regression tests.
- Security scanning.
- Compatibility tests.
- Document extraction validation.
- Load tests.
- Deterministic benchmarks.
- Documentation verification.

Local execution is permitted for lightweight diagnostics and the explicitly authorized bounded Claude Code pilot.

Do not move substantial automated workloads into local execution merely for convenience.

Do not configure paid inference credentials in CI.

Where model-driven results cannot be reproduced in CI without credentials, retain sanitized records and reproducible instructions.

Correct benchmark-validity gates before treating new benchmark workflow success as verification.

## 28. Continuous documentation and traceability

Update README.md alongside implementation.

Document:

- Merged v0.2 baseline.
- v0.3 development status.
- Canonical and compact representation architecture.
- Representation selection.
- Backward compatibility.
- Actual token measurements.
- Simulated benchmark results.
- Measured inference results.
- Cost-estimate limitations.
- Citation performance.
- Benchmark validity.
- CPU budgeting.
- Load-testing results.
- Security posture.
- Known limitations.
- Licensing status.

Maintain:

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
- Benchmark reports
- Changelog

Preserve historical measurements.

Do not rewrite previous results to make current results appear more favorable.

Continue maintaining identical applicable repository-governance instructions in CLAUDE.md and AGENTS.md.

Distinguish mandatory and optional requirement counts.

Do not report a capability as VERIFIED solely because its implementation exists.

## 29. Licensing and release restrictions

The repository owner continues to defer licensing.

Do not select or add a project license.

Preserve the existing dependency-license assessment.

Keep licensing-dependent release requirements BLOCKED.

Do not publish packages.

Do not publish container images.

Do not create public software releases.

Do not deploy services publicly.

Do not interpret authorization to merge development PRs as authorization to distribute or deploy the project.

## 30. Required completion report

Provide a completion report containing:

1. Sequential merge confirmation for PRs #2–#5.
2. Resulting main branch commits.
3. Post-merge GitHub Actions results.
4. New feature branches and pull requests.
5. Benchmark-integrity corrections and regression evidence.
6. Compact representation architecture and schema decisions.
7. Backward-compatibility verification.
8. Canonical evidence preservation and access design.
9. Measured compact-versus-full packet reduction.
10. Evidence and citation preservation results.
11. Actual Claude Code sessions executed.
12. Confirmation of inference authorization compliance.
13. Raw and aggregate inference measurements.
14. Conventional, full-DRE and compact-DRE comparison.
15. Cache behavior and cost-estimate interpretation.
16. Primary-source ranking and recall results.
17. CPU-budget implementation and enforcement limitations.
18. Load-testing and reliability results.
19. Telemetry implementation.
20. Security findings.
21. Mandatory and optional requirement verification counts.
22. All relevant GitHub Actions run references.
23. Remaining limitations, defects, deviations and blockers.
24. Any unexpected repository modifications and their resolution.
25. Confirmation of no additional paid API usage, licensing, publication or deployment.
26. Recommended next engineering priorities.

Clearly distinguish completed work from partial work.

Do not mark unavailable measurements as successful.

Do not hide regressions, missed targets or invalid benchmark runs.

## 31. Execution order

Proceed in this order, adjusting only when documented engineering dependencies require it:

1. Verify and sequentially merge the existing authorized PR stack.
2. Establish validated v0.2 main.
3. Correct benchmark-validity enforcement.
4. Design and implement compact evidence representation.
5. Verify backward compatibility and canonical evidence preservation.
6. Run deterministic full-versus-compact benchmarks.
7. Conduct the bounded actual Claude Code inference pilot.
8. Analyze real-model results.
9. Continue ranking calibration and source-quality improvements.
10. Implement CPU-time budgeting.
11. Progress load testing and telemetry.
12. Continue mandatory extraction and security requirements.
13. Update all engineering records.
14. Submit focused PRs for owner review.

Do not stop after producing another conceptual plan.

If a task is blocked, document the blocker and continue independent authorized work.

Do not introduce unnecessary dependencies or complexity.

Measure first. Optimize second. Add complexity only when justified.

Begin execution now.
