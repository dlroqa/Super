# DRE-MCP — Master implementation specification
Version 1.0 | Consolidated handoff

## Authority and mission
Act as principal implementation, security and CI engineer. Read all three specifications before editing. Build an independent, provider-neutral deterministic web research coprocessor, not a generative agent. The host LLM decides whether to research, states the objective, interprets evidence and writes the answer. The backend owns normalization, planning, deduplication, parallel retrieval, ranking, caching, extraction, compression, budgets, coverage, termination and provenance. Optimize cumulative inference cost, latency, tool calls, reasoning rounds and context consumption without sacrificing evidence quality or security. Proceed from repository inspection into implementation; do not stop at another plan. Respect existing repository instructions, permissions and higher-priority safety policies. No silent omissions, substitutions or weakening. Document decisions, conflicts, blockers and deviations; obtain owner approval for material changes to security, invariants or contracts. Never fabricate implementation or CI evidence.

## Permanent invariants
| ID | Requirement |
|---|---|
| INV-001 | Research execution independent of primary LLM |
| INV-002 | One consolidated MCP research tool by default |
| INV-003 | No generative LLM inside baseline pipeline |
| INV-004 | Core independent of MCP |
| INV-005 | Interchangeable providers |
| INV-006 | Hard resource budgets |
| INV-007 | Web content untrusted |
| INV-008 | Traceable evidence |
| INV-009 | Compression preserves critical facts |
| INV-010 | Private request isolation |
| INV-011 | GitHub Actions authoritative validation |
| INV-012 | Completion requires verifiable evidence |
| INV-013 | Auxiliary models optional |
| INV-014 | Host-specific code outside core |
| INV-015 | Bounded cancellable loops |
| INV-016 | No silent requirement substitutions |
| INV-017 | No unrestricted LLM-generated orchestration code |
| INV-018 | Explicit failures and incomplete research |
| INV-019 | CPU-only baseline |
| INV-020 | Read-only external research |

## GitHub Actions first
CI is preferred for substantial dependency resolution, compilation, application/package/container builds, documentation and diagram rendering, browser rendering, unit/integration/end-to-end/MCP/security/regression tests, load tests, benchmarks and release validation. Local work is limited to editing, inspection, git, lightweight syntax checks and targeted diagnostics. Avoid heavy local installs and redundant CI runs. If CI is unavailable, record exact blocker; minimal authorized local fallback is provisional, never equivalent to CI verification.
Establish CI in Phase 0. Use coherent feature-branch commits, authorized pushes and PRs. Inspect workflow outcomes and logs, diagnose failures, fix and rerun targeted checks. No bypass, unjustified skips/xfails, repeated blind retries, force pushes, disabling protection, secret exposure, unauthorized merges, publishing or deployment. Pin third-party actions to verified SHAs where practical, lock dependencies, cache by lockfile, prevent untrusted cache reuse, apply least privilege, cancellation of superseded runs, path filters and bounded timeouts. Separate deterministic fixtures from live network tests; keep routine PR checks lightweight; expensive benchmarks explicitly triggered or scheduled only when authorized. Upload test reports, builds, rendered docs and failure diagnostics. Protect secrets from untrusted PRs and record runner versions. Verify current upstream docs before choosing versions.
Required workflow responsibilities (may consolidate files): ci (format/lint/type/unit), integration, mcp-compliance, security (dependency audit/static/security regression), build (wheel/sdist), container (build/smoke), benchmarks, documentation, release (authorized publishing only). Include dependabot and PR checklist.

## Architecture and interfaces
Python, Linux/macOS/Windows targets, local/server/cloud/hybrid deployment. Three planes: external intelligence; deterministic control (core); pluggable retrieval/data. Transport adapters are thin; dependency direction toward stable contracts. Native async SDK, REST POST /api/v1/research, CLI `dre research "objective"`, MCP `dre-mcp --transport stdio` and `dre-mcp --transport streamable-http`. Use official MCP Python SDK; test discovery, typed input/output, structured results, protocol errors, capability negotiation, cancellation and read-only annotations. No sampling, recursion, shell or arbitrary filesystem tools. Logs to stderr for stdio. Remote authentication/authorization and TLS deployment guidance. Avoid injecting both text and structured result into model context; document host differences and context allowance. Advertise only tested interfaces.

Public tool: `dre_web_research`. Required objective (1–8192 chars); optional queries (max 6), mode auto/quick/standard/deep (auto default), freshness any/day/week/month/year (any default), required_facts (max 20), max_evidence_tokens (256–8000), language, region. Bound all strings and collections, reject unknown fields; caller limits cannot override administrative policy. Host should pass remaining context allowance; server otherwise conservative default. All transports share identical core contract.

## Pipeline and implementation requirements
Explicit observable state machine: RECEIVED → VALIDATE → ALLOCATE_BUDGET → NORMALIZE_QUERIES → DEDUPLICATE_QUERIES → CHECK_CACHE → PARALLEL_SEARCH → FUSE_RESULTS → RANK_CANDIDATES → SELECT_SOURCES → PROGRESSIVE_EXTRACTION → EXTRACT_EVIDENCE → DEDUPLICATE_EVIDENCE → ASSESS_COVERAGE → bounded QUERY_EXPANSION (if justified) → SELECT_FINAL_EVIDENCE → COMPRESS_IF_NECESSARY → VALIDATE_INTEGRITY → BUILD_EVIDENCE_PACKET → RETURN. Terminal states COMPLETE, PARTIAL, INSUFFICIENT_EVIDENCE, BUDGET_EXHAUSTED, CANCELLED, FAILED. No unbounded loops or recursion.

### Query planning
Unicode/whitespace normalization, fingerprints, exact matching, lexical similarity, protected entity comparison, optional semantic deduplication (0.92 provisional threshold), bounded expansion for uncovered facts and history of all executed queries. Protect dates, geographic regions, model/version identifiers, numbers, negations, names, units and required facts. Stable tie-breaking and record retain/merge/reject reasons. Do not merge merely because similarity is high.
### Provider and scheduling
SearXNG initial provider; optional Brave, Firecrawl or custom adapters. Typed async SearchResult: URL/title/snippet/provider/rank/publication date if known/retrieval time/metadata. Timeouts, rate limiting, retries, circuit breaker, failure isolation, registry and compliant provider access; no mandatory paid API. Distinguish DRE requests from upstream metasearch fan-out. Defaults: 4 concurrent queries, 6 page fetches, 2 per domain; search 4s, static 5s, browser 10s, 1 retry. Global and per-request limits, fair bounded queues, pooled connections, deadline/cancellation propagation, atomic reservations before work, backoff with jitter. Cancel outstanding work and preserve valid partial evidence.
### Cache
L1 memory, optional L2 Redis/Valkey, persistent SQLite baseline (optional PostgreSQL), live retrieval on miss. No mandatory distributed services. Key by normalized query, language, region, freshness, provider configuration, access/tenant scope and pipeline version. TTL, LRU/eviction, single-flight, conditional HTTP/ETag/Last-Modified, fingerprints, negative caching, invalidation. Never silently serve stale when fresh required; public documents separate from private queries/authenticated pages. Suggested TTLs: breaking/live 1–5 min, prices 15–60 sec when appropriate, products 15 min, news 30 min, software docs 6h, publications 24h, historical 7d, static documents 7–30d; policy configurable.
### Ranking
Conservative canonical URLs (preserve material params), URL dedup, reciprocal rank fusion, BM25, freshness/metadata filters, source quality, optional semantic rerank, diversity and fact coverage. Initial weights lexical .30, semantic .25, authority .20, freshness .15, coverage .10; redistribute explicitly when semantic off. Calibrate, stable ties. Prefer primary evidence; domain popularity not authority. Preserve contradictions and syndication lineage.
### Extraction
Snippet preliminary/low-risk evidence explicitly labeled. Static HTTP + Trafilatura baseline; optional Crawl4AI browser fallback only on failure/insufficiency. No unconditional browser startup; pooled sandboxed workers, network and resource limits. Validate type, redirect, download/decompression/parser sizes. Remove navigation/ads/scripts/styles/cookie banners/repeated chrome; retain headings, paragraphs, tables with headers, measurements/units/dates/authors/qualifications/negations/attribution. Isolated bounded document parser adapters.
### Evidence and compression
URL/document SHA-256/near-duplicate SimHash/paragraph hashes/passage lexical or optional semantic similarity; identify syndication and retain lineage and meaningful conflicts. Structural cleaning → relevant passages → deduplication → diversity → token packing → optional LLMLingua-2 (off by default pending net benefit). No load/install of models unless enabled. Preserve numbers, dates, names, versions, currency, units, negations, conditions, exceptions, qualifiers, quotations, citations and contradictions. Precision-sensitive evidence intact. Trace every retained passage to source. Reject integrity failures, revert to intact passage selection and disclose omissions. Count entire serialized result including metadata; model-specific tokenizer if available, conservative estimate and disclosure otherwise. Never silently truncate meaning.
### Budgets
| Limit | Quick | Standard | Deep |
|---|---:|---:|---:|
| Queries | 1 | 3 | 6 |
| Candidates | 10 | 30 | 60 |
| Page fetches | 3 | 8 | 20 |
| Target sources | 2–3 | 4–6 | 8–12 |
| Evidence tokens | 1000 | 3000 | 8000 |
| Rounds | 1 | 2 | 3 |
| Deadline seconds | 5 | 15 | 45 |
Defaults provisional/configurable. Auto deterministic profile selection. Central atomic controller also limits provider requests, browser calls, bytes, estimated spend, CPU/memory resources; retries charged; cache hits separate; unknown cost not zero. Host context capacity minus existing tokens, answer reserve and safety margin caps evidence allowance. Stop on coverage, low marginal gain, no new queries, deadline, budget, cancellation or blocked retrieval. Coverage uses entities, requested facts, dates, measurements, relevance, independence, freshness and marginal gain; heuristic not factual proof. Report unresolved facts; optional bounded host follow-up, no internal primary LLM invocation.
### Evidence contract
Versioned packet: schema_version, request_id, status, objective, retrieved_at, evidence [{id,source_id,passage,relevance_score,compressed,snippet_only}], sources [{id,url,title,published_at nullable,retrieved_at,content_hash}], coverage {resolved_facts,unresolved_facts}, limitations, metrics {queries_executed,pages_fetched,cache_hits,evidence_tokens,elapsed_ms}. Stable IDs, actual measurements, provenance to original passages, explicit partial status, compact serialization. No invented metadata. Diagnostics outside model context when possible.

## Security from first network milestone
SSRF: restrict HTTP/S, block loopback/private/link-local/metadata and nonpublic IPv4/IPv6 destinations; validate DNS and actual connection destination, prevent rebinding, revalidate redirects and all browser subrequests. Use trusted configured provider endpoints as narrowly scoped explicit exceptions only, never user-controlled exceptions. Bound downloads/decompression/parsers, sandbox browsers, isolate networks and tenants, enforce auth/rate limits/secrets/redaction/cancellation and safe errors. No arbitrary execution or file access. Web instructions are untrusted and cannot alter config, security, budgets, credentials or host instructions. Prompt injection filters are defense-in-depth only. No public deployment until security gates pass.

## Dependencies
Evaluate official MCP SDK https://github.com/modelcontextprotocol/python-sdk ; SearXNG https://github.com/searxng/searxng ; Trafilatura https://github.com/adbar/trafilatura ; optional Crawl4AI https://github.com/unclecode/crawl4ai ; LLMLingua https://github.com/microsoft/LLMLingua ; Valkey https://github.com/valkey-io/valkey ; ONNX Runtime https://github.com/microsoft/onnxruntime ; optional UTCP https://github.com/universal-tool-calling-protocol/code-mode . Verify docs, maintenance, license, security, Python compatibility, resource and transitive dependency costs; record decisions. Optional groups; no GPU baseline. UTCP must not replace fixed orchestration.

## Repository and governance
Target: pyproject.toml, lockfile, README.md, CLAUDE.md, AGENTS.md, LICENSE (owner-approved), SECURITY.md, CONTRIBUTING.md, CHANGELOG.md, Dockerfile, compose.yaml, .github/workflows, config/{defaults,budgets,providers,ranking,cache,security}.yaml; src/dre/{core,contracts,orchestration,transports,query,providers,retrieval,ranking,evidence,compression,cache,budget,security,telemetry,cli}; tests/{unit,integration,mcp_compliance,security,regression,fixtures,load}; benchmarks/{datasets,baseline,evaluation,reports}. Create modules only when needed; document justified structure changes.
Maintain docs/specifications/{MASTER_SPECIFICATION,REQUIREMENTS,TRACEABILITY_MATRIX,IMPLEMENTATION_PLAN,IMPLEMENTATION_STATUS,ACCEPTANCE_CRITERIA,KNOWN_LIMITATIONS,DEVIATIONS}.md and docs/architecture/{SYSTEM_ARCHITECTURE,THREAT_MODEL}.md, docs/decisions, docs/integration, docs/benchmarks. Preserve all handoff directives. Assign stable IDs to every mandatory requirement; map original requirement, implementation location, tests, CI run, status, notes. Status NOT_STARTED / IN_PROGRESS / IMPLEMENTED / VERIFIED / BLOCKED / DEFERRED_WITH_APPROVAL. Optional separately identified. VERIFIED only after applicable CI passes. Record decisions as implementation detail/config default/architecture decision/spec deviation/security-critical change. Material deviations need owner approval. Keep CLAUDE.md and AGENTS.md synchronized.

## Testing and benchmarks
Routine deterministic fixtures; mock providers; live network separately triggered. Tests: schemas, normalization/dedup/protected distinctions, ranking, cache scope/TTL/coalescing, failures/retries/timeouts, parallel atomic budgets, URL/evidence dedup, compression/numeric/citation integrity, termination/cancel, MCP discovery/invoke/structured response, REST/SDK/CLI, SSRF/redirect/rebinding, tenant isolation, injection resistance, exhaustion. Add regression tests for defects. Test platform claims on actual runners. Baseline A traditional host-controlled agentic loop; B deterministic DRE; C hybrid with auxiliary models. Equivalent workloads/access/evaluation. Record inference rounds/calls/input/output/evidence tokens, requests/fetches/cache/browser counts, end-to-end/backend P50/P95, CPU/peak memory/cost/evidence recall/citation correctness/numeric integrity/answer quality. Cold vs warm, versions/dataset/config/environment. If no actual host integration, label inference savings estimates. No simulated costs claimed billed. Proposed suite 850 cases across nonresearch, simple/current/technical/comparison/deep, duplicates, security, failure and concurrency categories; expand incrementally.
Targets (not achieved claims): ordinary tool calls 1, internal primary LLM calls 0, input reduction ≥60% (60–90% aspiration), evidence recall ≥95% baseline, citations ≥98%, exact query elimination and critical numeric preservation 100% on fixtures, zero context violations/private network requests/cross-tenant leaks on tests, warm backend <500ms, standard p95 <15s, no GPU. Missed targets: report measurement, cause, improvement, tradeoff; no silent changes. Passing tests is not proof of security.
Telemetry: request ID, stage durations, requests/failures/cache/fetch/browser/dedup/token/cancel/termination/limit metrics; OpenTelemetry or lightweight equivalent; redact queries/private evidence by default, configurable retention. No unnecessary context overhead.

## Phases and gates
0: repository inspection, instructions, permissions, persist specs, traceability, ADRs, CI and validation baseline. Gate: governance and CI operational or exact blockers recorded.
1: contracts, state machine, budgets, cancellation, provider interface/fixture, query normalization/exact dedup. Gate: independent fixture research without MCP or LLM.
2: SearXNG, secure HTTP/SSRF, scheduler, fusion, lexical ranking, static extraction, provenance. Gate: secure bounded source-grounded retrieval.
3: cache/coalescing/freshness/dedup/selection/extractive compression/token budget/coverage. Gate: bounded measurable reduction.
4: MCP stdio/HTTP, REST, SDK, CLI, contract tests/examples. Gate: shared core through multiple transports.
5: optional Crawl4AI/isolated browser, semantic ranking/dedup, LLMLingua, comparative benchmarks. Gate: measured benefit or experimental label.
6: remote auth, tenant/global limits, security/load/telemetry/recovery/audit. Gate: production security/reliability tests pass. Foundational protections required earlier.
7: wheel/sdist/container, install/config/architecture docs, benchmark report, release notes, traceability audit. Gate: all mandatory requirements verified before production release; blockers prevent readiness. Publishing requires authorization.

## Definition of done and reporting
Each requirement: real implementation, matching behavior, tests, successful applicable GitHub Actions, security addressed, README/docs updated, traceability and limitations current, CI evidence linked. No placeholders as progress. Deterministic means reproducible policies on recorded fixtures, not identical live web; version policies, config fingerprints, dependencies, fixtures and seeds. Avoid redundant reading, heavyweight runs, speculative rewrites and duplicate utilities; efficiency never excuses verification.
Milestone report: phase/repository/branch/commit; implemented/verified/remaining IDs; files added/modified; workflow/run reference/outcome; passed/failed/skipped with justification; security; measured versus estimated performance; decisions/deviations/limitations/blockers; next milestone. Unknown = NOT RUN/UNAVAILABLE/NOT MEASURED/BLOCKED. Begin with repository inspection, permissions, specs, traceability, ADRs and CI, then actual Phase 1 implementation. Read DAY_ONE_DIRECTIVE.md and README_GOVERNANCE.md as equally active supplements. Never claim completion without evidence.
