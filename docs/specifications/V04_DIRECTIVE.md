# DRE-MCP — v0.4 AUTHORITATIVE SOURCE DISCOVERY, RESOURCE ISOLATION AND DOCUMENT INTELLIGENCE DIRECTIVE

Persisted verbatim on 2026-12-06 from the repository owner's handoff. It supplements, and does
not replace, MASTER_SPECIFICATION, DAY_ONE_DIRECTIVE, README_GOVERNANCE and V03_DIRECTIVE.
Requirements it introduces are traced in `traceability.yaml` with `src: V04/...`.

## 1. Repository-owner authorization

The repository owner has reviewed the v0.3 completion report and independent GitHub verification.

The following actions are explicitly authorized:

- Sequential merging of PRs #6 through #12 after final verification.
- Benchmark experiments evaluating authoritative source hints.
- A backward-compatible, opt-in source-hint contract extension only if measurable benefits are demonstrated.
- Process-isolated document extraction.
- Enforceable CPU and memory resource controls.
- Secure PDF and Office document extraction.
- Bounded actual model-driven inference testing after source-discovery improvements have been verified.
- Continued implementation of outstanding mandatory engineering requirements.

The following remain unauthorized:

- Selecting or applying a project license.
- Additional paid API usage.
- New paid services.
- Additional subscription charges.
- Introduction of external credentials without approval.
- Publishing packages or container images.
- Public software releases.
- Public deployment.

All original master specifications, architectural invariants, mandatory requirements, GitHub Actions First obligations, continuous README governance and requirement traceability requirements remain active.

This directive supplements all previous specifications. It does not replace them.

## 2. Preserve the fundamental system objective

DRE-MCP exists to reduce the computational burden of research on the primary intelligent model while maintaining evidence quality.

The primary model decides:

- Whether research is necessary.
- What information is required.
- Which constraints apply.
- How to reason over retrieved evidence.
- How to generate the final answer.

DRE executes bounded research through deterministic mechanisms:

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
- Resource enforcement.

The ordinary research operation must continue to use one MCP super tool:

`dre_web_research`

Preserve transport independence and support for conventional applications, MCP hosts, REST clients, Python SDK consumers and CLI users.

Do not introduce an internal generative reasoning agent.

Do not transform DRE into an autonomous multi-agent research framework.

Optimize the combined intelligent-host and research-engine system rather than isolated backend metrics.

## 3. Sequentially merge the v0.3 PR stack

The independently reviewed PR heads are:

- PR #6: a9f5ddb
- PR #7: 5062960
- PR #8: 33fc332
- PR #9: da6b65a
- PR #10: 869815d
- PR #11: 738710a
- PR #12: dec5b36

Before merging each PR:

1. Verify the current head commit.
2. Inspect any changes since the reviewed commit.
3. Confirm all applicable required GitHub Actions checks pass.
4. Confirm the correct stacked dependency.
5. Confirm no unresolved critical defects.
6. Confirm no unauthorized specification changes.
7. Confirm the resulting changes are consistent with repository governance.

The independent review could not retrieve PR #6's latest workflow results because the GitHub tool-call limit was reached.

Therefore, explicitly verify PR #6's latest applicable CI and documentation results before merging it.

Merge in dependency order:

1. PR #6.
2. PR #7.
3. PR #8.
4. PR #9.
5. PR #10.
6. PR #11.
7. PR #12.

Prefer a history-preserving merge strategy where supported.

After each merge:

- Verify main.
- Check the next PR's base and head.
- Retarget or synchronize the next PR where necessary.
- Inspect the resulting diff.
- Prevent duplicated or omitted commits.
- Revalidate required checks.

Do not delete parent branches while dependent PRs require them.

Do not bypass branch protections.

If material changes, conflicts or failed checks are discovered, stop the affected merge and resolve the issue through normal verification.

After completing the stack:

- Record every merge commit.
- Synchronize main.
- Verify post-merge CI and documentation workflows.
- Verify that the resulting main tree contains the complete validated v0.3 implementation.
- Update README.md and related engineering records.
- Establish merged v0.3 as the authoritative development baseline.

This is a pre-release engineering milestone, not authorization to release, publish or deploy.

## 4. Reconcile requirement counts

The previous report listed:

- 125 mandatory requirements.
- 7 optional requirements.

The v0.3 report lists:

- 129 mandatory requirements.
- 7 optional requirements.
- 116 verified mandatory requirements.

Reconcile the four additional mandatory requirements.

For each added requirement, document:

- Stable requirement ID.
- Originating specification or authorized directive.
- Reason for addition.
- Exact acceptance criteria.
- Implementation status.
- Verification evidence.

Confirm that no original requirement was silently removed, weakened, duplicated or reclassified.

Maintain traceability between the original master specification and subsequent authorized contract changes.

Do not represent a changing requirement count as progress or regression without explaining the change.

## 5. Establish focused v0.4 development branches

Create focused branches from validated main.

Suggested organization:

- feature/v04-source-discovery
- feature/v04-source-hints
- feature/v04-ranking-calibration
- feature/v04-parser-isolation
- feature/v04-resource-enforcement
- feature/v04-pdf-extraction
- feature/v04-office-extraction
- feature/v04-host-benchmark
- feature/v04-security-reliability

Adjust the branch structure where implementation dependencies justify it.

Avoid unnecessarily large PRs.

Authorization to merge PRs #6 through #12 does not authorize merging newly created PRs.

Leave new PRs open for owner review.

## 6. Preserve the authoritative v0.3 benchmark

The current model-driven reference is the six-objective Claude Code pilot documented in HOST_PILOT_V03.md.

| Metric | Conventional A | DRE full B | DRE compact Bc |
|---|---:|---:|---:|
| Correct answers | 6/6 | 6/6 | 6/6 |
| Primary-source citations | 6/6 | 5/6 | 5/6 |
| Grounded citations | 6/6 | 6/6 | 6/6 |
| Median tool calls | 2 | 1 | 1 |
| Median inference rounds | 3 | 2 | 2 |
| Total input tokens | 76,909 | 71,644 | 67,558 |
| Cache-creation tokens | 24,369 | 30,083 | 24,002 |
| Output tokens | 3,236 | 3,391 | 3,227 |
| Median estimated result tokens | 673 | 1,248 | 782 |
| Median duration | 6,150 ms | 5,250 ms | 4,925 ms |
| Estimated cost | $0.1352 | $0.1584 | $0.1327 |

Preserve all original benchmark records.

Do not overwrite historical measurements.

These figures establish approximate estimated cost parity between conventional research and compact DRE.

They do not establish actual billed savings.

The sample remains too small for statistically conclusive claims.

The next phase should address the identified first-call evidence deficiency rather than merely repeating the existing pilot.

## 7. Priority one: first-call evidence sufficiency

The v0.3 pilot demonstrated that an additional DRE invocation can offset much of the compact representation's efficiency gain.

Investigate why the initial research packet sometimes fails to contain sufficiently authoritative evidence.

Separate failures into:

- Query planning.
- Source discovery.
- Candidate retrieval.
- Candidate ranking.
- Extraction.
- Evidence selection.
- Coverage evaluation.
- Source-authority evaluation.
- Research-mode selection.
- Budget exhaustion.

Measure first-call research sufficiency explicitly.

Introduce evaluation metrics for:

- Required facts resolved in the initial packet.
- Expected authoritative source retrieved.
- Expected authoritative source included in evidence.
- First-call answerability.
- Unnecessary follow-up research.
- Material contradictions retained.
- Correct PARTIAL or INSUFFICIENT_EVIDENCE status.
- Incorrect COMPLETE status.

Do not suppress legitimate follow-up research.

The objective is to reduce avoidable follow-up calls, not to force the model to accept incomplete evidence.

## 8. Execute the source-hint benchmark experiments

Complete the previously deferred benchmark-only source-hint evaluation described in ADR-0016.

Do not add a public contract field until the benchmark gate is satisfied.

Compare at least:

### S0 — Existing discovery

Current deterministic discovery without source hints.

### S1 — Host-supplied domain hints

Bounded domain hints identifying possible authoritative sources.

### S2 — Host-supplied URL hints

Bounded direct URL hints identifying potentially relevant documents.

### S3 — Deterministic authoritative discovery

Improved discovery without requiring explicit host-supplied hints.

Evaluate combinations only where justified.

Use identical research objectives, source corpora and resource ceilings.

Include both captured-source fixtures and controlled live research.

Measure:

- Primary-source candidate recall.
- Primary-source inclusion.
- Required-fact recall.
- Citation correctness.
- Evidence quality.
- Search requests.
- Page fetches.
- Fetch failures.
- Backend latency.
- CPU consumption.
- Evidence packet size.
- Simulated follow-up research requirements.
- Behavior with incorrect hints.
- Behavior with malicious hints.
- Behavior without hints.

Keep the conventional baseline fair.

Do not give DRE benchmark hints derived from hidden expected answers unless the experimental condition is explicitly classified as an oracle diagnostic.

Separate:

- Realistically available host knowledge.
- User-supplied source information.
- Deterministic discovery.
- Oracle information used only for diagnostic evaluation.

Do not represent oracle-assisted results as normal production performance.

## 9. Conditional admission gate for source hints

The repository owner authorizes a public source-hint extension only if experiments demonstrate measurable net benefit.

Use the following provisional admission criteria:

- A meaningful increase in expected primary-source inclusion on a held-out evaluation set.
- No material reduction in required-fact recall.
- No degradation of citation correctness.
- No increase in incorrect COMPLETE classifications.
- No security-control bypass.
- No uncontrolled increase in fetch or search consumption.
- Acceptable latency and CPU overhead.
- Backward compatibility.

As a provisional engineering target, seek at least a 15-percentage-point absolute improvement in primary-source inclusion on an appropriately sized held-out set.

Do not treat this target as an existing achievement.

If the target is not met but another clearly demonstrated material benefit exists, document the trade-off and keep the extension experimental pending further review.

Do not approve an extension merely because it works technically.

If results are inconclusive, preserve the experimental implementation without exposing it as a supported public contract.

## 10. Source-hint contract design

If the admission gate is satisfied, introduce a backward-compatible optional source-hint capability.

Prepare an architecture decision record defining:

- Contract field names.
- Accepted values.
- Maximum hint counts.
- Maximum field lengths.
- Validation rules.
- Normalization rules.
- Source-priority behavior.
- Interaction with ordinary search.
- Fetch-budget accounting.
- Failure behavior.
- Cache-key implications.
- Security implications.
- Compatibility guarantees.

A possible interface is:

```json
{
  "objective": "What does HTTP status code 429 mean?",
  "mode": "quick",
  "source_hints": {
    "domains": ["ietf.org"],
    "urls": ["https://www.rfc-editor.org/rfc/rfc6585"]
  }
}
```

This example is illustrative.

Do not adopt it without reviewing the existing contract and ADR-0016.

The extension must remain optional.

Requests without hints must preserve existing behavior and compatibility.

Do not require the model to supply hints on every request.

Do not create another mandatory MCP tool.

## 11. Treat every source hint as untrusted

A hint is a candidate source, not proof of relevance, authority or correctness.

All hints must pass the same security controls as ordinary retrieved URLs.

Enforce:

- Allowed URL schemes.
- Port restrictions.
- URL normalization.
- DNS resolution checks.
- Actual destination validation.
- SSRF protection.
- Redirect revalidation.
- DNS-rebinding resistance.
- IPv4 and IPv6 restrictions.
- Download limits.
- Content-type restrictions.
- Decompression limits.
- Fetch budgets.
- Per-domain concurrency limits.
- Deadlines.
- Tenant isolation.

Reject private, loopback, link-local and cloud-metadata destinations.

Do not permit credentials in hinted URLs.

Do not automatically forward authentication headers, cookies or environment credentials to hinted destinations.

Do not allow hints to modify engine configuration.

Do not permit hints to override provider policies, safety controls or resource ceilings.

Invalid or unreachable hints must result in explicit limitations or normal bounded fallback.

A malicious hint must not compromise the research process.

## 12. Hint-aware retrieval policy

Evaluate deterministic policies for allocating the existing retrieval budget between:

- Direct hinted URLs.
- Domain-constrained search.
- Ordinary search.
- Independent corroborating sources.

Do not increase the total page-fetch budget merely because hints are present.

Avoid spending the entire budget on one hinted domain when independent corroboration is materially required.

Deduplicate hinted and discovered URLs.

Do not fetch the same resource twice solely because it appeared through different discovery paths.

Preserve deterministic ordering and tie-breaking.

If hints are irrelevant, continue ordinary research within the remaining budget.

If authoritative evidence is found early, evaluate whether bounded early stopping can reduce unnecessary retrieval.

Do not stop early when required facts, contradictions or uncertainty remain unresolved.

## 13. Improve deterministic authoritative source discovery

Source hints must not become a substitute for improving DRE's own source-discovery quality.

Continue evaluating:

- Official project documentation.
- Standards organizations.
- Government and institutional publications.
- Original research publications.
- Canonical documentation.
- Official product release notes.
- First-party technical references.
- Source lineage.
- Canonical link relationships.
- Publisher attribution.

Avoid brittle benchmark-specific hardcoding.

Do not rely exclusively on a domain matching the subject's name.

An authoritative source can have a domain unrelated to the subject name.

For example, a technical standard may be published by a standards organization rather than a domain named after the technology.

Evaluate lightweight deterministic query transformations targeting:

- Official documentation.
- Primary publications.
- Relevant standards.
- Release announcements.
- Original specifications.

All expansions remain subject to the existing query budget.

Do not introduce unrestricted search loops.

Preserve conflicting evidence even when it comes from a less authoritative source.

Authority must remain a ranking signal, not an automatic truth guarantee.

## 14. Ranking-weight calibration

Continue REQ-RANK-005.

Construct a larger labelled dataset covering:

- Simple factual research.
- Technical documentation.
- Standards.
- Product versions.
- Release dates.
- Numerical facts.
- Multi-source comparisons.
- Current information.
- Historical information.
- Primary and secondary alternatives.
- Conflicting sources.
- Unanswerable questions.
- Incorrect source hints.
- Unavailable authoritative sources.

Use separate calibration and held-out sets.

Prevent overlap that leaks expected answers between evaluation partitions.

Record source snapshots and expected-evidence definitions where permitted.

Evaluate:

- Lexical relevance.
- Exact phrase relevance.
- Entity relevance.
- Version matching.
- Date relevance.
- Source authority.
- First-party source signals.
- Independent-source diversity.
- Coverage improvement.
- Contradiction preservation.

Distinguish retrieval failure from ranking failure.

A ranking system cannot select evidence that was never discovered.

Report both candidate-level and final-evidence metrics.

Avoid optimizing exclusively against one small historical benchmark.

Do not claim generalized source-quality improvements solely from the previous six- or eight-objective datasets.

## 15. Preserve compact evidence compatibility

Maintain the existing `dre-compact/1` representation.

Compact output remains opt-in.

The full canonical packet remains the default.

Do not change the canonical packet schema without explicit compatibility analysis and applicable authorization.

Ensure source-hint support, if admitted, preserves:

- Canonical evidence.
- Compact evidence.
- Citation mapping.
- Full provenance.
- Content integrity.
- Relevant publication dates.
- Contradictions.
- Unresolved required facts.
- Material limitations.
- Status semantics.
- Output-budget enforcement.

Do not duplicate full and compact evidence in the primary model's context.

Investigate the previously missed live bytes/3 reduction target, but do not sacrifice evidence quality merely to exceed 30%.

Record actual tokenizer measurements separately from conservative token estimates.

Do not shorten essential citations or remove meaningful qualifications.

## 16. Process-isolated extraction architecture

Implement the process-isolation phase proposed in ADR-0019.

The repository owner explicitly authorizes bounded worker-process isolation and enforceable resource controls.

Evaluate an architecture consisting of:

- Research orchestrator.
- Bounded extraction queue.
- Worker supervisor.
- Isolated parser workers.
- Resource accounting.
- Deadline propagation.
- Worker termination and replacement.
- Validated IPC results.

Prefer a reusable bounded worker pool if measurements demonstrate acceptable resource efficiency.

Evaluate the trade-offs between:

- One process per document.
- Reusable worker processes.
- Controlled worker recycling.
- Platform-native resource enforcement.

Preserve the lightweight baseline.

Do not require GPU hardware.

Do not introduce a distributed compute framework unless justified by demonstrated requirements.

Measure startup, scheduling, IPC, CPU and memory overhead.

## 17. Enforceable CPU-time controls

Complete the remaining applicable parts of REQ-BUD-004.

The previous cooperative CPU budget does not satisfy a hard resource-termination guarantee.

Implement enforceable CPU consumption limits for isolated parser work on supported platforms.

Account for:

- Per-worker CPU time.
- Per-document CPU allowance.
- Remaining per-request CPU allowance.
- Worker reuse.
- Concurrent extraction tasks.
- Deadline expiration.
- Cancellation.
- Process cleanup.
- Child-process cleanup.
- Worker replacement.

Do not rely solely on elapsed wall-clock time.

Clearly distinguish:

- Hard CPU enforcement.
- Cooperative CPU accounting.
- Hard wall-clock termination.
- Queue wait limits.

For each supported operating system, document the exact enforcement mechanism and its limitations.

Evaluate platform-appropriate facilities where available, including Unix process resource limits, Linux cgroups and Windows process or job-object controls.

Do not claim cross-platform hard enforcement unless it is actually implemented and tested on each claimed platform.

If a platform lacks the required enforcement mechanism, expose that limitation explicitly.

Do not silently downgrade strict resource-control requirements.

Keep unsupported strict-isolation modes unavailable rather than providing a false guarantee.

## 18. Enforceable memory controls

Introduce bounded memory consumption for isolated extraction workers.

Evaluate:

- Per-worker memory ceilings.
- Per-document input limits.
- Decompression limits.
- Parsed-output limits.
- IPC message limits.
- Queue-size limits.
- Global worker count.
- Total concurrent memory exposure.
- Worker recycling.
- Memory accumulation across documents.

Where supported, implement enforceable operating-system-level memory ceilings.

Do not describe ordinary Python allocation tracking as a hard memory limit.

When a worker exceeds its limit:

- Terminate or contain the worker.
- Release associated resources.
- Return an explicit extraction failure or limitation.
- Preserve the research deadline.
- Continue independent work when remaining budgets permit.

Do not allow repeated failed documents to cause unbounded worker restarts.

Use bounded restart policies.

Report platform-specific enforcement guarantees.

## 19. Worker isolation and security

A parser process is not automatically a security sandbox.

Evaluate and enforce the worker's capabilities.

Parser workers should not require:

- External network access.
- Provider credentials.
- User authentication tokens.
- Subscription credentials.
- Administrative privileges.
- Arbitrary access to repository files.
- Arbitrary access to user home directories.
- Unrestricted subprocess execution.

Pass only bounded document data and necessary metadata.

Use a minimal sanitized environment.

Avoid inherited sensitive file descriptors where applicable.

Treat worker output as untrusted until validated.

Use a bounded structured IPC format.

Do not deserialize untrusted executable objects.

Validate returned text length, provenance fields and result structure.

Document differences between process isolation, resource limits and security sandboxing.

Do not describe a process boundary as complete exploit containment.

Preserve SEC-005 and other applicable security requirements.

## 20. Worker lifecycle and cancellation

Verify:

- Worker startup.
- Successful extraction.
- Worker crashes.
- Malformed output.
- Queue saturation.
- CPU-budget exhaustion.
- Memory-limit exhaustion.
- Wall-clock expiration.
- Caller cancellation.
- Server shutdown.
- Child-process termination.
- Worker replacement.
- Repeated failure behavior.

Cancellation must release resources rather than merely abandon an awaitable.

Test cancellation while a deliberately slow parser is running.

Confirm the parser computation actually stops where hard enforcement is claimed.

Ensure worker processes do not survive shutdown unexpectedly.

Ensure failed tasks cannot hold concurrency slots indefinitely.

Add regression tests for discovered failures.

Use controlled synthetic fixtures for pathological CPU and memory tests.

Do not obtain or execute live malicious documents.

## 21. Secure HTML extraction migration

Begin with the existing HTML extraction path before enabling additional document formats.

Validate the process-isolated HTML parser against the existing thread-based implementation.

Compare:

- Extracted text.
- Evidence recall.
- Citation correctness.
- Numeric integrity.
- Content hashing.
- Backend latency.
- CPU consumption.
- Peak memory.
- Worker startup overhead.
- Warm-worker overhead.
- Cancellation behavior.

Preserve existing Trafilatura behavior where appropriate.

If parser isolation changes extraction quality, document and evaluate the difference.

Do not silently replace the established extraction algorithm with a materially different one.

Maintain a controlled compatibility path where needed.

The process-isolated mode must satisfy its declared security and resource guarantees before being presented as a verified hard-control mode.

## 22. Secure PDF extraction

Implement the applicable PDF portion of EXT-006 using the approved isolated extraction architecture.

Evaluate candidate parser libraries based on:

- Maintenance status.
- Dependency footprint.
- License compatibility.
- Security characteristics.
- Cross-platform support.
- Extraction accuracy.
- CPU consumption.
- Memory consumption.
- Page attribution.

Prefer static text extraction.

Do not require OCR or visual models in the baseline.

Scanned image-only documents may return explicit extraction limitations unless a separately justified optional extraction capability exists.

Preserve:

- Original source URL.
- Document content hash.
- Relevant publication metadata when available.
- Page numbers.
- Extracted passage provenance.
- Material numerical values.
- Units.
- Dates.
- Footnotes and qualifiers where relevant.

Validate:

- PDF signatures.
- Content types.
- File-size limits.
- Page-count limits.
- Output-size limits.
- Parser CPU limits.
- Parser memory limits.
- Wall-clock deadlines.

Do not execute embedded JavaScript.

Do not activate embedded files or document actions.

Do not follow external document links automatically.

Handle encrypted, malformed, unsupported and image-only PDFs through explicit status and limitations.

Do not claim complete extraction when only part of a document was processed.

## 23. Secure Office extraction

Implement the applicable Office portion of EXT-006.

Determine the required formats from the authoritative specification.

Prefer modern non-executable document formats where practical, including DOCX, XLSX and PPTX when required.

Evaluate legacy-format support separately.

Do not claim support for a format that has not been implemented and verified.

For ZIP-based Office containers, enforce:

- Archive entry-count limits.
- Total uncompressed-size limits.
- Per-entry size limits.
- Compression-ratio limits.
- Nested-container restrictions.
- Path-traversal prevention.
- XML parsing safety.
- Bounded text extraction.

Disable or avoid external entity resolution.

Do not execute:

- Macros.
- VBA.
- Embedded scripts.
- Spreadsheet formulas.
- Embedded executables.
- External relationships.
- Remote templates.
- Document actions.

For spreadsheet documents, distinguish stored cell values from formula expressions.

Do not present a stale cached formula result as independently recalculated.

Preserve sheet, cell, slide, section or other meaningful source-location information.

Document limitations in reading order, tables, charts and embedded objects.

Keep all parsers under the applicable CPU, memory and deadline controls.

## 24. Document-format detection and routing

Implement deterministic content-type routing.

Do not trust a filename extension alone.

Evaluate:

- HTTP content type.
- File signatures.
- Container structure.
- Supported-format policies.
- Contradictory content-type metadata.

Route only explicitly allowed document formats.

Reject unsupported, malformed or ambiguous inputs safely.

Do not automatically unpack arbitrary archives.

Do not permit executable formats merely because they contain extractable text.

Preserve download and decompression ceilings.

Record the actual extraction method and any fallback.

If extraction fails and a search snippet is used, retain the snippet-only disclosure.

## 25. Document evidence provenance

Document extraction must integrate with existing evidence contracts.

Preserve source-level and passage-level provenance.

Where appropriate, support references to:

- PDF pages.
- Office document sections.
- Spreadsheet sheets and cells.
- Presentation slides.
- Document tables.

Any necessary metadata extension must be backward-compatible and justified by the approved document-extraction work.

Use explicit schema and compatibility documentation.

Do not silently repurpose existing fields.

Preserve canonical evidence integrity.

Ensure compact evidence retains materially useful source-location information.

Do not burden model-facing evidence with unnecessary parser internals.

## 26. Extraction and isolation acceptance tests

Create deterministic fixtures covering:

- Normal HTML.
- Normal PDF.
- Normal supported Office formats.
- Multi-page documents.
- Numerical tables.
- Version-specific facts.
- Relevant footnotes.
- Negations and qualifications.
- Malformed documents.
- Unsupported document types.
- Oversized inputs.
- Excessive decompression.
- Excessive output.
- Slow parsing.
- Excessive CPU consumption.
- Excessive memory consumption.
- Parser crashes.
- Cancellation.
- Worker cleanup.

Use generated or appropriately licensed test documents.

Do not rely on external copyrighted document corpora without permission.

Verify:

- Correct extraction.
- Source attribution.
- Page or section attribution.
- Numeric integrity.
- Resource enforcement.
- Failure containment.
- Explicit limitations.
- No network access from workers where such isolation is claimed.

Execute cross-platform CI where supported.

Do not mark hard resource-control requirements VERIFIED until enforcement tests actually demonstrate the claimed guarantees.

## 27. Resource-efficiency benchmarks

Benchmark the isolated extraction system against the v0.3 reference.

Measure separately:

- Cold-worker startup.
- Warm-worker extraction.
- Queue overhead.
- IPC overhead.
- HTML extraction latency.
- PDF extraction latency.
- Office extraction latency.
- CPU time.
- Peak worker memory.
- Total process memory.
- Cancellation latency.
- Worker replacement latency.
- Concurrent throughput.
- Failure recovery.

Distinguish backend performance from primary-model inference consumption.

Set provisional engineering targets based on measured reference behavior.

Avoid imposing unsupported universal latency thresholds across different document sizes.

Report overhead openly.

Do not weaken resource isolation merely to obtain more favorable benchmark figures.

Where safety and efficiency conflict, document the trade-off.

## 28. Cache and evidence archive compatibility

Preserve v0.3 cache improvements.

Review cache keys and stored metadata for:

- Source-hint variations.
- Extraction method.
- Parser version.
- Document format.
- Resource-limit policy.
- Representation version.
- Tenant scope.
- Freshness.
- Partial extraction.

Prevent incompatible cached extraction results from being reused incorrectly.

Do not allow a document extracted under weaker resource controls to satisfy a stricter processing guarantee without appropriate validation.

Preserve bounded negative caching.

Do not cache a terminated or incomplete extraction as a complete successful extraction.

Review canonical evidence archives for document-size implications.

Maintain:

- Per-client isolation.
- Bounded storage.
- Expiration.
- Cleanup.
- Restart behavior.
- Safe file permissions.

Do not introduce an unbounded document archive.

## 29. Security and distributed-control progression

Continue reviewing the outstanding security requirements, including REQ-SEC-012.

Prioritize security issues introduced or affected by source hints and isolated workers.

Evaluate a future production path for:

- OAuth/OIDC.
- Per-client identity.
- Token expiry.
- Authorization.
- Persistent quotas.
- Distributed rate limiting.
- Shared concurrency accounting.
- Audit retention.
- Audit integrity.
- Resource isolation.
- Reverse-proxy deployment.

Do not force an external distributed infrastructure dependency into the lightweight baseline.

Use optional components where appropriate.

Implement independently verifiable improvements when feasible.

Do not expose DRE publicly.

Do not represent basic static-token access controls as production-grade multi-tenant security.

Do not claim process isolation alone makes public deployment safe.

## 30. Bounded inference authorization

The repository owner authorizes a further actual Claude Code pilot only after source-discovery improvements have passed deterministic validation.

Use existing authenticated Claude Code access only.

Do not:

- Configure paid API access.
- Obtain additional API keys.
- Enable overages.
- Increase subscription charges.
- Purchase external services.
- Transfer subscription credentials into GitHub Actions.
- Launch uncontrolled recursive inference sessions.
- Circumvent account limits.

Verify the authentication and billing mode before inference begins.

Stop if additional charges cannot be ruled out or existing included usage becomes unavailable.

Begin with three matched objectives.

Expand only when justified.

Maximum authorization for this directive:

- Twelve distinct matched objectives.
- Thirty-six model-driven sessions in total, including probes and failure-handling sessions.

Prefer substantially fewer sessions if the required findings can be obtained with a smaller workload.

If authorization or access is uncertain, report the blocker and continue deterministic engineering work.

## 31. Model-driven comparison design

Prioritize a comparison that isolates the effect of source discovery rather than repeating every previous benchmark condition.

Suggested conditions:

### A — Conventional research

Primary-model-controlled search and fetch tools.

### Bc — Existing compact DRE

The validated v0.3 compact representation with existing discovery.

### Bcs — Improved compact DRE

The same compact representation with verified source-discovery improvements and, where admitted, optional source hints.

The principal new comparison is Bc versus Bcs.

Ensure the conventional baseline remains fair.

Where possible, use identical captured-source evidence to isolate ranking and discovery effects.

Include controlled live objectives to evaluate real retrieval variability.

Use identical:

- Model.
- Model configuration.
- Prompt.
- Research objectives.
- Available source corpus or provider.
- Answer requirements.
- Citation requirements.
- Retrieval constraints.
- Evaluation criteria.

Use clean independent sessions.

Randomize or alternate execution order.

Account for prompt-cache behavior.

Do not manually provide the DRE condition with hidden answer-bearing hints unavailable to the conventional condition.

For source-hint tests, measure whether the host can independently generate useful hints as part of the ordinary research invocation.

Record whether hints were provided, used, rejected or unavailable.

Do not increase research budgets without clearly separating that experimental condition.

## 32. Measure first-call effectiveness in the actual host

Record:

- Primary-source citation quality.
- First-call answerability.
- Number of DRE invocations.
- Number of follow-up invocations.
- Reason for follow-up research where observable.
- Inference rounds.
- Required-fact coverage.
- Final-answer correctness.
- Citation grounding.
- Appropriate abstention.
- Actual input-token categories.
- Actual output tokens.
- Tool-result size.
- End-to-end duration.
- Backend duration.
- Estimated cost.

Separate observed follow-up behavior from inferred reasons.

Do not claim access to hidden model reasoning.

Classify metrics as:

- MEASURED
- COMPUTED
- ESTIMATED
- UNAVAILABLE

Preserve raw sanitized records.

Do not fabricate inaccessible telemetry.

Do not equate estimated API pricing with actual subscription billing.

## 33. Inference efficiency acceptance

The preferred v0.4 outcome is improved source quality with fewer avoidable follow-up calls.

Provisional evaluation objectives:

- Maintain answer correctness.
- Maintain grounded citations.
- Improve expected primary-source inclusion.
- Improve first-call evidence sufficiency.
- Preserve the ordinary one-tool-call research path.
- Reduce avoidable repeated research.
- Reduce cache-creation input where possible.
- Reduce cumulative input tokens.
- Maintain or improve end-to-end latency.
- Improve estimated cost relative to the existing compact baseline.

Do not claim actual financial savings without billing evidence.

Do not claim success solely from improved source-hint recall if inference consumption increases materially.

Likewise, do not claim efficiency success if answer quality or evidence integrity deteriorates.

Report unfavorable results.

Keep source hints optional even if admitted.

Do not change the default evidence representation.

## 34. Benchmark validity and reproducibility

Preserve REG-019 and the established benchmark outcome classifications:

- VALID_PASS
- VALID_TARGET_MISS
- INVALID_ENVIRONMENT
- INCOMPLETE
- EXECUTION_FAILURE

Every benchmark must establish that usable measurements exist.

Invalid or incomplete runs must not satisfy verification gates.

Preserve diagnostic artifacts from failed runs.

Do not omit unsuccessful measurements from aggregate reports without explicit classification and explanation.

Separate:

- Calibration results.
- Held-out evaluation.
- Captured-source benchmarks.
- Live benchmarks.
- Simulated inference.
- Actual model-driven inference.
- Resource-isolation tests.

Record exact commits and workflow references.

Do not claim that an unrelated passing CI run verifies a different code revision.

## 35. Continue optional-capability admission policy

Continue keeping heavyweight optional components disabled by default:

- Crawl4AI.
- Browser rendering.
- Semantic embedding models.
- Neural ranking.
- LLMLingua.
- Generative summarization.

Secure static PDF and Office extraction is authorized and should not be confused with browser or auxiliary-model admission.

Evaluate optional capabilities only where they demonstrate measurable net benefit.

Do not introduce another generative model into the deterministic baseline.

Do not introduce a mandatory GPU dependency.

Baseline C remains deferred until a justified optional capability is available for fair evaluation.

## 36. GitHub Actions First

Continue using GitHub Actions as the authoritative automated validation environment for:

- Builds.
- Packaging.
- Rendering.
- Unit testing.
- Integration testing.
- Security scanning.
- MCP compliance.
- Document extraction.
- Worker resource enforcement.
- Cross-platform compatibility.
- Load testing.
- Deterministic benchmarks.
- Documentation validation.

Local execution remains appropriate for lightweight diagnostics and the explicitly authorized bounded Claude Code pilot.

Do not perform substantial automated workloads locally merely for convenience.

Do not add paid inference credentials to CI.

Use controlled fixtures and privately operated services for intensive security and resource testing.

Do not conduct unrestricted stress testing against public websites.

## 37. Continuous documentation and README governance

Update README.md alongside every relevant implementation change.

Document:

- Merged v0.3 baseline.
- v0.4 development status.
- Source-discovery architecture.
- Source-hint experimental findings.
- Source-hint contract, if admitted.
- Compatibility.
- Security boundaries.
- Worker-process architecture.
- CPU enforcement by platform.
- Memory enforcement by platform.
- Supported document formats.
- Extraction limitations.
- Compact evidence.
- Benchmark validity.
- Actual model-driven results.
- Known limitations.
- Licensing status.
- Development roadmap.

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

Preserve historical measurements.

Maintain accurate mandatory and optional requirement classifications.

Keep CLAUDE.md and AGENTS.md consistent.

Do not mark a capability VERIFIED merely because code exists.

Do not describe cooperative limits as hard enforcement.

Do not describe planned format support as implemented extraction.

## 38. Repository integrity

Investigate unexpected worktree changes before incorporation.

Inspect exact diffs.

Establish provenance and authorization where possible.

Do not silently commit unexplained modifications.

Do not overwrite or discard unrelated user work.

Avoid installing project dependencies into the system Python environment.

Use the repository's established isolated dependency-management workflow.

If accidental environment changes occur, document and safely reconcile them.

Maintain reproducible build configuration.

## 39. Licensing and release restrictions

The repository owner continues to defer project licensing.

Do not select or add a project license.

Preserve the existing dependency-license assessment.

Review new parser and resource-isolation dependencies for licensing compatibility.

Do not introduce dependencies whose redistribution obligations conflict with undecided project licensing without documenting the issue.

Keep licensing-dependent release requirements BLOCKED.

Do not:

- Tag a public release.
- Publish packages.
- Publish container images.
- Distribute release artifacts publicly.
- Deploy DRE publicly.

Authorization to merge development PRs is not authorization to release or deploy the project.

## 40. Required completion report

Provide a completion report containing:

1. Sequential merge confirmation for PRs #6–#12.
2. Resulting main commits.
3. Post-merge GitHub Actions results.
4. Requirement-count reconciliation.
5. New feature branches and PRs.
6. Source-hint experimental design.
7. Source-hint benchmark outcomes.
8. Conditional contract-admission decision.
9. Contract and compatibility details, if admitted.
10. Source-hint security verification.
11. Deterministic authoritative source-discovery results.
12. Ranking calibration and held-out evaluation.
13. First-call evidence sufficiency measurements.
14. Compact evidence compatibility.
15. Process-isolation architecture.
16. CPU enforcement mechanisms by platform.
17. Memory enforcement mechanisms by platform.
18. Cooperative versus hard resource guarantees.
19. Worker lifecycle and cancellation results.
20. HTML extraction migration results.
21. Implemented PDF extraction capabilities.
22. Implemented Office extraction capabilities.
23. Unsupported formats and extraction limitations.
24. Parser security and containment results.
25. Resource-efficiency benchmark results.
26. Actual Claude Code sessions executed.
27. Inference authorization compliance.
28. Conventional versus existing compact versus improved compact comparison.
29. Primary-source citation results.
30. Actual token measurements.
31. Estimated cost interpretation.
32. Load and reliability results.
33. Updated mandatory and optional requirement counts.
34. GitHub Actions run references.
35. Remaining defects, limitations, deviations and blockers.
36. Unexpected repository or environment changes.
37. Confirmation of no paid API usage, license selection, publication or deployment.
38. Recommended next engineering priorities.

Distinguish completed work from partial implementation and planning.

Do not hide failed runs, missed targets, unsupported platforms or negative results.

## 41. Execution order

Proceed in the following order unless documented dependencies require an adjustment:

1. Verify and sequentially merge PRs #6–#12.
2. Establish validated v0.3 main.
3. Reconcile requirement counts.
4. Execute source-hint benchmark experiments.
5. Improve deterministic authoritative source discovery.
6. Calibrate ranking and evaluate held-out datasets.
7. Admit the optional source-hint contract only if the evaluation gate is satisfied.
8. Verify security and backward compatibility.
9. Implement process-isolated HTML extraction.
10. Implement enforceable CPU and memory controls.
11. Verify worker termination, cancellation and cleanup.
12. Implement secure PDF extraction.
13. Implement secure Office extraction.
14. Run extraction and resource-efficiency benchmarks.
15. Conduct the bounded model-driven pilot after source-discovery validation.
16. Analyze first-call effectiveness and actual inference results.
17. Continue mandatory security and reliability work.
18. Update all engineering records.
19. Submit focused PRs for owner review.

Independent workstreams may proceed in parallel where they do not compromise traceability, safety or verification.

Do not stop after producing another conceptual plan.

If a task is blocked, document the exact blocker and continue independent authorized work.

Preserve the single-tool architecture, deterministic execution, portability, evidence integrity, backward compatibility, resource efficiency and security.

Measure first. Optimize second. Add complexity only when justified.

Begin execution now.
