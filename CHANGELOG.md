# Changelog

All notable changes. Versions follow semantic versioning once released.

## [Unreleased] - v0.5-RC acceptance

### Process

- v0.5 merged on 2026-12-08 through the integrated PR #31 (`18a6389`). PRs #21–#30 were
  incorporated through it: GitHub marked them merged when their heads reached `main`. The `main`
  tree equals the validated head `c181d97`. Post-merge ci 48064210182 and documentation
  48064209817 passed.
- Directives persisted: V05_RC_ACCEPTANCE_DIRECTIVE.md and FIREWORKS_BENCHMARK_DIRECTIVE.md.
- REQ-BUD-004 reopened (VERIFIED → IN_PROGRESS) by the resource-control acceptance review
  (ADR-0030).
- New status `CONDITIONALLY_SATISFIED` (ADR-0029).

### Acceptance

- V05_RC_ACCEPTANCE_REPORT.md.
- `realworld_v1`: 14 real documents with verified reuse terms, and its evaluation
  (REAL_WORLD_EVAL.md).
- REG-011 investigation (still open), with `eval_determinism.py`.
- Worker start-up decomposition.
- The release workflow is enforced validation-only and gains a clean install step.
- A JWKS trust-boundary test.
- A strict reservation-release test.
- Draft proposal PR #34: default isolation `process`.

### Security

- Fail-closed browser admission gate (REQ-SEC-005 conditional, ADR-0029). DRE has no browser,
  and `security.browser.rendering: enabled` is refused at startup.

### Benchmarks

- Fireworks.ai pilot run (2026-12-08, GLM 5.3 Flash; GPT-OSS 120B is not on serverless). 81
  sessions, ledger USD 0.088. Against an 8-round conventional baseline, DRE was at parity on
  correctness, with fewer calls and less input, but no cost saving, because of more output
  tokens (B +19.7 %, Bc +1.3 %). Details: docs/benchmarks/FIREWORKS_PILOT.md.
- Fireworks.ai bounded inference pilot harness (`benchmarks/fireworks_pilot`, optional; not a
  DRE dependency). It has a persistent USD 1.00 / 0.80 spending ledger, reserves a guaranteed
  input bound before every request, refuses in CI, and has a frozen 20-objective selection.
  The conventional search and fetch tools are now shared between harnesses
  (`benchmarks/host_pilot/conventional_tools.py`).

### Fixed

- REG-037: with `process` or `strict` isolation, a worker that could not start (no writable
  temp directory, as in `docker run --read-only` without a tmpfs, or a spawn failure) failed the
  whole request with an unhandled error. It is now `start_failed`: the page is skipped with a
  disclosure. Found by CI on the default-isolation proposal (PR #34).
- REG-036: a required fact that asks who (or names an author, creator, inventor, founder or
  discoverer) was resolved by a passage that names nobody. It now needs a name. Discovery
  benchmark: incorrect COMPLETE unchanged at 3 (c04's original label does not ask who, and is
  kept). 16 held-out h09 COMPLETEs became PARTIAL or BUDGET_EXHAUSTED: they had been resolved by a
  nameless passage. Recall and citations are unchanged.
- REG-035: a timed-out (abandoned) extraction thread gave its limiter slot back and kept
  running, so `max_concurrent_extractions` did not cap background parsing in `off` mode. The
  thread now holds its slot until it finishes.

## v0.5 development (merged)

### Process

- v0.4 stack (PRs #13–#20) merged into `main` at `517e2db` with merge commits; post-merge ci
  47910138424 and documentation 47910138364 passed. V05 directive persisted.
- Benchmark evidence reconciled: PR #17 run 47667560204 and PR #19 run 47672317438 concluded
  failure (INVALID_ENVIRONMENT live reports); valid replacement runs on identical code are recorded.
- v1.0 readiness register (`v1_readiness.yaml`, `V1_READINESS.md`) and gate
  `scripts/readiness_gate.py`, checked in CI.

### Fixed

- REG-028: truncated requirement text in REQUIREMENTS.md (unquoted commas in `traceability.yaml`);
  the generator now rejects unknown row keys.
- REG-029: `cpu_ms_charged` could exceed `cpu_ms_request` by rounding.
- REG-030: one deep request with maximum-size pages used 355 s of service-thread CPU, far
  beyond its 12 s budget and 45 s deadline. Passage analysis is now computed once per passage,
  SimHash is table-based and computed once per document, and Unicode normalization has an
  ASCII fast path; results are identical. Analysis is now capped at
  `max_analyzed_chars_per_document` (200,000). Worst case: about 4.8 s.
- REG-031 (V05 §12): packets were COMPLETE when no passage answered the required fact; question
  echoes, vague secondary pages and coarse dates matched it by word overlap. A quantity fact now
  needs a numeric value that is not a date, a bare year or a number from the fact itself.
  `date` and `day` facts need a calendar day. The page title and host may name the subject, but
  the value must be in the passage. Discovery benchmark (local, 384 cases): incorrect COMPLETE
  69 -> 3. Recall, answerability, primary inclusion, contradictions and citations unchanged.
- REG-033 (V05 §10): with authoritative discovery on, an off-subject documentation page could
  take or block quick mode's discovery fetch slot. A document-type cue now counts only on a
  page that names the objective's subject. Quick S3 held-out primary inclusion: +0 -> +9.1 pp,
  with the same budgets. Authoritative discovery stays off by default.
- `dre` printed a Python traceback when strict isolation was refused (no memory ceiling); it now
  exits 2 with one error line.

### Security

- Parser sandbox (ADR-0025): Linux extraction workers run under `no_new_privs` and a seccomp
  deny-list; `strict` isolation requires it and fails closed. macOS/Windows unchanged.
- Strict Linux profile (ADR-0026): Linux CPU supervisor (20 ms poll), atomic CPU reservations
  in strict, required cgroup v2 service memory ceiling, workers first for the OOM killer.
- REG-032 (V05 §20): bounded deterministic fuzzing of every parser (about 3,000 cases per run,
  `tests/security/test_parser_fuzz.py`). It found three OOXML exceptions that escaped instead
  of `DocumentRejected("malformed_container")`: a corrupt deflate stream (`zlib.error`), an
  unsupported ZIP "version needed" (`NotImplementedError`) and an unknown declared XML encoding
  (`LookupError`). Workers had contained them, but as a generic `parse_error`. Format matrix and
  hostile-input coverage: `docs/architecture/DOCUMENT_FORMATS.md`.
- REG-034 (V05 §32 review): the shared-limits RESP reader trusted the backend. Bulk length,
  array size and nesting were unbounded, and malformed replies or admission replies of the wrong
  shape raised unexpected exceptions instead of applying the outage policy. Replies are now
  capped and validated, and any malformed reply is a `BackendError`.
- v0.5 security review (`docs/architecture/SECURITY_REVIEW_V05.md`) and threat model update.
- Estimated provider spend per request (`spend_usd`, `unknown_cost_usd`); unknown cost is never
  zero, and the default ceiling of 0 refuses providers that do not declare their cost.

- Release mechanics without publishing: reproducible-build check, CycloneDX SBOM from `uv.lock`,
  checksums and a hash-locked clean install (`scripts/release_check.py`, CI `release-mechanics`).
  CI no longer uploads built distributions as artifacts.
- Optional bounded audit retention (`DRE_AUDIT_MAX_BYTES`, `DRE_AUDIT_BACKUPS`): DRE rotates and
  expires audit files itself, and chained logs still verify after expiry (`retained_from_seq`).
  REQ-SEC-012 VERIFIED on ci 47949402335 (`aa505fb`).
- Optional shared limits on a self-hosted Valkey/Redis (ADR-0028, `DRE_SHARED_LIMITS_URL`): atomic
  admission across instances and restarts, leases, fail-closed by default. REQ-SEC-009 VERIFIED on
  ci 47944302846 (`224a642`).
- Optional OAuth 2.1/OIDC resource server for the HTTP transports (ADR-0027, `DRE_OAUTH_CONFIG`) REQ-IF-010 VERIFIED on ci 47920701806 (`3558c8e`).

### Documentation

- CI checks for Dependabot coverage, the PR checklist and the dependency evaluation record
  (REQ-GOV-003, REQ-GOV-011); pypdf added to ADR-0003. Both VERIFIED on ci 47911915448 and
  documentation 47911915637 (`4b5ce52`); mandatory: 122 of 131 VERIFIED.

## v0.4 (merged 2026-12-07, not released)

### Process

- v0.3 stack (PRs #6–#12) merged into `main` at `77d785b`; post-merge ci 47660666567 and
  documentation 47660666464 passed. The V04 directive is persisted in
  `docs/specifications/V04_DIRECTIVE.md`.
- Requirement counts reconciled (125 -> 129 mandatory; see IMPLEMENTATION_STATUS).

### Evaluation

- Source-discovery benchmark (ADR-0020): labelled corpus `discovery_v1` (24 fictional topics,
  calibration and held-out), conditions S0–S3 with oracle, wrong and malicious hints, validity
  kind `source_discovery`; live `--condition` runs in `quick`.
  Benchmarks run 47663559754: every fixture and live discovery report VALID_PASS;
  REQ-DISC-001 and REQ-DISC-002 VERIFIED.

### Added (experimental, not in the public contract)

- `experimental_hints` engine argument (benchmark-only source hints, untrusted, ordinary budgets
  and SSRF guard) and `ranking.authoritative_discovery` (default off): document-type cues and
  citation lineage. The V04 §9 gate for a public `source_hints` field is not met.

### Added (opt-in)

- Process-isolated extraction (ADR-0021): `defaults.isolation.mode` `off` (default), `process`
  or `strict`; `DRE_ISOLATION`. A worker pool with JSON framing, a sanitized environment, hard
  CPU (Linux, macOS) and memory (Linux) limits, wall-clock kill, recycling, bounded restarts and
  kill on cancellation. Isolation failures are explicit limitations and are negatively cached.
  Benchmark `eval_isolation.py`, validity kind `isolation`.
- Opt-in PDF extraction (ADR-0022): `security.documents.formats: [pdf]` (`DRE_DOCUMENT_FORMATS`),
  `pdf` extra (pypdf, BSD-3-Clause). It runs only in isolated workers. Format routing requires
  the content type and file signature to agree. Each cited page is cited as `url#page=N`, with
  no schema change. Encrypted, image-only, malformed and partial PDFs are disclosed. Benchmark
  `eval_documents.py`, validity kind `documents`.
- Opt-in DOCX, XLSX and PPTX extraction (ADR-0023), using the standard library only and isolated
  workers.
  - The ZIP central directory is checked before inflation, XML with a DTD or entities is refused,
    and nothing in a document is executed, evaluated or followed.
  - Formulas are reported as cached results, never recalculated.
  - Each cited part is cited as `#section=N`, `#sheet=Name` or `#slide=N`.
  - Legacy binary and macro-enabled formats are refused.
  - The PDF `page_spans` field was generalized to locator `spans`.
- Opt-in tamper-evident audit log: `DRE_AUDIT_CHAIN=1` with `DRE_AUDIT_KEY` adds `seq` and a
  keyed HMAC `chain` to each record. `dre audit-verify` checks the files.
- Security review v0.4 (`docs/architecture/SECURITY_REVIEW_V04.md`): source hints, workers,
  parsers, and the evaluated production path.
- Ranking-weight calibration (ADR-0024).
  - `benchmarks/eval_ranking.py` and the labelled set `ranking_v1` (84 generated cases across 14
    question kinds, with disjoint calibration and held-out partitions); validity kind `ranking`.
  - Default weights retained: calibrated vectors regressed engine-level benchmarks.

### Fixed

- REG-024: a hinted or cue-flagged secondary page could displace the subject-domain source.
- REG-025: a passage saying a value "has not been published" (or TBD, or "no date has been
  announced"), or one that only repeated the question, marked the fact resolved and the packet
  COMPLETE. Such sentences no longer resolve facts.
- REG-027 (security review v0.4): isolated workers could still read local files and open sockets
  through `_socket` or native code. They now set `RLIMIT_NOFILE` at the lowest free descriptor
  after a warm-up (Linux, macOS).
- REG-026: for a "Brand Product" subject ("Varnex R4"), the brand's own domain was not recognised
  as primary, so the reserved primary slot (ADR-0013) did not apply.

## v0.3 development (merged, not released)

### Evaluation

- The fixture benchmark adds numeric evaluation definition v2: `numeric_recall_relevant_v2` and
  `irrelevant_numerics_retained_v2`. v1 `numeric_recall` is unchanged.
- Primary-source A/B runs reconciled (47599575639: 1/6 vs 2/6; 47600433361 and 47651806208: 2/6
  vs 2/6).
- ADR-0016 records a proposed source-hint design. No contract change.

### Added

- `dre token`: generates a 256-bit client token and the SHA-256 to register.
- v0.3 security review
  ([SECURITY_REVIEW_V03.md](docs/architecture/SECURITY_REVIEW_V03.md)) and the EXT-006 document
  extraction plan (ADR-0019, proposed; not implemented).
- Operational metrics (ADR-0018, REQ-TEL-001).
  - 15 low-cardinality instruments: request, stage, search, fetch, extraction and encoding
    durations; cache lookups; provider errors; budget limits; in-flight requests; evidence
    tokens; dedup; transport denials.
  - An optional OpenTelemetry API bridge (`DRE_OTEL=1`; no bundled exporter).
  - An overhead benchmark (`benchmarks/eval_telemetry_overhead.py`).
- Bounded load and reliability test (REQ-TST-007).
  - `benchmarks/run_load_test.py`: REST, fixture backend, loopback.
  - Validity kind `load`, and a label-gated `load-test` job.
  - `tests/load/test_reliability.py`.
- Per-request CPU budget (ADR-0017, REQ-BUD-004 CPU part).
  - `cpu_ms` per profile; CPU time is measured per thread for extraction and processing stages.
  - It is cooperative: once spent, no new fetch or extraction starts. It is not a hard limit.
  - Extraction wait bound `defaults.scheduling.extraction_timeout_s`; timed-out pages are recorded
    as `extraction_timeout` failures.
  - Extraction threads are capped by `defaults.scheduling.max_concurrent_extractions`.
- Compact evidence representation `dre-compact/1` (ADR-0015, opt-in; the canonical packet stays
  the default).
  - A deterministic, verified projection of the canonical packet, with canonical fallback.
  - Selected with `dre-mcp --representation`, `DRE_REPRESENTATION`, the REST
    `?representation=compact` query parameter, or `dre research --representation`; in the SDK
    with `dre.contracts.compact.render`.
  - Optional bounded per-client canonical archive (`DRE_CANONICAL_ARCHIVE_DIR`).
  - `benchmarks/eval_representation.py` compares full and compact on identical canonical
    evidence (B1/B1c/B2/B3).
  - The simulated host comparison gains a `B-dre-compact` variant.
  - The benchmark validity definition is now v2, adding representation reports.
- Bounded real-model pilot v0.3 ([HOST_PILOT_V03.md](docs/benchmarks/HOST_PILOT_V03.md)):
  - 18 Claude Code sessions, A vs B-full vs B-compact.
  - The harness gains the `Bc` condition, a stop when `apiKeySource` is not `none`, a guard
    against overwriting raw records, per-session DRE audit timing, and detection of which
    representation reached the model.
  - The token-aggregation audit reproduces the v0.2 reference table exactly.

### Fixed

- REG-022: canonical-archive packets of a scope without new writes, or left by a previous
  process, outlived `max_age_s`. Every scope is now swept at start-up and at most once a minute.
- REG-023: the audit log kept writing to a file renamed by logrotate. It now reopens the file
  (POSIX).
- REG-021: on SIGTERM, `dre serve` and `dre-mcp --transport streamable-http` exited before
  closing the engine (cache, SQLite, HTTP clients). uvicorn re-raised the captured signal. Both
  now drain in-flight calls, close the engine and exit 0.
- REG-020: the v0.3 host-pilot records cited in the docs were git-ignored and missing from the
  repository. They are now committed, and a regression test checks that cited record directories
  are tracked.
- Benchmark integrity (REG-019, ADR-0014): the benchmarks workflow could pass while SearXNG
  returned no results (run 47600079635).
  - Each report now gets a validity outcome (VALID_PASS, VALID_TARGET_MISS, INVALID_ENVIRONMENT,
    INCOMPLETE or EXECUTION_FAILURE) from `benchmarks/validity.py`.
  - A provider probe runs before the live benchmark.
  - An always-run gate step fails the job unless every report is VALID_*.
  - `scripts/gen_traceability.py` no longer accepts a benchmark run without a recorded VALID_*
    outcome.
  - The engine diagnostic `search_results` is recorded per case.

### Documentation

- The v0.3 directive is persisted as `docs/specifications/V03_DIRECTIVE.md`.
- The v0.2 stack (PRs #2–#5) was merged into `main` at `e977c54`.

## [Unreleased] - v0.2 (merged into main 2026-12-06)

### Added

- Model-driven host pilot harness (`benchmarks/host_pilot/`): Claude Code with conventional
  `web_search`/`web_fetch` tools (A) vs `dre_web_research` (B), with sanitized raw records and
  per-metric classes ([docs/benchmarks/HOST_PILOT.md](docs/benchmarks/HOST_PILOT.md)).

- Adaptive evidence sizing (ADR-0012, `dre.evidence.sizing`, `defaults.adaptive_sizing`). Weakly
  relevant passages are left out unless they add a required fact, a query term or a needed
  source, or conflict with kept evidence. On fixtures, results are 30–32% smaller with the same
  recall and status. `benchmarks/eval_adaptive_sizing.py` uses separate calibration and held-out
  sets. The benchmark workflows run sizing-off A/B variants.

- Primary-source preference (ADR-0013): a candidate on the subject's own domain gets full
  authority, a reserved fetch slot and an early passage position, and contradicting claims are
  kept. The live benchmark records `primary_source_in_packet` against evaluation-only labels and
  runs a cold A/B variant with the signal off.

### Security

- Access-control review ([SECURITY_REVIEW_2026-12.md](docs/architecture/SECURITY_REVIEW_2026-12.md)):
  - Keyed audit fingerprint: `objective_sha256` is now `objective_hmac`, with `DRE_AUDIT_KEY`.
  - Failed-auth audit sampling per peer.
  - Cross-client concurrency cap for MCP HTTP (`security.http.max_concurrent_total`).
  - Case-insensitive bearer scheme.

### Fixed

- REG-018: a timeout or network failure whose retry found no page-fetch budget was never cached,
  so the warm repeat fetched that page again (live run 47600079627). It is now cached as a final
  failure. The defect predates v0.2.
- REG-017: per-domain fetch semaphores were never released, so memory grew with every new domain
  over a server's lifetime.
- REG-016: the product's own documentation lost to secondary pages that repeat the question's
  words, so an outdated figure was returned as COMPLETE (offline fixture `corpus_primary`).
- REG-015: creator questions answered only by an acronym sentence lost the answer and were still
  reported COMPLETE. Added acronym aliasing, an answer-type signal and an honest PARTIAL verdict.

## 0.1.0.dev0 - v0.1 pre-release MVP, merged to `main` 2026-12-06 (PR #1, `e7cc54c`; not published)

### Added

- Deterministic research engine with explicit state machine, budgets, query planning, ranking,
  extraction, deduplication, coverage and extractive compression.
- Providers: SearXNG (live) and a deterministic fixture backend.
- SSRF-guarded HTTP retrieval; untrusted-content handling.
- L1 + SQLite cache with scoped keys, TTL, negative caching, single-flight, conditional requests.
- Interfaces: MCP (`dre-mcp`, stdio and Streamable HTTP), REST (`dre serve`), CLI (`dre research`),
  Python SDK.
- Docker image and compose deployment; GitHub Actions workflows; traceability and ADRs.

### Added (MVP verification and integrity audit, 2026-12-05)

- Content-aware cache freshness: TTL by content class (live, prices, products, news, docs,
  publications, historical, static) plus a per-request max age by freshness and for volatile
  objectives (`src/dre/cache/freshness.py`, `config/cache.yaml`).
- Pre-merge live validation: `live-integration` and `benchmarks` also run on PRs from this
  repository carrying the `run-live` / `run-benchmarks` label (ADR-0007). The live suite now
  covers connectivity, retrieval, grounded evidence, deadlines, cache cold/warm/max-age,
  serialized size, MCP over Streamable HTTP incl. cancellation, provider outage and recovery,
  and the Docker Compose stack.
- Live benchmark (`benchmarks/run_live_benchmark.py`); the fixture benchmark now also records CPU
  time, peak heap, max RSS, search/fetch counts, dedup and compression statistics, and BPE
  token counts (optional `bench` dependency group: tiktoken).
- Out-of-band `diagnostics` argument to `ResearchEngine.research()`; never part of the packet.
- Apache-2.0 dependency-license assessment (no license selected).

### Added (security, 2026-12-05; ADR-0010)

- Per-client access control for REST and MCP Streamable HTTP. Covers client tokens registered by
  SHA-256 in `DRE_CLIENTS_FILE`, a per-client cache scope, rate limit, concurrency limit and daily
  quota, and a JSON audit log (`dre.audit`, `DRE_AUDIT_LOG`) without tokens or objective text.
  Process-local; not OAuth/OIDC.
- Optional capability policy (ADR-0011): Crawl4AI, semantic rankers and LLMLingua stay disabled
  until each meets its own configuration, budget, test and benchmark criteria.

### Changed (warm cache, 2026-12-05; ADR-0009)

- REG-014: warm repeats fetched pages the cold request never attempted, because cached outcomes
  did not charge the page-fetch budget. Cached outcomes now cost the attempts they originally
  cost (`cache.replay_cached_attempt_cost`), so a warm repeat replays the cold plan.
- Failure-specific negative TTLs (`cache.negative_ttl_by_kind`, cap `negative_ttl_max_s`).
  Pages with no extractable text are now negatively cached. Cached failures obey the request's
  max age. Fetches cut by the deadline are never cached.
- Diagnostics: `negative_cache_hits`, `fetch_failed_<kind>`, `fetches_cut_by_deadline`. The live
  benchmark records warm fetches and runs a no-replay A/B variant in the same job.
- Host interoperability job `ci / host-interop`: the MCP Inspector CLI (Node.js, pinned by
  lockfile) as an independent MCP client over stdio and Streamable HTTP (discovery, invocation,
  structured result, citations, duplicate-injection control, context budget, errors, bearer token).
- Simulated Baseline A vs B comparison (`benchmarks/run_baseline_comparison.py`): a scripted
  host loop over conventional search/fetch tools against one DRE call, same objectives and
  access. Labelled simulation; computed token figures, no model inference, no paid API.
- `scripts/check_docs.py` rejects statements that say live or benchmark evidence is missing when
  a run is recorded.

### Fixed (integrity audit, 2026-12-05; regression tests in `tests/regression/test_integrity_audit.py`)

- REG-004: syndication origin was chosen by earliest timestamp alone; now canonical links and
  self-declared syndication come first, dates only when every copy is dated.
- REG-005: the prompt-injection filter dropped legitimate technical text ("system prompt",
  quoted attack strings, "act as an assistant ... should").
- REG-006: extractive compression could drop a sentence that negated or conditioned a kept
  sentence; tables could lose their header row.
- REG-007: near-duplicate passage dedup merged passages that disagreed on numbers or negation;
  both are now kept and flagged as a possible conflict.
- REG-008: a cached document could be served to a request needing fresher evidence (TTL fixed
  at write time by the first request; no age check at read time).
- REG-009: SSRF syntactic checks accepted trailing-dot and percent-encoded hosts and `fec0::/10`
  (the connect-time check already blocked the resolved addresses).
- REG-010: over Streamable HTTP an abandoned MCP tool call kept running until its deadline
  (SDK JSON-response mode does not watch for disconnects); SSE responses are now used.
- REG-013: passage dedup was quadratic in the whole pool and re-tokenized both passages per pair,
  synchronously (the deadline could not interrupt it): three long pages took > 100 s in a 5 s
  profile. Now tokenized once, size-prefiltered, signatures cached, bounded to the top 600
  passages (3.5 s on the same adversarial input, including extraction).
- REG-012: the final token count serialized the real `elapsed_ms`, so its digit count could change
  which passages fit (found on Windows CI by the REG-011 test). The reported `evidence_tokens` is
  now an upper bound (at most 3 tokens above the actual estimate); the integration test that allowed
  only +/-2 became flaky and now asserts the bound.
- REG-011: which candidate received the last page-fetch budget depended on network completion
  order, so identical requests could return different packets.
- Benchmark: the metric reported as "numeric integrity" measured recall of listed numbers; it is
  now `numeric_recall`, and `numeric_integrity` checks that every number in every passage occurs
  in its cited source.

### Fixed (during initial implementation; regression tests added)

- REG-001: extraction failed with trafilatura 2.x (`max_tree_size` keyword removed).
- REG-002: syndicated copy cited instead of the earlier-published origin.
- REG-003: passage about a different version tied with the requested version.
- Single-flight followers received untyped cached results (crash under concurrent identical requests).
- Minimum evidence allowance (256 tokens) could be exceeded by metadata.
