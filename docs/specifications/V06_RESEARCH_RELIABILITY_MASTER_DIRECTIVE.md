# SUPER DRE-MCP — V0.6 OPERATIONAL EVALUATION AND RESEARCH RELIABILITY MASTER DIRECTIVE

## 1. Authority and mission

Act as Super DRE-MCP's principal research reliability, evaluation, implementation, security and CI engineer.

The repository owner authorizes a new, bounded development phase:

**v0.6 — Operational Evaluation and Research Reliability.**

The purpose is to establish, through reproducible evidence, whether Super delivers reliable and measurable improvements in research quality, primary LLM efficiency, tool interaction, inference rounds, latency and total operating cost.

Preserve Super's fundamental architecture as an independent, provider-neutral, deterministic research coprocessor.

The primary LLM decides whether to research, defines the objective, interprets evidence and produces the final answer.

Super performs deterministic research execution, retrieval, evidence processing, coverage assessment, resource accounting and provenance.

This directive does not authorize a general feature-expansion phase.

Save this directive verbatim as:

`docs/specifications/V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md`

Update CLAUDE.md and AGENTS.md to reference it as the current phase directive. Keep those files identical.

Preserve all previous directives and engineering records.

## 2. Specification authority and permanent invariants

Before implementation, read the existing authoritative specifications completely:

- MASTER_SPECIFICATION.md
- DAY_ONE_DIRECTIVE.md
- README_GOVERNANCE.md
- V05_RC_FINAL_CLOSURE_REPORT.md
- KNOWN_LIMITATIONS.md
- IMPLEMENTATION_STATUS.md
- DEVIATIONS.md
- Current requirement traceability
- Applicable ADRs and historical benchmark records

Preserve INV-001–020 and DOC-001–010.

The original master specification remains authoritative for architecture, interfaces, security, requirements and governance.

This v0.6 directive supersedes the previous engineering freeze only for the explicitly authorized v0.6 activities.

It does not supersede previous prohibitions on paid inference, spending, account changes, licensing, publication, deployment or unauthorized merging.

Material changes to security, public contracts, permanent invariants or authoritative requirements require separate owner authorization.

No silent requirement substitution, retrospective acceptance-threshold manipulation or fabricated evidence.

## 3. Accepted v0.5-RC baseline

The frozen baseline is:

Repository: `dlroqa/Super`

Commit:

`b820fc0d8a5c40f107bd62f2ec4136d7e032d3f2`

Preserve this exact revision as the primary comparison reference.

Historical verification:

- Final CI: 48548915081 — passed.
- Final documentation: 48548915280 — passed.
- Release validation: 48540038921 — passed.
- Release-validation commit: 3b68b1b.
- Final documentation integration: PR #48.

Mandatory requirement classifications:

- 127 VERIFIED.
- SEC-005 CONDITIONALLY_SATISFIED.
- BUD-004 and GOV-008 IN_PROGRESS.
- GOV-007 BLOCKED.

Optional requirements:

- Seven NOT_STARTED.
- One IN_PROGRESS.

The mechanical technical-readiness READY result is not public production readiness, v1.0 certification or release authorization.

Preserve all historical evidence and unfavorable findings.

## 4. Scope of v0.6

Authorized scope:

1. Reproducible baseline preservation.
2. Fair operational benchmark design.
3. Deterministic evaluation and separately authorized actual inference.
4. Investigation of completion-policy reliability.
5. Investigation of real-world evidence-quality weaknesses.
6. Targeted corrections justified by measured evidence.
7. Comparative verification and final acceptance.

Out of scope without further authorization:

- Browser rendering implementation.
- Auxiliary generative models inside the research pipeline.
- New embedding or neural compression capabilities.
- GPU dependencies.
- Broad distributed-architecture expansion.
- New public interfaces or tool contracts.
- General resource-enforcement redesign.
- Public deployment.
- Commercialization or monetization features.
- Licensing and publishing.

Do not introduce speculative capabilities to increase requirement counts.

## 5. Mandatory execution sequence

Execute these phases in order:

- Phase 6A — Baseline preservation.
- Phase 6B — Benchmark design.
- Phase 6C — Operational evaluation.
- Phase 6D — Completion reliability.
- Phase 6E — Targeted improvements.
- Phase 6F — Acceptance.

Complete each phase's exit gate before proceeding.

Do not perform implementation corrections during Phases 6A, 6B or 6C.

Benchmark infrastructure and evaluation tooling may be created where necessary, but must not alter baseline research behavior.

Separate owner authorization is required:

- To approve the frozen benchmark design and numerical acceptance thresholds before Phase 6C.
- To execute any actual primary-model inference benchmark.
- To begin Phase 6E corrective implementation after the measured findings and proposals are reviewed.
- To merge implementation PRs.
- To accept the final v0.6 milestone.

If a gate is blocked, report the blocker and stop at that gate unless the owner explicitly authorizes a documented alternative.

---

# PHASE 6A — BASELINE PRESERVATION

## 6. Freeze and reproduce v0.5-RC

Establish a reproducible baseline at `b820fc0`.

Use an isolated checkout or equivalent immutable commit reference.

Do not create a public release tag.

Record:

- Exact Git commit and tree.
- Dependency lockfile fingerprint.
- Python and operating-system versions.
- Runner CPU and memory.
- Configuration and profile fingerprints.
- Pipeline and evidence schema versions.
- Provider configurations and fixture versions.
- Cache state.
- Dataset manifests and hashes.
- Benchmark harness versions.
- Random seeds and ordering policies.
- Existing CI and benchmark evidence.

Distinguish execution-affecting configuration from documentation-only metadata.

Resolve discrepancies between historical reports and current reproducible results transparently.

Do not overwrite historical results.

## 7. Baseline evaluation inventory

Preserve the existing 850 unique scored end-to-end cases.

Historical generated-suite results at v0.5-RC:

- 784 scored generated cases.
- 772 VALID_PASS.
- 12 VALID_TARGET_MISS.
- Fact recall: 0.973.
- One incorrect COMPLETE.
- Zero execution failures.
- Appropriate abstention: 116/116.

Generated partitions:

- Calibration: 195 cases.
- Frozen validation: 589 cases.
- Validation recall: 0.975.
- Validation valid passes / misses: 581 / 8.

The other 66 existing scored cases remain separately identifiable.

Do not represent 772/784 as the pass rate of all 850 cases.

Historical real-world results:

- realworld_v1 quick recall: 0.621.
- realworld_v1 standard recall: 0.672.
- realworld_v1 incorrect COMPLETE: zero per mode.
- realworld_v2 recall: 0.714.
- realworld_v2 incorrect COMPLETE: two per mode.

Preserve historical actual-inference Claude and Fireworks pilots, with all methodological limitations.

## 8. Baseline reproducibility checks

Use GitHub Actions First to establish:

- Existing regression-suite validity.
- Existing deterministic evaluation validity.
- Canonical and compact representation integrity.
- Existing configuration behavior.
- Existing resource and security verification.
- Deterministic replay reproducibility.

Compare stable semantic outputs separately from nondeterministic telemetry such as elapsed time, timestamps and request identifiers.

Do not normalize away meaningful differences in ranking, facts, coverage, status, provenance or evidence selection.

Preserve REG-011 as a known unresolved determinism defect unless subsequent authorized investigation produces contrary evidence.

Produce:

`docs/specifications/V06_BASELINE_REPORT.md`

### Phase 6A exit gate

- Exact baseline and environment recorded.
- Existing benchmark inventory preserved.
- Applicable baseline checks completed.
- Historical and reproduced results distinguished.
- Any unresolved reproducibility issue documented.
- No research-engine implementation changes.

Proceed to Phase 6B only after this gate is satisfied.

---

# PHASE 6B — BENCHMARK DESIGN

## 9. Comparative benchmark configurations

Preserve original master specification baseline terminology.

### Baseline A — Conventional host-controlled research

The primary LLM performs conventional search, source selection, retrieval and research orchestration.

Allow realistic parallel tool use and efficient conventional behavior.

Do not deliberately construct an inefficient conventional baseline.

### Baseline A-opt — Optimized conventional research

A supplementary comparison in which the conventional host has efficient batching, equivalent source opportunities and an appropriate evidence allowance.

A-opt is not original Baseline C.

### Baseline B — Super canonical evidence

The primary LLM uses Super's consolidated research tool with canonical evidence packets.

### Baseline Bc — Super compact evidence

The same primary model uses Super with the existing compact representation.

Keep B and Bc distinct so the effect of deterministic research offloading can be separated from representation compression.

### Baseline C — Original hybrid auxiliary-model baseline

The original master specification defines C as a hybrid using auxiliary models.

Preserve this definition.

Baseline C remains conditional and NOT RUN unless separately authorized.

Do not install or activate auxiliary models merely to complete this comparison.

## 10. Fair experimental conditions

For each compared configuration, hold constant where applicable:

- Exact primary model and model version.
- Model reasoning settings.
- System instructions and answer requirements.
- Research objective.
- Access to source opportunities.
- Relevant provider configuration.
- Maximum query and fetch opportunities.
- Context and output constraints.
- Deadlines.
- Cache treatment.
- Evaluation rubric.
- Permitted follow-up behavior.

Use equivalent tool functionality rather than identical tool syntax.

Do not give one arm privileged source URLs, reference answers or source hints unavailable to another arm.

Do not force conventional research to use unnecessary sequential calls.

Do not count internal deterministic backend operations as primary LLM tool calls.

Record host tool calls, upstream search requests and metasearch fan-out separately.

Where equivalent source access is impossible, disclose the mismatch and report the comparison separately.

Report both:

1. Matched-resource comparisons.
2. Quality-matched comparisons within a predefined budget grid.

Do not adapt comparison budgets after inspecting held-out outcomes.

## 11. Benchmark workload design

Construct a new representative research corpus independent of development calibration.

Proposed minimum:

- 120 new calibration objectives.
- 120 new independent validation objectives.
- At least 80 of the validation objectives grounded in lawful real-world sources.
- A separate controlled adversarial and failure-mode supplement.

Include:

- Simple factual research.
- Numerical and unit-sensitive facts.
- Dates, versions and freshness.
- Multi-source synthesis.
- Technical documentation.
- Comparisons.
- Contradictory claims.
- Unanswerable objectives.
- Legitimate exploratory research.
- Non-research objectives.
- Long documents.
- Primary-source preference.
- Budget exhaustion and partial retrieval.

Within the new validation set, include at least:

- 30 legitimate exploratory or open-ended research objectives.
- 30 unanswerable or non-research objectives.
- 20 closely related but wrong-entity, wrong-version or wrong-subject evidence scenarios.

Categories may overlap, but objective identities and category membership must be recorded.

Prevent artificial inflation of coverage through trivial wording variations or duplicated source families.

Track semantic scenario families, source families and difficulty levels.

Split by underlying objective and source family, not merely by random query rows.

If the proposed corpus size is infeasible within lawful acquisition and resource constraints, report the blocker and obtain owner approval for a revised design before evaluation.

Do not silently reduce the corpus.

## 12. Lawful corpus acquisition

Use public-domain, appropriately licensed or otherwise lawfully usable material.

Record:

- Source URL and acquisition timestamp.
- License or permitted-use basis.
- Retrieval method.
- Source content hash.
- Provenance and attribution.
- Relevant publication date.
- Snapshot or replay identifier.
- Reference-answer evidence.

Respect robots policies, service terms, rate limits and copyright restrictions.

Do not circumvent blocked access or anti-bot mechanisms.

Distinguish lawfully retained snapshots from live-only references.

Write objective definitions and answer requirements before inspecting candidate engine outputs.

Where possible, write research objectives before acquiring their evidence corpus.

Reference answers must be grounded in authoritative evidence rather than generated from unsupported model assumptions.

## 13. Validation independence

Preserve historical validation outputs.

The remaining incorrect COMPLETE cases in the old generated validation and realworld_v2 datasets are authorized for investigation only during Phase 6D.

Before investigating them:

- Preserve the original dataset and results.
- Record that those cases will become development evidence.
- Establish the new independent validation corpus.
- Freeze its labels, rubric, manifests and partitioning.

Any historical validation case inspected during development becomes a regression case.

Do not continue describing it as untouched validation.

Do not expose new held-out reference answers to the inference arms.

Do not use held-out failures for parameter tuning.

After implementation is frozen, execute one final independent aggregate validation comparison.

Any subsequent material implementation change invalidates that candidate's final acceptance run and requires a newly authorized validation procedure.

## 14. Evaluation methodology

Maintain separate deterministic and actual-inference evaluation layers.

### Deterministic layer

Measure:

- Evidence fact recall.
- Required-fact resolution.
- Unsupported completion.
- Incorrect incomplete outcomes.
- Appropriate abstention.
- Citation resolution and provenance.
- Numeric and qualifier preservation.
- Contradiction retention.
- Primary-source inclusion.
- Retrieval and extraction failure.
- Canonical and compact compatibility.
- Deterministic reproducibility.

### Actual-inference layer

Measure the primary LLM's final answer independently of whether Super reports COMPLETE.

Assess:

- Answer correctness.
- Answer completeness.
- Unsupported claims.
- Citation support.
- Contradiction treatment.
- Appropriate abstention.
- Whether the host stops research prematurely.
- Whether the host performs unnecessary follow-up research.

Use deterministic reference matching where reliable.

For qualitative or ambiguous cases, use a documented owner-approved assessment rubric and blinded human review where feasible.

Do not introduce a paid model judge without separate authorization.

Do not equate a successful tool call or COMPLETE status with answer correctness.

## 15. Operational metrics

Record per objective, configuration and model:

### Inference

- Number of primary model requests.
- Number of inference rounds.
- Input tokens.
- Cached input tokens.
- Cache-creation tokens where applicable.
- Output tokens.
- Reasoning tokens where available.
- Total provider-reported usage.
- Evidence packet token estimates and actual tokenizer counts where available.

Avoid double-counting reasoning tokens when included in output usage.

### Research execution

- Host tool calls.
- Research queries.
- Upstream provider requests.
- Page fetches.
- Cache hits and misses.
- Documents extracted.
- Evidence sources selected.
- Evidence bytes.
- Research status and limitations.

### Performance and resources

- End-to-end elapsed time.
- Model inference latency.
- Backend latency.
- P50 and P95 latency.
- Service CPU.
- Worker CPU.
- Total measured CPU.
- Supervisor and IPC overhead.
- Peak process or process-group memory.
- Concurrency effects.
- Cancellation behavior.

### Cost

- Provider-reported token usage.
- Applicable input, cached-input and output rates.
- Calculated inference cost.
- Independently attributable billed cost, when available.
- Search or retrieval provider costs.
- Measured infrastructure resource consumption.
- Total attributable operating cost, where supported.

If infrastructure costs cannot be attributed, report them as unknown.

Never treat unknown costs as zero.

## 16. Experimental controls and statistical reporting

Use paired objectives across configurations.

Counterbalance execution order to reduce cache, time and provider effects.

Separate cold-cache and warm-cache experiments.

For inference experiments, record model stochasticity and repeat selected objectives only within separately authorized cost and request limits.

Report:

- Sample sizes.
- Absolute values and relative changes.
- Paired differences.
- Mean, median and P95 where appropriate.
- Uncertainty intervals.
- Results by workload category and difficulty.
- Failure and missing-data counts.

For uncertainty intervals, use a preregistered paired method that accounts for related source or scenario families.

Do not treat many variants of one scenario as fully independent observations.

If the sample is too small for a defensible general conclusion, label the result exploratory or inconclusive.

Report both matched successful executions and all-attempt outcomes.

Do not exclude failed research or inference attempts simply to improve comparative metrics.

## 17. Proposed numerical acceptance criteria

The following thresholds are proposed v0.6 engineering gates.

Obtain owner approval before freezing them.

### Mandatory integrity gates

- Zero execution failures on the existing deterministic regression evaluation.
- No newly introduced false COMPLETE on existing evaluated regression cases.
- All three previously deferred incorrect COMPLETE mechanisms addressed on their converted regression cases, or explicitly documented as unresolved blockers.
- Zero observed incorrect COMPLETE on the new independent validation set.
- Citation resolution: 100% for emitted references.
- Critical numeric, date, unit, version and qualifier preservation: 100% on applicable integrity fixtures.
- No context-budget violations.
- No tested private-network access, cross-tenant leakage or unauthorized execution.
- No regression in security, cancellation or existing resource-limit tests.

Zero observed failures is a finite test result, not proof that failures are impossible.

### Research-quality targets

- Generated-suite fact recall: at least the accepted 0.973 baseline.
- Generated-suite valid passes: no fewer than the accepted 772/784, using comparable historical grading.
- New independent real-world validation recall: at least 5 percentage points better than the frozen v0.5-RC baseline, unless that baseline already exceeds 95%, in which case no degradation is acceptable.
- Historical realworld_v1 and realworld_v2 aggregate recall: no decrease.
- Appropriate abstention: at least 95% on the new applicable validation cases.
- Incorrect incomplete rate: no increase greater than 5 percentage points versus baseline on independently answerable and exploratory objectives.
- Contradiction preservation: no regression.
- Primary-source inclusion: no regression.

Use identical budgets for the primary matched-resource comparison.

Report both category-level and overall results.

Do not conceal a serious category regression behind an improved overall mean.

### Proposed actual-inference quality gates

- Final-answer correctness no more than 5 percentage points below the strongest applicable conventional comparison.
- Unsupported-claim rate no worse than the applicable conventional comparison.
- Citation-support rate: at least 98% under the frozen assessment rubric.
- Appropriate abstention and contradiction treatment: no material regression.

Report uncertainty intervals around non-inferiority differences.

A result whose uncertainty is too wide to support the margin is inconclusive, even if the observed point estimate passes.

### Proposed actual-inference efficiency targets

Compare B and Bc with both A and A-opt where executable.

For the preferred Super configuration:

- Input-token reduction: at least 30%.
- Total inference-token reduction: at least 15%.
- Median host tool-call reduction: at least 50%.
- Median inference-round reduction: at least 25%.
- Calculated attributable operating-cost reduction: at least 10%.
- End-to-end median latency: no increase.
- End-to-end P95 latency: no increase greater than 10%.

A measured increase in output or reasoning tokens must be included in total usage and cost.

Preserve the original master specification's 60% input-reduction target as an outstanding architectural objective. The proposed 30% v0.6 intermediate threshold does not replace or satisfy that original target.

### Backend performance guardrails

- Warm backend P95: below 500 ms on the existing controlled warm fixture workload.
- Standard-mode P95: below 15 seconds on applicable controlled workloads.
- Candidate P95 backend latency: no increase greater than 10% versus baseline under equivalent conditions.
- Total measured CPU and comparable peak memory: no increase greater than 10% without owner-approved quality trade-off.

Do not claim hard whole-request CPU or memory guarantees based on these performance measurements.

### Acceptance interpretation

Mandatory safety, integrity and governance failures block acceptance of an affected candidate.

Quality or efficiency target misses must be reported and may support an owner-approved limited milestone, but must not be represented as achieved.

If actual inference remains unauthorized or statistically inconclusive, the corresponding operational targets remain NOT RUN or INCONCLUSIVE.

Do not certify operational efficiency based solely on deterministic estimates.

## 18. Freeze the benchmark design

Produce:

`docs/specifications/V06_BENCHMARK_PROTOCOL.md`

Include:

- Dataset and partition manifests.
- Comparison-arm definitions.
- Reference-answer rubric.
- Metrics and denominators.
- Resource and cache controls.
- Statistical methods.
- Acceptance thresholds.
- Proposed inference session and request counts.
- Maximum possible inference cost.
- Known measurement limitations.

### Phase 6B exit gate

Obtain explicit owner approval of the methodology, proposed sample sizes, acceptance thresholds and inference plan.

No actual inference is authorized by completing this phase.

---

# PHASE 6C — OPERATIONAL EVALUATION

## 19. Establish actual operational performance

Evaluate the frozen v0.5-RC engine using the approved protocol.

Do not implement performance corrections before measuring the baseline.

Perform deterministic replay and comparative fixture experiments in GitHub Actions.

Conduct separately approved actual-inference experiments only under the authorization rules in this directive.

Use actual MCP, REST or SDK integration where applicable, rather than merely simulating primary LLM responses.

Verify that the host receives one intended model-visible evidence representation.

Do not unintentionally inject both canonical text and structured evidence into model context.

Record actual host behavior, including:

- Tool discovery.
- Research invocation.
- Evidence interpretation.
- Follow-up requests.
- Answer generation.
- Status-driven termination.

## 20. Interpret historical inference evidence

Historical Claude and Fireworks pilots are supporting evidence, not substitutes for the v0.6 operational evaluation.

Preserve their original data and limitations.

In particular, the historical Fireworks A8 versus Bc comparison found:

- Approximately 35.5% lower input usage.
- Approximately 26.7% higher output usage.
- Median inference requests reduced from 4 to 2.
- Calculated cost approximately 1.3% higher.

These results do not establish consistent operating-cost savings.

Investigate whether:

- Evidence representation affects reasoning verbosity.
- Host instructions influence follow-up behavior.
- Compact evidence improves input efficiency at the expense of reasoning output.
- Retrieval insufficiency causes repeated research.
- Additional backend processing produces net operational benefit.

Do not infer cost savings from input-token reduction alone.

## 21. Operational evaluation report

Produce:

`docs/specifications/V06_OPERATIONAL_BASELINE_REPORT.md`

Include:

- Actual and estimated measurements clearly separated.
- Comparative results for every executable arm.
- Answer-quality findings.
- Tool and inference efficiency.
- Cost findings.
- Backend resource measurements.
- Category-specific weaknesses.
- Measurement uncertainty.
- Proposed investigation priorities.

### Phase 6C exit gate

The approved operational baseline evaluation is complete.

If actual inference remains blocked, report the exact blocker.

Do not silently skip Phase 6C.

Obtain explicit owner approval to continue to Phase 6D with a deterministic-only evaluation if actual inference cannot be performed.

---

# PHASE 6D — COMPLETION RELIABILITY

## 22. High-priority technical debt

Completion-policy reliability is the primary engineering investigation.

Investigate the remaining historical incorrect COMPLETE cases:

- One in eval850 generated validation.
- Two in realworld_v2.

These cases were deliberately left uninspected during v0.5-RC.

After preserving their historical records and freezing the new independent validation corpus, the owner authorizes their inspection for root-cause analysis.

Convert inspected cases into permanent regression cases.

Do not tune against the new held-out validation set.

## 23. Investigate underlying failure mechanisms

For each incorrect COMPLETE case, identify the first failure in:

1. Research applicability.
2. Objective interpretation.
3. Query planning.
4. Source discovery.
5. Source ranking and selection.
6. Retrieval.
7. Extraction.
8. Passage selection.
9. Required-fact resolution.
10. Contradiction handling.
11. Evidence packing.
12. Coverage assessment.
13. Completion classification.

Distinguish missing evidence from incorrect interpretation of retrieved evidence.

Determine whether each failure is:

- A specific regression.
- A systemic completion-policy weakness.
- An extraction or retrieval limitation.
- A scoring or labeling ambiguity.
- An inherently undecidable objective under available evidence.

Do not assume all incorrect COMPLETE cases share one cause.

## 24. Completion-policy design principles

Preserve INV-012:

Completion requires verifiable evidence.

Maintain INV-018:

Explicit failures and incomplete research.

Investigate weaknesses in REG-049's lexical source-relevance heuristic.

The current heuristic improves source-count completion but cannot establish semantic sufficiency.

A suitable corrective proposal should distinguish:

- Relevant evidence from irrelevant retrieved content.
- Topic similarity from actual factual support.
- Wrong-entity and wrong-version evidence.
- Required-fact coverage from source quantity.
- Contradiction preservation from unsupported resolution.
- Research applicability from successful retrieval.
- Useful exploratory evidence from claims of exhaustive completion.

Preserve legitimate exploratory research.

Do not make the engine indiscriminately return PARTIAL simply to eliminate false COMPLETE outcomes.

Retain useful evidence even when sufficiency cannot be established.

Do not introduce an auxiliary generative judge.

Prefer existing deterministic mechanisms, bounded lexical and structural checks, explicit required facts, protected entities and conservative coverage rules.

Any proposed semantic mechanism must be assessed for CPU, latency, dependency, complexity and security costs.

## 25. Real-world recall investigation

Investigate the gap between generated and real-world evidence recall.

Use the existing corrected attribution diagnostic and appropriate targeted evaluation instrumentation.

Separate first-loss causes:

- Discovery.
- Ranking.
- Download.
- Parsing.
- Extraction.
- Passage selection.
- Deduplication.
- Evidence sizing.
- Coverage interpretation.

Record the proportion of losses attributable to each observed mechanism.

Identify corrective opportunities only where a reproducible failure mechanism exists.

Avoid broad ranking-weight searches or parameter sweeps driven by the held-out evaluation.

## 26. Other deferred technical debt

Preserve and assess:

### REG-011 — Determinism mismatch

Investigate whether reproducibility failures materially affect the v0.6 benchmark protocol.

Do not normalize away meaningful output differences.

### REG-048 — OOM attribution

Preserve the documented intermittent startup failure attribution.

A narrow correction may be proposed only if justified by operational evidence and separately approved for Phase 6E.

### macOS cancellation-counter failure

Preserve the original failed run and successful controlled retry.

Investigate the distinction between cancellation behavior and telemetry accounting if authorized.

Do not weaken cancellation assertions to achieve green CI.

### BUD-004

Keep IN_PROGRESS.

Record any new resource limitations discovered during evaluation.

Do not initiate another resource-control architecture redesign during v0.6 without separate owner authorization.

## 27. Investigation deliverable

Produce:

`docs/specifications/V06_RELIABILITY_FINDINGS_AND_CORRECTIVE_PLAN.md`

For each proposed correction, include:

- Reproducible failure.
- Root-cause evidence.
- Affected requirements and invariants.
- Proposed implementation boundary.
- Expected benefit.
- Potential regressions.
- Resource and security implications.
- Proposed regression tests.
- Measurable acceptance criteria.
- Estimated implementation and verification scope.

Rank proposals by demonstrated impact on research reliability and operational efficiency.

### Phase 6D exit gate

Obtain owner approval of the specific corrective work packages.

No production-path correction is authorized until that approval is received.

---

# PHASE 6E — TARGETED IMPROVEMENTS

## 28. Bounded implementation authority

Implement only owner-approved corrective work packages derived from Phases 6C and 6D.

Recommended initial limits:

- At most three substantive corrective work packages.
- One coherent implementation and calibration cycle per package.
- One bounded corrective iteration per package if targeted calibration reveals a material regression.

Do not create additional work packages without owner authorization.

Prioritize:

1. Completion-policy reliability.
2. Real-world evidence recall.
3. Measured operational efficiency bottlenecks.

Other technical debt may be corrected only within separately approved work packages.

No optional feature expansion.

## 29. Implementation requirements

For every correction:

- Demonstrate the defect on the frozen baseline.
- Add a targeted regression test that fails before the correction.
- Implement the smallest general solution.
- Avoid benchmark-specific logic.
- Preserve authoritative requirement wording.
- Preserve deterministic architecture.
- Preserve public interfaces unless separately authorized.
- Bound computation and memory.
- Maintain citation and numeric integrity.
- Preserve existing default configurations unless explicitly approved.
- Measure before-and-after behavior using development calibration and regression evidence.

Do not inspect the new independent validation failures during development.

If calibration indicates a material trade-off, report it rather than silently altering acceptance criteria.

Submit focused PRs with complete evidence and exact reviewed heads.

No automatic merging.

## 30. Operational optimization restrictions

Do not optimize only:

- Evidence token count.
- Number of host tool calls.
- Number of inference rounds.
- A single latency measurement.

An improvement is useful only when considered against answer quality, completeness, safety, total usage and total attributable cost.

Do not force the host to terminate after one call when evidence is incomplete.

Do not enlarge research budgets solely to inflate recall.

Do not reduce evidence until essential facts or qualifications are lost.

Do not introduce new external services merely to improve a benchmark.

## 31. Calibration and regression verification

Run targeted calibration during development.

Use GitHub Actions for comprehensive verification.

Before the final validation stage:

- Freeze the candidate implementation.
- Freeze the configuration.
- Freeze prompts and evaluation settings.
- Record exact commit and manifest hashes.
- Record completed and unresolved work packages.
- Confirm no held-out evaluation leakage occurred.

### Phase 6E exit gate

- Approved corrections implemented or documented as infeasible.
- Targeted regressions verified.
- Applicable CI checks passed.
- No unauthorized architecture or contract changes.
- Candidate frozen for acceptance.
- Owner authorization obtained for any proposed merge.

Proceed to Phase 6F only with a clearly identified frozen candidate.

---

# PHASE 6F — ACCEPTANCE

## 32. Final comparative evaluation

Evaluate the frozen v0.6 candidate against the frozen `b820fc0` baseline.

Use the approved benchmark protocol and equivalent resource conditions.

Execute:

- Existing deterministic regression suite.
- Historical 850-case evaluation inventory.
- New independent validation corpus.
- Applicable security and resource tests.
- Canonical and compact integrity tests.
- Approved actual-inference comparisons, if separately authorized.

Perform one final independent aggregate validation comparison after the implementation freeze.

Do not inspect individual held-out failures to improve the candidate.

Record all target misses and regressions.

Where actual inference is authorized, compare the baseline and candidate under the same model and provider version.

Do not combine incompatible model versions, prices or cache regimes into one claimed efficiency result.

## 33. Acceptance decision framework

Classify each evaluation result:

- ACHIEVED.
- TARGET_MISS.
- INCONCLUSIVE.
- NOT_RUN.
- BLOCKED.

Separate:

### Research reliability acceptance

Requires evidence-quality, completion-policy and integrity findings to satisfy approved gates or receive an explicit documented owner exception.

### Operational efficiency acceptance

Requires actual inference evidence sufficient to establish the approved comparative efficiency claims.

### Security and engineering acceptance

Requires applicable CI, security, cancellation and resource tests to pass.

### Publication and production acceptance

Remain outside v0.6 unless separately authorized.

Do not equate improved research reliability with demonstrated operating-cost savings.

Do not claim full v0.6 operational acceptance if the actual-inference evaluation was not performed.

If inference remains blocked, the owner may accept a limited research-reliability milestone, explicitly labeled as such.

## 34. Final acceptance report

Produce:

`docs/specifications/V06_FINAL_ACCEPTANCE_REPORT.md`

Include:

- Baseline and candidate commits.
- Phase 6A–6F outcomes.
- All approved work packages.
- Research reliability measurements.
- Incorrect COMPLETE and incorrect incomplete outcomes.
- Real-world and generated recall.
- Actual-inference and cost results.
- Statistical uncertainty.
- Operational performance.
- Security and resource verification.
- Requirement traceability.
- All target misses and blockers.
- Remaining technical debt.
- Spending and authorization compliance.
- Exact CI run references.
- Final acceptance recommendation.

Update README, IMPLEMENTATION_STATUS, KNOWN_LIMITATIONS, DEVIATIONS, applicable ADRs and requirement traceability.

Preserve historical baseline reports.

Do not replace unfavorable historical measurements with improved candidate results.

### Phase 6F exit gate

Obtain explicit owner acceptance of the completed phase and any applicable implementation merges.

Then stop engineering development.

---

# CROSS-PHASE GOVERNANCE

## 35. Inference authorization and spending boundaries

Actual inference remains prohibited until the owner separately authorizes a specific inference protocol.

Authorization to develop v0.6 is not authorization to execute paid inference.

This prohibition applies to:

- Fireworks requests.
- Claude model-driven benchmarks.
- Other provider APIs.
- Paid model judging.
- Auxiliary inference services.

Preserve the Fireworks cumulative ledger:

- Original cumulative ceiling: USD 1.00.
- Conservative cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400.
- Safety reserve: USD 0.20.

Do not reset the ledger.

Do not spend the remaining allowance without explicit authorization.

Do not change billing, account caps, quotas, auto-reload settings, payment methods or credentials.

The historical shared-account attribution and enforceable-cap limitations remain relevant.

Before requesting inference authorization, provide:

1. Exact provider and model.
2. Verified model availability and pricing.
3. Context and maximum output allowance.
4. Planned sessions and maximum provider requests.
5. Conservative uncached worst-case cost.
6. Ledger reservation and settlement design.
7. Timeout and ambiguous-request treatment.
8. Account attribution and spending-cap assessment.
9. Expected statistical value of the proposed sample.
10. Exact stopping conditions.

If a sufficiently enforceable spending boundary cannot be established, do not execute paid inference.

Any approved inference must use the existing authorized environment, not GitHub Actions, unless separately authorized.

Never expose, print or commit API credentials.

No automatic paid retries.

Unknown or ambiguous provider charges must be conservatively accounted for.

## 36. GitHub Actions First — mandatory

Prioritize GitHub Actions for:

- Comprehensive unit and regression testing.
- Cross-platform validation.
- Security verification.
- Integration and MCP compliance.
- Container and packaging builds.
- Deterministic benchmark execution.
- Dataset integrity checks.
- Load and resource tests.
- Acceptance verification.
- Documentation validation.

Use Codespaces/local execution only for:

- Repository inspection and editing.
- Targeted development tests.
- Narrow defect reproduction.
- Lightweight preflight checks.
- Diagnostics genuinely requiring local execution.
- Separately authorized actual-inference experiments.

Do not duplicate full CI workloads locally without documented technical justification.

GitHub Actions results on the exact reviewed commit remain the authoritative engineering acceptance evidence.

Local success does not override a failed applicable CI check.

Preserve fixture-only routine CI and separately triggered live-network evaluation.

Use bounded timeouts, pinned actions, locked dependencies and least-privilege permissions.

Preserve test reports and appropriate non-sensitive benchmark artifacts.

Do not upload credentials, private evidence or unlicensed source snapshots.

If CI permissions prevent execution, report the exact blocker.

Do not bypass permissions.

## 37. Retry and failure policy

Permit at most one retry for a demonstrated external-provider environmental failure on an unchanged head.

Do not repeatedly rerun genuine test failures until they pass.

Preserve all failed-run evidence.

Intermittent security, cancellation or resource-test failures require explicit disposition.

A retry outside the standing policy requires owner authorization.

Do not push empty commits merely to conceal or bypass a failed check.

Do not weaken assertions, skip tests or change expected outcomes to achieve acceptance.

## 38. Repository and merge governance

Use coherent feature branches and focused PRs.

Preserve exact-head review and merge safeguards.

No force-push.

No branch-protection bypass.

No unauthorized merges.

No merging over failed applicable required checks.

For each reviewed PR, report:

- Exact head.
- Base revision.
- Changed files and scope.
- CI and benchmark evidence.
- Acceptance findings.
- Remaining limitations.
- Owner decisions required.

History-preserving synchronization is required where integration changes the base.

If a material implementation change occurs after benchmark verification, do not reuse obsolete benchmark evidence without justification.

Maintain CLAUDE.md and AGENTS.md identically.

Maintain README governance and requirement traceability.

No requirement may be promoted without applicable verified evidence.

## 39. Security and resource boundaries

Preserve:

- SSRF protection.
- DNS and destination validation.
- Redirect revalidation.
- Tenant isolation.
- Authentication and authorization.
- Web-content distrust.
- Bounded retrieval and parsing.
- Cancellation and deadline behavior.
- Evidence provenance.
- Existing resource-accounting architecture.

Preserve defaults:

- Parser isolation: `process`.
- Stage workers: `off`.
- Delegated worker cgroups: `off`.

Do not enable delegation or modify host infrastructure on the owner's behalf.

Do not claim full BUD-004 satisfaction.

No public or adversarial multi-tenant deployment authorization is granted.

Any critical security regression blocks acceptance until separately resolved or the candidate is withdrawn.

## 40. Licensing, release and deployment boundaries

No license selection or change is authorized.

No new release tags.

No package or image publication.

No deployment.

No public v1.0 designation.

Preserve the validation-only release workflow.

Do not introduce publication credentials or operations.

GOV-007 remains BLOCKED.

GOV-008 remains IN_PROGRESS.

GOV-001's existing successful validation evidence must be preserved and applicable release mechanics reverified when execution-affecting changes justify it.

## 41. Explicit stopping conditions

Stop at any phase gate when required owner authorization is unavailable.

Stop the affected workstream if:

- A spending cap cannot be established.
- Actual inference would exceed its authorization.
- Lawful evidence acquisition is infeasible.
- A material security regression is discovered.
- A proposed correction requires broader architecture changes.
- Benchmark independence has been compromised.
- A correction cannot meet its scope within the approved implementation cycle.
- Required verification fails and cannot be resolved within existing authority.

Do not substitute a weaker benchmark or easier acceptance threshold without owner approval.

Do not initiate unlimited corrective iterations.

Do not automatically begin v0.7.

Following Phase 6F, stop implementation and await a new directive.

## 42. Phase reporting and first execution authorization

At the conclusion of every phase, report:

- Exact phase and commit.
- Work completed.
- Applicable CI evidence.
- Measured results.
- Target misses.
- Security and governance implications.
- Limitations and blockers.
- Decisions required from the owner.
- Proposed next phase.

This master directive initially authorizes execution of Phases 6A and 6B only.

Prepare the baseline report and frozen benchmark protocol.

Present the proposed acceptance thresholds, corpus design and inference authorization request for owner approval.

Do not execute actual inference or begin research-engine corrections.

Do not merge any new PR without explicit authorization.

**Preserve the baseline. Design fair evaluation. Measure before correcting. Strengthen research reliability. Verify. Stop at the defined gates.**

Begin Phase 6A, then Phase 6B.
