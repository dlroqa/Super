# DRE-MCP — FIREWORKS.AI BOUNDED INFERENCE BENCHMARK SUPPLEMENT

## 1. Repository-owner authorization

The repository owner explicitly authorizes Fireworks.ai inference benchmark integration and execution under the following constraints:

- Maximum cumulative expenditure: USD $1.00.
- Execution: existing GitHub Codespace only.
- Provider: Fireworks.ai.
- Inference type: standard serverless inference.
- Purpose: verification of DRE-MCP's actual primary-model inference efficiency and applicable portions of REQ-TST-006.

This is a narrowly scoped exception to the existing prohibition against additional paid API inference.

All other spending restrictions remain active.

Claude Code model-driven benchmarking remains blocked.

The following remain unauthorized:

- Paid inference in GitHub Actions.
- Expenditure exceeding USD $1.00.
- Automatic credit purchases or reloads.
- Additional subscription charges.
- Dedicated inference deployments.
- GPU rental.
- Fine-tuning.
- Paid auxiliary services.
- Alternative paid inference providers.
- Selecting or applying a project license.
- Publishing packages or container images.
- Public deployment.

The final v0.5-RC acceptance directive remains active.

Maintain the feature freeze.

## 2. Purpose and architectural boundary

Fireworks.ai is authorized as an external primary-model benchmark provider.

It must not become a mandatory dependency of the DRE research engine.

Preserve the original architecture:

- The primary model decides what requires research.
- DRE executes deterministic research.
- The primary model reasons over the returned evidence.
- DRE does not internally invoke a generative model.

Implement Fireworks integration within the existing benchmark infrastructure or a narrowly scoped external benchmark adapter.

Do not add Fireworks-specific logic to the deterministic research core.

Do not introduce another public MCP research tool.

Do not introduce a new runtime inference dependency into ordinary DRE installation.

## 3. Verify current Fireworks capabilities

Before implementing paid execution, inspect the authoritative Fireworks documentation:

- https://docs.fireworks.ai/
- https://fireworks.ai/pricing
- https://fireworks.ai/models/fireworks/gpt-oss-120b

Verify:

- Current model availability.
- Exact serverless model identifier.
- OpenAI-compatible API behavior.
- Function and tool calling.
- Input-token accounting.
- Cached-token accounting.
- Output-token accounting.
- Reasoning-token accounting where exposed.
- Completion-token limits.
- Current standard serverless prices.
- Applicable minimum charges or other billing conditions.
- Retry behavior.
- API timeout behavior.
- Account spending controls.

Do not rely exclusively on historical model names or pricing.

The suggested initial model is GPT-OSS 120B.

Its reference standard serverless rates at directive preparation are:

- Input: $0.15 per million tokens.
- Cached input: $0.015 per million tokens.
- Output: $0.60 per million tokens.

These are reference rates, not permanent configuration assumptions.

If current pricing, model identity or billing behavior cannot be established, do not execute paid inference.

## 4. Protect API credentials

Read the credential from the environment variable:

`FIREWORKS_API_KEY`

Never:

- Print the key.
- Echo the key.
- Commit the key.
- Include the key in source code.
- Include the key in README examples.
- Store the key in benchmark reports.
- Store the key in raw inference records.
- Transfer the key into GitHub Actions.
- Include authorization headers in diagnostic output.
- Request that the repository owner paste the key into chat.

Use the existing GitHub Codespaces secret mechanism.

Only inspect whether the environment variable exists.

Do not reveal any part of its value.

If the credential is unavailable, complete the offline implementation and tell the owner how to configure the Codespaces secret.

Do not create or retrieve a new credential without authorization.

Send the credential only to the verified Fireworks inference endpoint.

Ensure that retrieved web content, tool outputs and model-generated URLs cannot influence the credential destination.

Disable redirects or enforce equivalent trusted-endpoint validation.

## 5. Verify the billing environment

Before executing inference, establish:

- The selected account is intended for this benchmark.
- Standard serverless inference is being used.
- The selected model has known pricing.
- Sufficient authorized account balance or credit exists.
- Automatic credit purchases will not be initiated by the benchmark.
- No dedicated deployment is being created.
- No other paid service is being activated.

If account billing behavior cannot be inspected safely, request the smallest necessary owner confirmation.

Do not attempt to access account-management credentials.

Do not enable or modify billing settings.

Do not purchase credits.

If the expenditure ceiling cannot be credibly enforced, keep paid execution blocked.

A locally estimated spending ledger is not equivalent to a provider-enforced billing ceiling.

## 6. Absolute expenditure ceiling

The maximum authorized cumulative expenditure is:

`$1.00 USD`

This ceiling applies across:

- All benchmark conditions.
- All objectives.
- All model sessions.
- All inference requests.
- All probes.
- All retries.
- All failed requests that may incur charges.
- All resumed benchmark executions.

Do not interpret the ceiling as a per-model, per-run or per-session allowance.

Implement an operational reservation ceiling of $0.80.

Retain the remaining $0.20 as a safety reserve for uncertain billing and accounting differences.

Do not treat this reserve as discretionary spending authorization.

Do not proceed merely because the estimated average cost is low.

## 7. Conservative pre-request spending reservations

Before every inference request, calculate its conservative maximum charge.

Account for:

- Complete serialized input context.
- System instructions.
- Tool definitions.
- Conversation history.
- Previous model outputs.
- Tool results.
- Provider-specific formatting overhead.
- Maximum permitted completion tokens.
- Reasoning tokens where separately billable.
- Applicable model rates.
- Any other documented billable categories.

Use the uncached input rate for all input reservations.

Do not assume cache hits.

Use a verified model-specific token-counting mechanism when available.

Otherwise, use a defensible conservative upper bound.

Do not describe ordinary bytes/3 token estimates as guaranteed upper bounds.

If a credible request-cost upper bound cannot be established, do not execute that request.

Use exact decimal or integer monetary accounting rather than binary floating-point arithmetic for spending decisions.

Before sending a request, atomically reserve its maximum estimated charge.

Reject the request if:

`settled_cost + outstanding_reservations + new_reservation > operational_ceiling`

All costs and reservations must be cumulative across the entire authorized benchmark.

## 8. Post-request settlement

After each inference request:

- Capture provider-reported usage.
- Record input tokens.
- Record cached-input tokens where exposed.
- Record output tokens.
- Record reasoning tokens where exposed.
- Record applicable model prices.
- Calculate the resulting usage-based cost.
- Reconcile the pre-request reservation.

Release unused reservations only when sufficient trustworthy usage information exists.

If a request times out or returns ambiguous billing information, retain its conservative reservation until reconciled.

Do not assume failed requests are free.

Do not blindly retry ambiguous requests.

If usage metadata is missing or contradictory, stop further paid execution until the discrepancy is resolved.

Provider-reported token counts are measured usage.

A cost calculated from published rates is a computed estimate unless verified against actual provider billing records.

Do not mislabel calculated costs as actual billed charges.

## 9. Persistent spending ledger

Maintain a persistent, non-secret spending ledger.

It must survive:

- Process interruption.
- Codespace restart where storage persists.
- Benchmark failure.
- Interrupted sessions.
- Resumed benchmark execution.

Record:

- Benchmark authorization identifier.
- Provider.
- Model.
- Pricing reference.
- Request identifier where available.
- Timestamp.
- Reserved cost.
- Settled usage.
- Calculated cost.
- Outstanding reservation.
- Cumulative expenditure.
- Remaining operational allowance.

Do not allow restarting the benchmark to reset the authorized budget.

Use an atomic or transaction-safe ledger.

Prevent concurrent benchmark processes from independently spending the same allowance.

Prefer one active inference request at a time for this initial pilot.

Do not store credentials in the ledger.

## 10. Disable uncontrolled execution

Use explicit finite limits.

Suggested initial limits:

- One active inference request at a time.
- Maximum four inference rounds per ordinary benchmark session.
- Maximum 4,096 completion tokens per inference request, or lower if appropriate.
- Maximum 16,384 cumulative input tokens per session.
- Maximum 8,192 cumulative output tokens per session.
- Explicit request timeout.
- Explicit session timeout.
- Zero automatic retries by default.

Ensure the selected model's token limit actually bounds all billable completion or reasoning tokens.

If it does not, establish an alternative verified bound before execution.

These session limits are secondary protections.

The cumulative monetary reservation check remains authoritative.

Do not force a final answer when evidence is insufficient.

Record budget exhaustion as an explicit benchmark outcome.

## 11. Benchmark architecture

Implement a minimal provider-independent host harness, with Fireworks as the first newly authorized external provider.

Reuse existing benchmark objectives, conventional tools, deterministic grading and report infrastructure where appropriate.

Do not recreate the entire existing benchmark system.

The harness should support:

- Clean independent sessions.
- Tool-schema declaration.
- Model-driven tool selection.
- Tool-call argument validation.
- Bounded tool execution.
- Conversation reconstruction.
- Provider usage capture.
- Spending reservations.
- Deterministic result grading.
- Sanitized benchmark records.

Use maintained existing client libraries where practical.

Keep optional benchmark dependencies separate from core dependencies.

Do not introduce unnecessary agent frameworks.

## 12. Comparison conditions

Implement the following matched conditions.

### A — Conventional research

The primary Fireworks model controls ordinary search and fetch tools.

Use the same secure retrieval provider, extraction implementation and relevant resource constraints used by DRE.

The model may legitimately decide which results to fetch.

Do not deliberately handicap the conventional condition.

### B — DRE canonical

The same primary model invokes:

`dre_web_research`

Return the full canonical evidence representation.

### Bc — DRE compact

The same primary model invokes:

`dre_web_research`

Return the existing opt-in `dre-compact/1` representation.

B and Bc must use the same underlying research pipeline.

Return only the selected representation.

Do not inject full and compact evidence together.

## 13. Matched experimental conditions

Use equivalent:

- Model identifier.
- Model configuration.
- Reasoning configuration where supported.
- Research objectives.
- System instructions.
- Search-provider behavior.
- Source corpus.
- Answer requirements.
- Citation requirements.
- Research constraints.
- Evaluation criteria.

Use separate clean conversations.

Randomize or alternate condition order with a recorded seed.

Do not share previous answers between conditions.

Do not provide one condition with hidden answer-bearing information.

Where differences in available tools are inherent to the experiment, document them.

Prefer captured-source replay for the principal comparison.

Use limited live research only when provider availability and remaining budgets justify it.

Do not confuse different live search results with effects caused by DRE.

## 14. Initial smoke test

Before broad evaluation, execute a narrowly bounded smoke test.

Suggested scope:

- One representative research objective.
- All three comparison conditions.
- Three sessions total.

Verify:

- Fireworks authentication.
- Selected model availability.
- Tool-call compatibility.
- Valid tool arguments.
- Successful conventional tool execution.
- Successful DRE invocation.
- Canonical evidence consumption.
- Compact evidence consumption.
- Grounded final answer.
- Usage metadata.
- Correct spending reservations.
- Correct ledger settlement.

The smoke test consumes the same cumulative $1.00 authorization.

If tool calling or usage accounting is unreliable, stop paid execution.

Do not spend the remaining budget debugging repeated incompatible API calls.

## 15. Staged benchmark expansion

After the smoke test succeeds, expand incrementally.

Suggested stages:

### Stage 1 — Smoke test

One matched objective across three conditions.

### Stage 2 — Initial pilot

Five additional matched objectives across three conditions.

### Stage 3 — Broader evaluation

Expand toward a maximum of 30 distinct matched objectives.

Maximum total scope:

- 30 distinct matched objectives.
- 90 benchmark sessions across all comparison conditions, including the smoke test.
- No additional uncounted probe sessions.
- No unrestricted repeated trials.

Every session remains subordinate to the expenditure ceiling.

Do not begin a matched objective unless sufficient conservative budget remains to complete its intended conditions.

Prefer complete matched comparisons over a larger number of unmatched sessions.

Stop before reaching the operational spending ceiling.

Do not attempt to consume the entire dollar merely because it is authorized.

## 16. Objective selection

Select representative objectives from existing evaluation corpora.

Include a balanced mixture of:

- Simple factual questions.
- Technical documentation.
- Version-specific research.
- Numerical information.
- Multi-source comparisons.
- Contradictory evidence.
- Unanswerable questions.
- Primary-source-sensitive questions.
- More demanding research objectives.

Include some tasks where ordinary search snippets may be sufficient.

Include some tasks where substantial source extraction is necessary.

Do not select only tasks favorable to DRE.

Freeze objective selection before evaluating final aggregate results.

Document exclusions and their reasons.

## 17. Measure actual inference behavior

Record per request and per session:

- Actual model identifier.
- Input-token count.
- Cached-input-token count where exposed.
- Output-token count.
- Reasoning-token count where exposed.
- Total inference requests.
- Tool-call count.
- Inference rounds.
- Search calls.
- Page-fetch calls.
- DRE invocations.
- Repeated DRE invocations.
- Tool-result size.
- End-to-end duration.
- Provider inference duration where available.
- DRE backend duration.
- Budget exhaustion.
- API errors.
- Calculated inference cost.
- Provider-billed cost where independently available.

Maintain the existing metric classifications:

- MEASURED.
- COMPUTED.
- ESTIMATED.
- UNAVAILABLE.

Do not invent unavailable telemetry.

Do not equate token consumption with GPU utilization or FLOP measurements.

Actual compute consumption remains unavailable unless independently exposed by the provider.

## 18. Measure answer and evidence quality

Preserve evaluation standards.

Measure:

- Final-answer correctness.
- Required-fact completeness.
- Citation grounding.
- Primary-source citation quality.
- Numerical integrity.
- Contradiction handling.
- Appropriate abstention.
- First-call evidence sufficiency.
- Unsupported claims.
- Incorrect COMPLETE outcomes.

Reuse established deterministic grading where appropriate.

Document grading limitations.

Do not introduce a paid LLM judge.

Do not count answer correctness as established solely by token reduction.

An inexpensive but incorrect answer is not an efficiency improvement.

## 19. Analyze system-wide efficiency

Compare:

- A versus B.
- B versus Bc.
- A versus Bc.

Report both absolute and relative differences in:

- Total input tokens.
- Newly processed input tokens where distinguishable.
- Output tokens.
- Inference rounds.
- Tool calls.
- Latency.
- Calculated cost.
- Answer correctness.
- Citation quality.

Report per-objective paired results.

Report median and aggregate statistics.

Identify objectives where DRE is less efficient.

Separate simple from complex research workloads.

Distinguish savings caused by:

- Reduced orchestration.
- Reduced evidence size.
- Compact encoding.
- Different retrieval behavior.
- Fewer follow-up calls.

Do not claim generalized superiority from one model or a small evaluation corpus.

## 20. Cross-provider interpretation

Preserve all historical Claude Code pilot reports.

The Fireworks benchmark establishes an independent provider evaluation.

Do not compare raw token counts between Claude and GPT-OSS as if their tokenizers and host contexts were identical.

Use within-provider matched comparisons.

Compare relative effects across providers where appropriate.

Distinguish the minimal Fireworks harness from Claude Code's coding-agent environment.

Any difference may reflect:

- Model behavior.
- Tokenization.
- System instructions.
- Prompt caching.
- Tool schemas.
- Harness overhead.
- Reasoning configuration.

Do not attribute every cross-provider difference to DRE.

## 21. GitHub Actions restrictions

No paid inference may execute in GitHub Actions.

Do not:

- Create a Fireworks API secret in GitHub Actions.
- Transfer Codespaces credentials into CI.
- Configure scheduled paid inference.
- Configure automatic paid inference on pull requests.
- Trigger paid inference on commits.
- Upload credentials or sensitive inference records.

GitHub Actions may verify the benchmark harness using:

- Mock API responses.
- Recorded sanitized response fixtures.
- Synthetic token-usage records.
- Simulated pricing.
- Spending-ledger tests.
- Tool-call regression tests.
- Deterministic evaluation tests.

These are permitted non-inference tests.

Paid benchmark execution must occur exclusively in the existing Codespace.

Add an explicit execution guard refusing paid Fireworks inference when a CI environment is detected.

Do not rely solely on documentation.

## 22. Verify spending controls before paid inference

Create tests for:

- Exact monetary arithmetic.
- Reservation accounting.
- Successful settlement.
- Missing usage metadata.
- Ambiguous API failure.
- Interrupted sessions.
- Process restart.
- Concurrent execution attempts.
- Exhausted budget.
- Stale reservations.
- Incorrect pricing configuration.
- Unknown model rates.
- Excessive input size.
- Excessive completion allowance.
- Unauthorized retry.
- CI execution refusal.
- Credential redaction.

Simulate conditions where a request would exceed the operational ceiling.

Confirm the network request is never issued.

Do not deliberately exceed the real provider budget to test enforcement.

Execute these tests in GitHub Actions before paid benchmarking.

## 23. Benchmark record privacy

Sanitize all committed reports and raw records.

Exclude:

- API credentials.
- Authorization headers.
- Account identifiers where unnecessary.
- Billing account details.
- Private research objectives.
- Confidential retrieved content.
- Sensitive URLs.
- Unnecessary personal information.

The repository is public.

Only commit records whose storage and reuse are authorized.

Preserve the real-world corpus reuse policy.

Do not commit full third-party documents or model outputs containing restricted materials without an appropriate reuse basis.

Record sufficient reproducible metadata without exposing sensitive information.

## 24. Requirement traceability

This work supports REQ-TST-006.

Retrieve its authoritative definition.

Determine which acceptance components the Fireworks evaluation addresses.

The requirement includes more than actual host inference measurements.

Do not automatically mark REQ-TST-006 VERIFIED after completing the Fireworks pilot.

Reconcile:

- Baseline A.
- Baseline B.
- Baseline C where required and applicable.
- Actual host inference rounds.
- Actual token measurements.
- CPU and memory measurements.
- Required benchmark corpus size.
- The previously specified 850-case suite.
- Remaining provider or platform limitations.

Keep heavyweight optional components deferred.

Do not implement Baseline C merely to force requirement closure.

Report accurately which components are verified and which remain outstanding.

## 25. Documentation

Update README.md and relevant benchmark documentation.

Create a focused report such as:

`docs/benchmarks/FIREWORKS_PILOT.md`

Document:

- Model identifier.
- Pricing verification date.
- Benchmark architecture.
- Comparison conditions.
- Objective selection.
- Actual session count.
- Actual request count.
- Spending authorization.
- Reservation policy.
- Usage measurements.
- Calculated costs.
- Billing limitations.
- Answer quality.
- Citation quality.
- Failed or incomplete sessions.
- Cross-provider interpretation.
- Requirement traceability.
- Reproduction instructions.

Clearly state that Fireworks is an optional benchmark provider, not a required DRE runtime dependency.

Preserve existing README governance.

## 26. Repository governance

Use a focused feature branch, for example:

`feature/rc-fireworks-benchmark`

Integrate with the existing v0.5-RC acceptance work without duplicating benchmark infrastructure.

Do not automatically merge the new benchmark PR.

Keep the feature freeze active.

Use GitHub Actions for implementation verification.

Use the existing Codespace only for explicitly authorized paid inference.

Do not create unrelated architectural changes.

Do not expand the project's public tool contract.

## 27. Required completion report

Provide a completion report containing:

1. Exact selected Fireworks model.
2. Verified pricing and source references.
3. Authentication configuration status, without revealing credentials.
4. Spending-control implementation.
5. GitHub Actions spending-control test results.
6. Operational spending ceiling.
7. Number of actual inference requests.
8. Number of actual sessions.
9. Number of completed matched objectives.
10. Smoke-test results.
11. Actual provider-reported input tokens.
12. Actual provider-reported output tokens.
13. Cached-token accounting where available.
14. Reasoning-token accounting where available.
15. Inference rounds and tool-call counts.
16. Conventional versus canonical versus compact results.
17. Answer correctness.
18. Citation quality.
19. Latency.
20. Calculated inference expenditure.
21. Actual provider billing evidence if available.
22. Outstanding or ambiguous spending reservations.
23. Remaining authorized allowance.
24. Failed and incomplete sessions.
25. Budget-enforcement evidence.
26. Requirement traceability updates.
27. GitHub Actions references.
28. New branch and PR references.
29. Remaining limitations.
30. Explicit confirmation that no paid inference ran in GitHub Actions.
31. Explicit confirmation that no Claude benchmark sessions were executed.
32. Explicit confirmation that no credentials were disclosed or committed.
33. Explicit confirmation that no additional credit purchases occurred.
34. Explicit confirmation that no publication, deployment or licensing changes occurred.

Do not fabricate unavailable measurements.

Do not hide negative benchmark results.

## 28. Mandatory stopping conditions

Immediately stop paid execution if:

- The spending reservation ceiling would be exceeded.
- Pricing cannot be verified.
- Model identity changes unexpectedly.
- Usage accounting becomes unreliable.
- Billing behavior becomes uncertain.
- Credentials are unavailable.
- Authentication fails.
- The model cannot reliably invoke tools.
- Provider failures make further testing wasteful.
- The benchmark enters an uncontrolled retry pattern.
- The authorized session scope is exhausted.
- The available account balance is insufficient.
- The benchmark would require additional credit purchases.

Do not bypass a stopping condition to complete a target session count.

Record the blocker and continue independent permitted acceptance work.

## 29. Execution order

Proceed as follows:

1. Verify current Fireworks documentation and pricing.
2. Inspect existing DRE benchmark infrastructure.
3. Implement the minimal Fireworks benchmark adapter.
4. Implement persistent conservative spending controls.
5. Implement credential protection.
6. Implement mock-based tests.
7. Verify tests through GitHub Actions without paid inference.
8. Confirm Codespace credential availability.
9. Confirm the billing environment.
10. Execute the bounded three-session smoke test.
11. Inspect usage, quality and spending evidence.
12. Expand matched evaluation only while all controls remain satisfied.
13. Stop within the authorized budget and session scope.
14. Reconcile the spending ledger.
15. Produce the benchmark report.
16. Update README and requirement traceability.
17. Submit the focused PR for owner review.
18. Resume only the remaining authorized v0.5-RC acceptance work.

Do not initiate a new major development cycle.

Do not add unnecessary capabilities.

Do not execute inference through Claude.

Do not exceed the $1.00 cumulative Fireworks authorization.

If paid execution is blocked, finish the offline harness and report the precise blocker.

Begin execution now.
