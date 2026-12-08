# DRE-MCP — v0.5 ENGINEERING CONVERGENCE AND v1.0 READINESS DIRECTIVE

Persisted verbatim on 2026-12-07 from the repository owner's handoff. It supplements, and does
not replace, MASTER_SPECIFICATION, DAY_ONE_DIRECTIVE, README_GOVERNANCE, V03_DIRECTIVE and
V04_DIRECTIVE. Where it imposes a stricter authorization boundary, the stricter boundary applies.
Outstanding mandatory requirements are tracked in `v1_readiness.yaml` (generated view:
`V1_READINESS.md`). The only edit is formatting: the one bare URL is wrapped in angle brackets
for the markdown linter.

## 1. Repository-owner authorization

The repository owner has reviewed the v0.4 completion report and independent GitHub verification.

The following actions are explicitly authorized:

- Sequential merging of PRs #13 through #20 after final verification and benchmark reconciliation.
- Strict Linux resource isolation.
- Preservation of portable cross-platform operation.
- Parser sandboxing.
- Optional OAuth/OIDC authentication and authorization.
- Optional shared resource-control infrastructure.
- Continued implementation and verification of outstanding mandatory requirements.
- Engineering convergence toward v1.0 technical readiness.

The following remain unauthorized:

- Any additional model-driven inference testing until billing settings are personally verified by the repository owner.
- Additional paid API usage.
- New paid services.
- Usage-credit purchases.
- Additional subscription charges.
- Introduction of external credentials without approval.
- Selecting or applying a project license.
- Publishing packages or container images.
- Public software releases.
- Public deployment.

All original master specifications, architectural invariants, mandatory requirements, GitHub Actions First obligations, continuous README governance and requirement traceability requirements remain active.

This directive supplements previous directives.

Where this directive imposes a stricter authorization boundary, the stricter boundary takes precedence.

## 2. Engineering convergence policy

DRE-MCP is transitioning from feature construction to engineering completion.

Prioritize closure of outstanding mandatory requirements.

Do not expand the project's scope merely because additional capabilities are technically possible.

Every proposed implementation must satisfy at least one of the following:

1. Closes an outstanding mandatory requirement.
2. Corrects a demonstrated defect.
3. Addresses a documented security or reliability risk.
4. Demonstrably improves the combined research-engine and primary-model system.
5. Is necessary for reproducible installation, interoperability or verification.

Otherwise, defer it.

Establish a feature freeze on nonessential functionality.

Keep heavyweight optional AI capabilities disabled.

Do not introduce unnecessary dependencies, architectural layers or operational infrastructure.

The objective is a reliable, portable, efficient research coprocessor—not an indefinitely expanding research platform.

## 3. Preserve the original architectural objective

DRE-MCP remains a standalone, deterministic, transport-independent research engine.

The primary intelligent model remains responsible for:

- Deciding whether research is necessary.
- Defining research objectives.
- Reasoning over evidence.
- Generating the final answer.

DRE remains responsible for:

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

The normal research operation must continue to expose one MCP super tool:

`dre_web_research`

Maintain support for:

- MCP stdio.
- MCP Streamable HTTP.
- REST.
- Python SDK.
- CLI.
- Conventional software integrations.

Preserve the canonical evidence contract and the opt-in compact representation.

Do not introduce an internal generative reasoning agent.

Do not require a GPU.

Do not transform DRE into an autonomous multi-agent research framework.

## 4. Reconcile the v0.4 benchmark discrepancy

An independent review retrieved all sixteen cited GitHub Actions workflow outcomes.

The following discrepancy was identified:

PR #17 benchmark run:

<https://github.com/dlroqa/Super/actions/runs/47667560204>

The `live-discovery` job failed.

The completion report disclosed environmental search-provider failures but also stated that every PR's latest push was fully valid.

Reconcile these statements before merging the affected PR.

Determine:

- Whether a newer successful benchmark run exists.
- Whether the cited run corresponds to the current reviewed head.
- Whether a subsequent run provides valid replacement evidence.
- Whether the failure affects mandatory verification requirements.

If necessary, execute a new valid benchmark using an authorized workflow trigger.

Do not classify the failed run as successful.

Do not remove its historical record.

If permissions prevent rerunning the workflow, document the exact blocker and identify the repository-owner action required.

Continue independent authorized work where possible.

Also verify PR #13's latest applicable CI and documentation results, which were not included in the completion report.

## 5. Sequentially merge the authorized v0.4 PR stack

Independently reviewed heads:

- PR #13: 8cdcede
- PR #14: 2b78d9a
- PR #15: 539f668
- PR #16: e318fea
- PR #17: 160a897
- PR #18: 13bf92b
- PR #19: 11f482a
- PR #20: ba9fc38

Before merging each PR:

1. Verify its current head.
2. Inspect changes since the reviewed commit.
3. Confirm applicable required checks pass.
4. Confirm valid benchmark evidence where required.
5. Confirm the stacked dependency.
6. Confirm no unresolved critical defects.
7. Confirm no unauthorized changes.
8. Confirm compatibility with existing architecture and governance.

Merge in dependency order:

13 → 14 → 15 → 16 → 17 → 18 → 19 → 20.

Prefer a history-preserving merge strategy where supported.

After each merge:

- Verify the resulting main branch.
- Check the next PR's base and head.
- Retarget or synchronize the dependent PR where necessary.
- Inspect the resulting diff.
- Prevent duplicate or omitted commits.
- Revalidate applicable checks.

Do not delete parent branches while dependent PRs require them.

Do not bypass branch protection.

Do not assume that inability to inspect branch-protection settings means no protections exist.

If a failed required check, conflict or unresolved material defect is encountered, stop the affected merge and resolve it through normal verification.

After completing the stack:

- Synchronize main.
- Record all merge commits.
- Verify applicable post-merge CI.
- Confirm the final main tree contains the complete validated v0.4 implementation.
- Update README.md and engineering records.
- Establish merged v0.4 as the authoritative development baseline.

This merge is acceptance of a pre-release engineering milestone, not authorization to publish or deploy.

## 6. Establish a finite mandatory-requirement closure register

The v0.4 completion report states:

Mandatory requirements: 131.

- VERIFIED: 120.
- IMPLEMENTED: 3.
- IN_PROGRESS: 6.
- NOT_STARTED: 1.
- BLOCKED: 1.

Optional requirements: 8.

Retrieve the authoritative traceability records and independently reconcile these counts.

Create or update a dedicated v1.0 readiness register containing every outstanding mandatory requirement.

For each requirement, record:

- Stable requirement ID.
- Exact authoritative requirement text.
- Current status.
- Existing implementation.
- Missing functionality.
- Missing verification evidence.
- Security implications.
- Dependencies.
- Proposed closure implementation.
- Acceptance tests.
- Required platforms.
- GitHub Actions verification method.
- Owner decision dependencies.
- Remaining blockers.

Do not infer missing requirement definitions from abbreviated IDs.

Read their authoritative specification text.

Reconcile REQ-DISC-001, REQ-DISC-002 and REQ-DISC-003 against their originating authorized directive.

Do not silently remove, weaken or reclassify requirements.

The closure register must distinguish:

- Implementation remaining.
- Verification remaining.
- Environmental blockers.
- Owner-decision blockers.
- Release authorization blockers.

## 7. Establish focused convergence branches

Create focused branches from validated main.

Suggested workstreams:

- feature/v05-requirement-closure
- feature/v05-authoritative-retrieval
- feature/v05-strict-linux-isolation
- feature/v05-parser-sandbox
- feature/v05-auth-oidc
- feature/v05-shared-controls
- feature/v05-release-readiness

Adjust branch organization only when implementation dependencies justify it.

Avoid unnecessary PR fragmentation.

Avoid oversized PRs that combine unrelated security and behavior changes.

Authorization to merge PRs #13–#20 does not authorize merging newly created PRs.

Leave new PRs open for owner review.

## 8. Explicitly suspend model-driven inference

The repository owner has not yet verified additional paid usage settings.

Therefore:

- Do not execute the prepared v0.4 inference pilot.
- Do not execute another model-driven benchmark.
- Do not run nested Claude Code inference sessions for experimentation.
- Do not initiate paid API requests.
- Do not configure new API credentials.
- Do not purchase usage credits.
- Do not enable additional usage.

The prepared six-session v0.4 pilot remains BLOCKED.

Preserve:

- HOST_PILOT_V04.md.
- Its benchmark design.
- Its objective definitions.
- Its planned comparison conditions.
- Its authorization limits.

Do not report model-driven interoperability or efficiency results for sessions that have not occurred.

The existing development interaction with Claude Code is not authorization to initiate additional benchmark inference sessions.

Continue all independent deterministic engineering work.

Only a subsequent explicit repository-owner confirmation of billing settings and inference authorization may unblock the pilot.

## 9. Preserve existing inference benchmarks

The v0.3 pilot remains the latest completed actual model-driven comparison.

Preserve its results:

| Metric | Conventional | DRE full | DRE compact |
|---|---:|---:|---:|
| Correct answers | 6/6 | 6/6 | 6/6 |
| Primary-source citations | 6/6 | 5/6 | 5/6 |
| Grounded citations | 6/6 | 6/6 | 6/6 |
| Median tool calls | 2 | 1 | 1 |
| Median inference rounds | 3 | 2 | 2 |
| Total input tokens | 76,909 | 71,644 | 67,558 |
| Cache-creation tokens | 24,369 | 30,083 | 24,002 |
| Output tokens | 3,236 | 3,391 | 3,227 |
| Median duration | 6,150 ms | 5,250 ms | 4,925 ms |
| Estimated cost | $0.1352 | $0.1584 | $0.1327 |

Do not represent these measurements as v0.4 or v0.5 results.

Do not overwrite historical benchmark records.

Do not claim actual financial savings.

Continue distinguishing measured, computed, estimated and unavailable metrics.

## 10. Improve authoritative retrieval within quick-mode budgets

The v0.4 experiments established that authoritative source discovery remains deficient in quick mode.

Previous live primary-source inclusion:

- Existing discovery: 1/6.
- Domain hints: 2/6.
- Authoritative discovery: 1/6.
- Combined domain hints and discovery: 3/6.
- Oracle URL diagnostics: 5/6.

Held-out quick-mode fixture improvement was zero for the non-oracle experimental conditions.

Therefore, the public source-hint extension remains unadmitted.

Do not introduce a public source-hint field under this directive.

Continue lightweight deterministic retrieval improvements using the existing public contract.

Investigate:

- Candidate discovery.
- Search formulation.
- Search-result quality.
- Candidate prioritization.
- Primary-source detection.
- Allocation of existing page-fetch slots.
- Search-result diversity.
- First-call evidence sufficiency.
- Source relevance.
- Authority signals.

Do not increase the default quick-mode query or fetch budget simply to improve benchmark recall.

Evaluate whether an existing fetch slot can be preferentially allocated to a sufficiently strong authoritative candidate.

Preserve independent corroboration where materially necessary.

Authority is a relevance signal, not proof of correctness.

Do not suppress contradictory evidence.

## 11. Establish real-world retrieval evaluation snapshots

The current ranking-calibration dataset is synthetic and single-author.

Create a reproducible, appropriately sourced evaluation corpus using real search-result snapshots.

Include:

- Technical documentation.
- Official specifications.
- Standards organizations.
- Government publications.
- Research publications.
- Software release announcements.
- Product documentation.
- Historical questions.
- Numerical facts.
- Version-specific facts.
- Unanswerable questions.
- Conflicting sources.
- Secondary-source alternatives.
- Misleading search snippets.

Separate:

- Calibration.
- Held-out validation.
- Regression testing.

Avoid leakage between partitions.

Record search-result order, URLs, source metadata and acquisition dates.

Respect source terms, copyright and applicable retention restrictions.

Prefer storing necessary metadata, hashes and appropriately reusable excerpts rather than indiscriminately committing complete third-party documents.

Do not publish restricted content in the public repository.

Document the provenance and reuse conditions of the evaluation materials.

Use deterministic replay where practical.

Measure candidate-level and final-packet performance separately.

## 12. Resolve incorrect COMPLETE classifications

The v0.4 report states that incorrect COMPLETE outcomes still occur where primary sources cannot be discovered.

Investigate the precise failure conditions.

Do not automatically classify every absence of a primary source as incomplete.

Instead, define completion in relation to:

- Explicit required facts.
- User-specified source requirements.
- Material evidence quality.
- Required corroboration.
- Unresolved contradictions.
- Coverage confidence.
- Research limitations.

If authoritative evidence is explicitly required but unavailable, the result must disclose that deficiency.

A secondary source may be sufficient for some objectives.

Do not misrepresent source authority.

Add regression cases covering:

- Missing authoritative sources.
- Relevant but insufficient secondary sources.
- Conflicting authoritative sources.
- Question echoes.
- Absence statements.
- Irrelevant numerical matches.
- Unsupported required-fact resolution.
- Incorrect completion classifications.

Maintain explicit PARTIAL and INSUFFICIENT_EVIDENCE outcomes.

Do not optimize for COMPLETE rates at the expense of truthful coverage reporting.

## 13. Preserve ranking calibration integrity

REQ-RANK-005 was reported VERIFIED after calibration work, while the default ranking weights remained unchanged because the candidate weights regressed engine-level performance.

Verify that the requirement's authoritative acceptance criteria support this classification.

Distinguish:

- Completion of calibration methodology.
- Demonstrated ranking improvement.
- Adoption of new production weights.

A completed calibration experiment can be valid even when the existing weights remain preferable.

Do not claim that experimental weights improved the production engine when they were not adopted.

Continue using held-out evaluation.

Do not introduce benchmark-specific hardcoding.

## 14. Adopt explicit execution-security profiles

Implement a clearly documented distinction between:

### Portable profile

Preserves cross-platform operation.

May use:

- Cooperative CPU accounting.
- Process-isolated extraction.
- Hard wall-clock termination.
- Platform-supported resource controls.
- Bounded queues.
- Bounded concurrency.

Document the actual guarantees on Linux, macOS and Windows separately.

### Strict Linux profile

Provides explicitly verified operating-system-enforced isolation and resource controls.

Strict mode must fail closed when mandatory protections are unavailable.

Do not silently downgrade strict mode to the portable profile.

The strict profile is initially Linux-specific.

Preserve portable operation on macOS and Windows.

Do not claim equivalent enforcement across all platforms.

Record the precise supported environments, kernel requirements, container restrictions and privileges.

## 15. Complete strict Linux CPU enforcement

The current implementation provides:

- Cooperative per-request CPU budgeting.
- Linux per-document RLIMIT_CPU.
- Hard wall-clock termination.
- Process-isolated parsing.

These do not yet establish a hard whole-request CPU guarantee.

Evaluate the authoritative BUD-004 requirement.

Implement an enforceable strategy covering applicable CPU-intensive request stages.

Consider:

- Worker-process supervision.
- Per-task CPU limits.
- Aggregate per-request CPU accounting.
- Per-request or worker-group isolation.
- Linux cgroup v2 controls.
- Kernel process resource limits.
- Supervisor-driven termination.
- Remaining-budget propagation.
- Bounded worker replacement.

Distinguish CPU bandwidth controls from accumulated CPU-time limits.

A cgroup CPU quota regulates execution rate; it does not by itself enforce a finite cumulative CPU-time allowance.

Do not describe measured CPU usage followed by periodic checks as an exact hard cutoff without documenting enforcement latency and possible overshoot.

Define and measure the maximum permitted overshoot.

Account for parsing, ranking, deduplication, compression and serialization as required by the authoritative specification.

Use synthetic pathological workloads to verify termination.

If a hard whole-request guarantee cannot be established, retain the appropriate IN_PROGRESS status and document the precise missing enforcement.

## 16. Complete strict Linux memory enforcement

Implement explicit resource ceilings for the strict profile.

Evaluate:

- Per-worker memory limits.
- Aggregate request memory limits.
- Total service memory limits.
- Worker-pool size.
- Queue capacity.
- Input size.
- Decompressed size.
- IPC frame size.
- Parsed-output size.
- Cache memory.
- Archive storage.

Distinguish:

- Virtual address-space limits.
- Resident-memory usage.
- Process-group memory consumption.
- Kernel-enforced aggregate memory ceilings.

Do not describe RLIMIT_AS as equivalent to a complete service-level memory limit.

Where appropriate, evaluate Linux cgroup memory controls.

Verify behavior when memory ceilings are reached.

Ensure resource exhaustion:

- Does not silently terminate unrelated clients where avoidable.
- Produces an explicit bounded failure.
- Releases worker resources.
- Does not cause uncontrolled restart loops.
- Preserves audit and telemetry correctness.

Document shared-runtime limitations.

Do not require privileged host configuration for ordinary portable operation.

## 17. Implement parser sandboxing

The repository owner authorizes parser sandboxing.

Existing process isolation is not a complete sandbox.

Evaluate a practical Linux security boundary using appropriate combinations of:

- Restricted process credentials.
- No-new-privileges.
- System-call restrictions.
- Seccomp.
- Filesystem isolation.
- Mount namespaces where supported.
- Network namespaces where supported.
- Read-only filesystems.
- Minimal temporary storage.
- Sanitized environment.
- Restricted inherited descriptors.
- Resource limits.

Choose the smallest enforceable architecture that satisfies the threat model.

Do not introduce a complex sandbox framework merely because it exists.

Do not require root privileges in normal operation.

Do not grant broad container capabilities to make sandbox tests pass.

Do not use privileged containers as the default deployment model.

If the host or container environment cannot provide the required security boundary, strict mode must fail closed.

Document unsupported environments.

## 18. Verify actual sandbox boundaries

Test controlled attempts by isolated workers to:

- Open unauthorized files.
- Access user-home directories.
- Read repository secrets.
- Access environment credentials.
- Create outbound network connections.
- Access loopback services.
- Access cloud-metadata destinations.
- Spawn unauthorized child processes.
- Write outside permitted temporary storage.
- Exceed CPU limits.
- Exceed memory limits.
- Survive cancellation.
- Survive server shutdown.

Use synthetic fixtures and controlled test probes.

Do not retrieve or execute live malicious documents.

Do not claim security guarantees beyond those actually enforced and tested.

Distinguish application-level restrictions from OS-enforced restrictions.

Verify that worker output remains bounded and untrusted.

Preserve JSON-based IPC and avoid executable deserialization.

## 19. Resolve browser-related mandatory requirements accurately

The baseline does not use browser rendering.

SEC-005 or related browser-isolation requirements must be interpreted according to their exact authoritative wording.

Determine whether each requirement:

- Applies unconditionally.
- Applies only when browser rendering is enabled.
- Requires an implemented admission gate.
- Requires a verified browser sandbox even while browser functionality is disabled.

Do not silently mark mandatory browser security requirements complete merely because no browser is currently enabled.

Do not enable browser rendering solely to make a traceability row appear complete.

Where a requirement is genuinely conditional, document the condition and verify that the disabled capability cannot be activated unsafely.

If the original specification requires more, preserve that outstanding status and identify the required implementation.

Any proposed requirement reclassification requires explicit justification and owner approval.

Keep Crawl4AI and unrestricted browser rendering disabled by default.

## 20. Expand parser security and fuzz testing

Extend controlled security validation for:

- HTML.
- PDF.
- DOCX.
- XLSX.
- PPTX.

Test:

- Malformed structures.
- Invalid encoding.
- Excessive nesting.
- Oversized inputs.
- Decompression bombs.
- ZIP path traversal.
- XML entity attacks.
- Invalid relationship targets.
- Encrypted documents.
- Unsupported formats.
- Excessive output.
- CPU-intensive documents.
- Memory-intensive documents.
- Parser crashes.
- Resource cleanup.

Use bounded deterministic fuzz seeds.

Preserve reproducibility.

Store failing cases or safe minimized reproductions where permitted.

Do not run uncontrolled fuzz workloads against public services.

Do not execute embedded scripts, macros, formulas, document actions or external relationships.

Record the supported document-format matrix.

Expand real-world document validation using appropriately licensed or public-domain materials.

Distinguish generated fixture performance from real-document performance.

## 21. Preserve document intelligence and provenance

Maintain verified static extraction capabilities for:

- HTML.
- PDF.
- DOCX.
- XLSX.
- PPTX.

Preserve page, section, sheet and slide attribution.

Verify:

- Canonical evidence compatibility.
- Compact evidence compatibility.
- Locator accuracy.
- Cache consistency.
- Numerical integrity.
- Partial extraction disclosures.
- Unsupported-format handling.
- Resource-limit failure handling.

Do not claim spreadsheet formulas were evaluated.

Do not introduce macro execution.

Do not enable OCR by default.

Do not introduce a visual document model.

Do not expand to additional document formats unless required by the authoritative specification or justified by demonstrated need.

## 22. Implement optional OAuth/OIDC architecture

The repository owner authorizes optional OAuth/OIDC authentication and authorization.

Preserve existing local stdio operation and lightweight static-token integrations.

Do not require an external identity provider for ordinary local use.

Evaluate standards-compliant resource-server integration with a configurable external authorization or identity service.

Do not build a custom identity provider unless the authoritative requirements explicitly justify it.

Use established, maintained libraries where appropriate.

Define:

- Trusted issuers.
- Audience validation.
- Signature validation.
- Allowed algorithms.
- Token expiration.
- Not-before handling.
- Clock skew.
- Key rotation.
- JWKS retrieval.
- Client identity.
- Scope enforcement.
- Authorization policy.
- Tenant mapping.

Do not accept unsigned tokens.

Do not trust token claims without validation.

Do not treat identity authentication as sufficient authorization.

Do not use OAuth access tokens as unrestricted administrative credentials.

Preserve compatibility with the applicable MCP authorization specification.

Verify the current protocol requirements against authoritative documentation.

## 23. Secure authorization-service discovery

Treat configured authorization endpoints and issuer metadata as security-sensitive inputs.

Prevent authorization-related SSRF and uncontrolled network discovery.

Do not allow ordinary clients to select arbitrary trusted issuers.

Bound:

- Metadata requests.
- JWKS requests.
- Redirects.
- Request timeouts.
- Response sizes.
- Key counts.
- Cache lifetimes.
- Retry behavior.

Restrict network destinations according to the operator-approved trust configuration.

Protect against algorithm-confusion and key-confusion errors.

Do not include access tokens in URLs or logs.

Do not expose credentials through error messages.

Test token expiry, invalid audiences, invalid signatures, untrusted issuers and key rotation.

Use local, controlled identity-provider fixtures or test services.

Do not purchase or configure a commercial identity service.

Do not require personal credentials.

## 24. Implement tenant-aware authorization

Ensure authenticated client identity maps to an explicit authorization policy.

Evaluate:

- Research permissions.
- Resource quotas.
- Concurrency.
- Cache isolation.
- Evidence archive access.
- Administrative actions.
- Telemetry access.
- Audit access.

Maintain tenant isolation across all transports where authentication applies.

Do not infer authorization solely from a client-supplied tenant identifier.

Derive tenant identity from validated authentication and trusted configuration.

Do not allow one client's token to access another client's cached private data or canonical evidence archive.

Preserve least privilege.

Ensure unauthorized operations fail safely.

## 25. Implement optional shared resource controls

The repository owner authorizes shared resource-control infrastructure.

Evaluate an optional Redis-compatible or Valkey-compatible backend where justified.

Keep the standalone local baseline functional without a shared service.

Do not make distributed infrastructure mandatory for conventional software integrations.

Shared resource controls should address:

- Global concurrency.
- Per-client concurrency.
- Rate limits.
- Daily quotas.
- Resource leases.
- Crash recovery.
- Process restart behavior.
- Multi-instance coordination.

Use atomic operations where necessary.

Avoid race conditions between admission and quota accounting.

Define lease expiration and renewal behavior.

Ensure abandoned requests release resources.

Do not allow process restarts to silently reset shared quotas.

Do not assume a shared cache is equivalent to correct distributed resource accounting.

## 26. Shared-control failure policy

Document explicit behavior when the shared control backend is unavailable.

Evaluate:

- Fail closed for strict or security-sensitive configurations.
- Clearly bounded local fallback for explicitly permitted portable configurations.
- Recovery after service restart.
- Stale leases.
- Partial network failure.
- Split-brain behavior.
- Clock differences.
- Duplicate requests.

Do not silently fall back to unlimited operation.

Do not bypass quotas during backend outages.

Ensure fail-open behavior, if permitted at all, is explicitly configured and appropriately bounded.

Test using local or CI-controlled infrastructure.

Do not use paid managed databases.

## 27. Audit and operational integrity

Preserve the existing audit-chain improvements.

Continue evaluating:

- Audit integrity.
- Log rotation.
- Retention.
- Bounded storage.
- Restart continuity.
- Multiple processes.
- Authentication failures.
- Token privacy.
- Objective privacy.
- Tenant isolation.

Do not claim a local hash chain prevents privileged tampering.

Document what the audit mechanism detects and what it cannot prevent.

Do not record raw credentials.

Do not record unnecessary research objectives or evidence text.

Preserve optional low-cardinality telemetry.

Keep monitoring dependencies optional.

## 28. Controlled multi-instance load testing

Extend the existing load suite to cover optional shared controls and strict isolation.

Test:

- Multiple service processes.
- Multiple authenticated clients.
- Shared rate limits.
- Persistent quotas.
- Global concurrency.
- Per-client concurrency.
- Resource-lease expiration.
- Process crashes.
- Worker exhaustion.
- Cancellation.
- Graceful shutdown.
- Authentication-service outages.
- Shared-control outages.
- Cache isolation.
- Archive isolation.
- Memory growth.

Use deterministic fixtures or private test services.

Do not conduct uncontrolled stress tests against public search providers.

Report:

- Workload configuration.
- Number of requests.
- Concurrency.
- Throughput.
- Median latency.
- Tail latency.
- Error rate.
- CPU consumption.
- Memory consumption.
- Resource leaks.
- Recovery behavior.

Do not interpret bounded CI measurements as production capacity guarantees.

## 29. Maintain lightweight installation profiles

DRE must remain usable as a standalone module.

Evaluate a clear dependency structure such as:

- Core.
- Documents.
- Strict Linux isolation.
- Authentication.
- Shared controls.
- Telemetry.

These names are illustrative and may be adjusted to match the existing packaging architecture.

Optional functionality must not impose all of its dependencies on the baseline installation.

Verify:

- Clean core installation.
- Clean optional dependency installation.
- Dependency resolution.
- Cross-platform compatibility.
- Import behavior when extras are absent.
- Explicit errors when unavailable features are requested.
- Package footprint.
- Startup time.
- Memory overhead.

Do not introduce mandatory auxiliary language models.

Do not introduce mandatory GPU requirements.

Review dependency licenses and vulnerabilities.

## 30. Establish a technical release-readiness gate

Create a machine-checkable and human-readable v1.0 readiness gate.

The gate must evaluate the authoritative mandatory requirements.

Separate:

### Technical readiness

- Required capabilities implemented.
- Applicable tests passed.
- Compatibility verified.
- Security boundaries verified.
- Required resource controls verified.
- Documentation accurate.
- Installation reproducible.
- Benchmark evidence valid.

### Administrative readiness

- License approval.
- Owner release authorization.
- Publication authorization.
- Deployment authorization.

### Blocked evaluation

- Model-driven benchmarks awaiting billing confirmation.
- Unavailable credentials.
- Unsupported environments.
- Unavailable infrastructure.
- Missing owner decisions.

Do not conflate these categories.

A technically ready internal candidate is not automatically approved for public release.

A blocked requirement remains blocked unless its authoritative acceptance criteria permit an alternative verified path.

## 31. Verify release mechanics without publishing

Progress release-related implementation and verification requirements where possible without a public release.

Evaluate:

- Reproducible wheel creation.
- Source-distribution creation.
- Clean installation.
- Package metadata.
- Dependency metadata.
- Version consistency.
- Checksums.
- Build provenance.
- Software bill of materials.
- Artifact integrity.
- Container build reproducibility.

Do not apply a project license.

Do not create release tags.

Do not create public releases.

Do not publish packages or images.

Do not distribute release artifacts publicly.

Use ephemeral or appropriately access-controlled validation mechanisms.

Because the repository is public, do not assume GitHub Actions artifacts are private.

Avoid uploading distributable release artifacts to public-accessible storage without authorization.

If a requirement can only be verified through unauthorized publication, retain its blocked status.

Do not artificially classify a release workflow as verified merely because unrelated packaging tests pass.

## 32. Comprehensive security review

Perform a convergence-stage review covering:

- SSRF.
- DNS rebinding.
- Redirect validation.
- URL normalization.
- Provider configuration.
- Untrusted web content.
- Parser isolation.
- CPU exhaustion.
- Memory exhaustion.
- Archive attacks.
- Authentication.
- Authorization.
- Tenant isolation.
- Shared resource controls.
- Cache boundaries.
- Audit integrity.
- Telemetry privacy.
- Secret handling.
- Dependency vulnerabilities.
- Supply-chain integrity.
- Graceful shutdown.
- Failure recovery.

Distinguish:

- Automated security tests.
- Static analysis.
- Dependency scanning.
- Threat-model review.
- Controlled penetration-style tests.
- Independent professional penetration testing.

Do not represent this engineering review as an independent penetration test.

Record unresolved risks and mitigations.

Do not expose DRE publicly.

## 33. Preserve benchmark validity

Continue enforcing the established benchmark classifications:

- VALID_PASS.
- VALID_TARGET_MISS.
- INVALID_ENVIRONMENT.
- INCOMPLETE.
- EXECUTION_FAILURE.

Invalid benchmark reports must not satisfy verification gates.

Preserve historical failures.

Do not discard valid unfavorable results.

Verify exact code revisions associated with benchmark evidence.

Continue separating:

- Fixture benchmarks.
- Captured-source benchmarks.
- Live benchmarks.
- Simulated model-consumption comparisons.
- Actual model-driven inference.
- Security tests.
- Resource-enforcement tests.
- Load tests.

Actual inference remains blocked.

Do not substitute simulations for actual inference measurements.

## 34. Define a finite acceptance test matrix

Construct a release-readiness matrix covering:

- Linux portable mode.
- Linux strict mode.
- macOS portable mode.
- Windows portable mode.
- MCP stdio.
- MCP Streamable HTTP.
- REST.
- Python SDK.
- CLI.
- Canonical representation.
- Compact representation.
- Static-token authentication.
- Optional OAuth/OIDC.
- Optional shared controls.
- Static web extraction.
- PDF extraction.
- Office extraction.

Avoid a combinatorial test explosion.

Use representative risk-based coverage and explicitly justified combinations.

Test all mandatory guarantees on the platforms where they are claimed.

Do not declare strict isolation supported on macOS or Windows unless equivalent protections are implemented and verified.

Document platform-specific limitations.

## 35. Preserve original performance objectives

Continue measuring deterministic backend performance.

Track:

- Cold latency.
- Warm latency.
- Search and fetch counts.
- Evidence packet sizes.
- Cache efficiency.
- CPU consumption.
- Memory consumption.
- Parser startup overhead.
- Isolation overhead.
- Authentication overhead.
- Shared-control overhead.
- Throughput.
- Error rates.
- Evidence recall.
- Citation correctness.
- Numerical integrity.

Retain the existing warm-backend target of 500 ms where applicable.

Do not optimize away resource enforcement to obtain better latency figures.

Do not claim primary-model savings from backend measurements alone.

Do not alter historical inference results.

The original inference-efficiency objective remains open pending further authorized actual model testing.

## 36. Feature-freeze restrictions

Unless necessary to close an authoritative mandatory requirement, defer:

- LLMLingua.
- Embedding models.
- Neural rankers.
- Generative summarization.
- Autonomous agents.
- Unrestricted browser rendering.
- OCR.
- Visual document understanding.
- New search-provider integrations.
- Additional public research-tool endpoints.
- Unnecessary transport adapters.

Do not add new public contract fields without applicable owner authorization.

The experimental source-hint field remains unadmitted.

Do not change compact mode to the global default.

Maintain the existing canonical evidence contract.

Any necessary compatibility-affecting change requires an architecture decision, migration analysis and explicit documentation.

## 37. GitHub Actions First

Continue using GitHub Actions as the authoritative environment for substantial:

- Building.
- Packaging.
- Rendering.
- Unit testing.
- Integration testing.
- Regression testing.
- Security scanning.
- Authentication testing.
- Shared-control testing.
- Parser sandbox testing.
- Resource-enforcement testing.
- Cross-platform verification.
- Load testing.
- Deterministic benchmarking.
- Documentation verification.

Use local execution for lightweight targeted diagnostics only.

Do not execute additional model-driven inference benchmarks locally or in CI.

Do not introduce paid services into GitHub Actions.

Do not transfer subscription credentials into CI.

If GitHub-hosted runners cannot verify a security mechanism, document the exact environmental limitation.

Do not weaken the mechanism merely to obtain a green check.

Do not configure privileged or externally exposed runners without owner authorization.

## 38. Continuous README governance

Update README.md alongside implementation.

Accurately document:

- Merged v0.4 baseline.
- v0.5 convergence status.
- Mandatory requirement closure.
- Outstanding blockers.
- Portable execution profile.
- Strict Linux profile.
- Exact CPU and memory guarantees.
- Sandbox boundaries.
- Supported platforms.
- Authentication options.
- Shared-control options.
- Installation profiles.
- Document-format support.
- Benchmark validity.
- Current performance.
- Historical inference measurements.
- Inference testing suspension.
- Security limitations.
- Release-readiness status.
- Licensing status.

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

Keep CLAUDE.md and AGENTS.md consistent.

Do not mark planned capabilities as implemented.

Do not mark implemented capabilities VERIFIED without applicable evidence.

Do not describe a limited Linux sandbox as universally supported security.

## 39. Licensing remains blocked

The repository owner has not selected a license.

Do not:

- Add an Apache-2.0 license.
- Add an MIT license.
- Add any other project license.
- Modify project licensing terms without authorization.
- Publish the project.
- Create public release artifacts.
- Deploy publicly.

Maintain the existing dependency-license assessment.

Review new security and shared-control dependencies for compatibility.

Public repository visibility does not constitute authorization to grant redistribution rights.

Preserve licensing-dependent requirements as BLOCKED where appropriate.

## 40. Mandatory closure acceptance policy

A mandatory requirement may transition to VERIFIED only when:

1. Its authoritative acceptance criteria are satisfied.
2. The applicable implementation exists.
3. Relevant tests pass.
4. Verification evidence is recorded.
5. Platform limitations are accurately documented.
6. Known material defects do not contradict the claimed guarantee.
7. The verification applies to the correct code revision.

Do not count documentation alone as implementation.

Do not count implementation alone as verification.

Do not close a requirement by changing its interpretation without justification.

Do not mark a requirement VERIFIED merely to reach a percentage target.

Where full closure is impossible, preserve the appropriate status and document the blocker.

## 41. v1.0 readiness decision

At the end of this directive, provide separate conclusions for:

### A. Functional readiness

Whether the required research interfaces and capabilities operate correctly.

### B. Security readiness

Whether the claimed security profiles have been implemented and verified.

### C. Resource-control readiness

Whether CPU, memory and cancellation guarantees satisfy the authoritative requirements.

### D. Operational readiness

Whether authentication, shared controls, telemetry, caching, reliability and installation are sufficiently verified.

### E. Performance readiness

Whether deterministic performance targets are satisfied.

### F. Actual inference-efficiency readiness

Whether actual model-driven evidence is sufficient.

This category remains limited by the current inference authorization block.

### G. Administrative release readiness

Whether licensing and release authorization requirements are satisfied.

This category remains blocked.

Do not declare v1.0 ready merely because most mandatory requirements have been verified.

A single unresolved critical security or resource-control requirement may prevent technical readiness.

Do not change the project version to a stable v1.0 release without explicit owner authorization.

## 42. Required completion report

Provide a completion report containing:

1. PR #17 benchmark discrepancy reconciliation.
2. PR #13 CI confirmation.
3. Sequential merge results for PRs #13–#20.
4. Resulting main commits.
5. Post-merge GitHub Actions results.
6. Exact outstanding mandatory requirement IDs at the beginning of the phase.
7. Mandatory requirements closed during the phase.
8. Remaining mandatory requirements and blockers.
9. New optional requirements, if any, with explicit justification.
10. Real-world retrieval evaluation methodology.
11. Quick-mode authoritative discovery results.
12. Incorrect COMPLETE regression results.
13. Strict Linux architecture.
14. CPU enforcement scope and measured overshoot.
15. Memory enforcement scope.
16. Portable-mode platform limitations.
17. Parser sandbox enforcement mechanisms.
18. Sandbox boundary-test results.
19. Fuzz and malformed-document test results.
20. OAuth/OIDC architecture and verification.
21. Tenant authorization results.
22. Shared resource-control architecture.
23. Multi-process quota and concurrency verification.
24. Shared-control outage behavior.
25. Audit and telemetry results.
26. Load and reliability results.
27. Optional dependency and package-footprint measurements.
28. Release-mechanics verification.
29. Security findings.
30. Benchmark validity results.
31. Updated mandatory and optional requirement counts.
32. GitHub Actions run references.
33. All new feature branches and PRs.
34. Remaining defects, deviations, limitations and blockers.
35. Explicit confirmation that zero additional model-driven benchmark sessions were executed.
36. Explicit confirmation of no additional paid API usage.
37. Explicit confirmation of no license selection, publication or deployment.
38. Separate v1.0 readiness conclusions for functional, security, resource-control, operational, performance, inference and administrative categories.
39. A finite list of remaining actions needed for technical completion.
40. A recommendation on whether the project is ready for a release-candidate engineering milestone.

Report unfavorable results transparently.

Do not fabricate successful verification.

Do not hide unsupported operating systems or failed security tests.

## 43. Execution order

Proceed in this order unless documented dependencies require adjustment:

1. Reconcile PR #17 benchmark evidence.
2. Verify PR #13 checks.
3. Sequentially merge the authorized v0.4 stack.
4. Establish validated main.
5. Reconcile the authoritative requirement register.
6. Freeze nonessential feature development.
7. Correct remaining evidence-coverage defects.
8. Improve quick-mode authoritative retrieval.
9. Establish real-world deterministic retrieval evaluations.
10. Implement strict Linux resource enforcement.
11. Implement and verify parser sandboxing.
12. Expand parser security tests.
13. Implement optional OAuth/OIDC authorization.
14. Implement optional shared resource controls.
15. Verify multi-instance resource accounting and recovery.
16. Expand controlled load tests.
17. Complete permitted release-mechanics verification.
18. Perform comprehensive security review.
19. Reconcile all mandatory requirement statuses.
20. Evaluate technical release readiness.
21. Update all engineering records.
22. Submit focused PRs for owner review.

Independent workstreams may proceed in parallel where appropriate.

Do not perform additional inference benchmarking.

If an authorized task is blocked, document the exact blocker and continue independent authorized work.

Do not stop after producing another conceptual plan.

Do not pursue indefinite feature expansion.

Preserve deterministic execution, evidence integrity, resource efficiency, portability, security and backward compatibility.

Close outstanding requirements before adding new optional functionality.

Begin execution now.
