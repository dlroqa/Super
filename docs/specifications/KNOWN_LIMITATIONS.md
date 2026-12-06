# Known limitations

Current as of this branch. Each item links to a requirement ID.

- **Live verification is label-gated.** Live SearXNG/web behaviour and the Compose stack are verified
  by `live-integration` ([run 47550525641](https://github.com/dlroqa/Super/actions/runs/47550525641) on
  `882a92d`). It runs on manual dispatch or when a maintainer adds the `run-live` label to a
  same-repository PR (ADR-0007). Routine CI uses recorded fixtures only, so a live regression is caught
  only when the workflow is run (REQ-MVP-002, REQ-PRV-001, REQ-PKG-002).
- **No LICENSE** - awaiting owner decision; the project must not be redistributed or published until one
  is chosen (REQ-GOV-007). Publishing is not implemented (REQ-GOV-008). An Apache-2.0 compatibility
  assessment exists ([docs/decisions/LICENSE_ASSESSMENT_APACHE-2.0.md](../decisions/LICENSE_ASSESSMENT_APACHE-2.0.md)).
- **Numeric recall v1 counts irrelevant numbers** - the historical fixture metric `numeric_recall`
  requires every labelled number in a fetched page to appear in the evidence. For `rel-date` ("When
  was Quillon 4.2 released?") the labelled numbers are 18% and 2 GB, which have nothing to do with
  the question. After adaptive sizing (ADR-0012) left out the "2 GB" passage, v1 fell from 1.0 to
  0.9. Since v0.3 the benchmark also reports evaluation definition v2:
  - `numeric_recall_relevant_v2`, the share of number-bearing expected answers found (1.0 locally);
  - `irrelevant_numerics_retained_v2`, for information only.

  v1 is kept unchanged for comparability (V03 §20).
- **Coverage is heuristic** - lexical/stemmed matching plus value "slots" (dates, prices, numbers); it is
  not factual verification and can mark a fact resolved by an irrelevant mention (REQ-BUD-007).
  - REG-025 (fixed): a sentence saying the value is not yet known ("has not been published", "TBD",
    "no official date has been announced") or one that only repeats the question no longer
    resolves a fact. The unanswerable topics c07 and h07 are now unresolved (BUDGET_EXHAUSTED)
    under every condition. The absence and question patterns are English only and are not
    exhaustive; a paraphrased absence statement ("the figure is still being finalised") can still
    resolve a fact.
  - Incorrect COMPLETE remains in the discovery corpus for undiscoverable-primary and cited-primary
    topics (c04, c08, c12, h08, h11, h12): secondary pages that state the value satisfy coverage.
    Coverage does not check whether the cited page is the primary source (ADR-0020).
- **Source discovery is the main primary-source gap, and it is not solved** (ADR-0020, REQ-DISC-001).
  - On the synthetic held-out set, only the oracle diagnostic (the labelled URL as a hint) lifts
    primary inclusion in `quick` mode.
  - User domain hints help only in `standard`, and only through a spare `site:` query. The same is
    true of authoritative discovery (cues and citation lineage, off by default).
  - Sources that search never returns and that no fetched page cites stay out of reach.
  - Source hints are an experimental engine argument. They are not part of the public tool
    contract (REQ-DISC-003: gate not met).
  - The corpus is small (11 labelled topics per partition), synthetic, written by one author, and
    not a blind held-out test.
- **Token counts are estimates** - conservative bytes/3 over the whole serialized result; no model
  tokenizer at runtime. Benchmarks record OpenAI BPE (tiktoken) counts for calibration; Claude and
  Gemini tokenizers are not available offline and are NOT MEASURED (REQ-EVD-007).
- **Static extraction only** - no JavaScript rendering. PDF and DOCX, XLSX and PPTX are opt-in
  (see below). Pages that cannot be extracted fall back to search snippets (`snippet_only: true`)
  (REQ-EXT-005, REQ-EXT-006).
- **No semantic ranking/dedup or LLMLingua** - optional Phase 5 features (REQ-RANK-006, REQ-QRY-005,
  REQ-EVD-003). Ranking weights are uncalibrated (REQ-RANK-005).
- **Authority signal is provisional** - cross-query agreement or admin overrides, not source quality
  assessment (REQ-RANK-004).
- **Contradiction detection is lexical** - only near-identical passages (Jaccard >= 0.85) that differ in
  numbers or negation are flagged as `Possible conflict`. Paraphrased disagreements are not detected,
  and an irrelevant numeric difference (e.g. a byline date) can produce a spurious flag (ADR-0008).
- **Syndication origin is inferred** - from canonical links, self-declared syndication text, dates (only
  when every copy is dated) and rank; it is a heuristic, not provenance proof (ADR-0008).
- **Content-class TTLs are heuristic** - classes come from URL shape, publication date and text; a
  misclassified page gets the wrong TTL, bounded by the request's max age (REQ-CACHE-006).
- **Prompt-injection filter is defence in depth** - it targets imperatives addressed to an AI and can
  miss paraphrased attacks; it is not a security boundary (REQ-SEC-007).
- **Access control is basic** - per-client static tokens (SHA-256 in `DRE_CLIENTS_FILE`) with rate limits,
  quotas and an audit log. There is no OAuth/OIDC, token expiry or role-based authorization; rotation
  requires a restart; limits are in memory per process; the audit log has no retention or tamper
  evidence; TLS must be terminated by a reverse proxy. This is not production multi-tenant security.
  Do not expose publicly (REQ-SEC-009, REQ-SEC-012, REQ-IF-010).
- **Process-local limits** - concurrency limits, single-flight and circuit breakers are per process.
  Daily quotas reset on restart. The production plan (shared store, OAuth/OIDC, audit retention)
  is in [SECURITY_REVIEW_2026-12.md](../architecture/SECURITY_REVIEW_2026-12.md).
- **Token strength is not checked** - only the length of `DRE_AUTH_TOKEN` is checked (at least 24
  characters). Clients-file tokens are stored as unsalted SHA-256, which is safe only for random
  tokens. Generate them with `secrets.token_urlsafe(32)` (REQ-SEC-009).
- **Telemetry** ([ADR-0018](../decisions/ADR-0018-telemetry-metrics.md)): metrics are in-process
  totals per server process, with fixed histogram buckets. DRE bundles no exporter: with
  `DRE_OTEL=1` they go to the OpenTelemetry API, and the operator must install and configure
  an SDK and exporter. There are no traces and no metrics HTTP endpoint. Log and metric
  retention are the operator's (collector) configuration.
- **Benchmark validity is structural** - since ADR-0014 a benchmark run is valid only with the
  required objectives, enough cases with search results and finite metrics. The gate cannot tell
  whether results that look plausible are relevant (for example, a provider returning spam).
  Expected-fact recall is the only signal for that. Targets and minimum sample counts are
  provisional (`benchmarks/validity_spec.json`). Run 47600079635 is kept on GitHub as "success",
  but its live reports are classified INVALID_ENVIRONMENT and are not used (REQ-BENCH-001).
- **Benchmarks** - 10-case fixture suite and 8-objective live suite measuring backend behaviour.
  Baseline A in CI is a scripted *simulation* of a host loop, whose rounds and tokens are computed,
  not measured from a model. Real-model inference was measured only in a local 9-objective pilot
  with Claude Code, one session per condition ([HOST_PILOT.md](../benchmarks/HOST_PILOT.md)). That
  sample is not statistically conclusive, it does not run in CI, and its cost figure is an estimate,
  not billing. Baseline C and the 850-case suite are NOT MEASURED (REQ-TST-006). Live results are
  not reproducible: expected-fact recall was 8/8 in one run and 7/8 in the next.
- **Evidence packet size** - in the pilot, DRE's tool result (median 1 864 estimated tokens) was
  larger than what the model chose to read with conventional tools (715). Adaptive sizing
  (ADR-0012) now leaves out weakly relevant passages: on fixtures, results are 30–32% smaller with
  the same recall and status. On live pages it hardly changes the size (2 522 against 2 508 tokens,
  run 47600433361), because the budget binds first. Its effect on a real model has not been
  re-measured. Structure is
  still about two-thirds of a packet (item fields, source metadata, notices), and compacting it
  would be a schema change. The sizing floors are provisional, and lexical scores can leave a
  relevant passage that shares no query term below the floor (REQ-BUD-006).
- **Compact representation is opt-in and its model effect is only piloted** - `dre-compact/1`
  (ADR-0015) removes structure, not evidence. It is 43.8% smaller than the canonical packet on the
  fixtures and 33.4% smaller on live packets (o200k tokens, median; benchmarks run 47652925411). By
  the bytes/3 estimate it is 26.6% smaller live, which misses the 30% target. It does not use the space saved to carry more
  passages, because evidence selection is still budgeted on the canonical form. Hashes, scores and
  metrics are available only from the canonical packet: through REST, the CLI or the SDK in `full`
  mode, or from the operator's opt-in local archive, which is not reachable over a network. The
  6-objective local pilot showed equal answers and citations with 20% less cache-creation input
  than the full packet. That is too small to be conclusive, and it shows no saving over
  conventional research ([HOST_PILOT_V03.md](../benchmarks/HOST_PILOT_V03.md); REQ-EVD-008,
  REQ-EVD-009, REQ-EVD-010).
- **Model picks the quick profile; conventional agents fetch known URLs** - in the v0.3 pilot,
  Claude chose `mode: quick` (at most 3 page fetches) for every first DRE call. Secondary-source
  packets then led to a second call in 2 of 12 DRE sessions. Conventional agents can fetch an
  authoritative URL they already know (RFC 6585, MDN), and DRE has no such input; a source-hint
  design is under evaluation (REQ-RANK-005).
- **Secondary sources on live questions** - in 3 of 3 pilot live objectives, DRE's evidence came from
  high-ranked blogs rather than the primary source (MDN/RFC, anthropic.com, python.org). The answers
  were still correct.
  - ADR-0013 adds a generic subject-domain signal: python.org for "Python" and
    modelcontextprotocol.io for "Model Context Protocol".
  - It does not find standards or reference bodies whose names differ from the subject (MDN,
    IETF, OWASP, BIPM).
  - It can treat a second subject's domain as primary.
  - It ignores lone acronyms, so an organization known by its acronym (NASA) does not match its
    own domain.
  - It has shown no measurable live gain. There are two separate live A/B measurements, both
    reported as recorded:
    - benchmarks run 47599575639 (head `09dd9d4`): 1/6 with the signal, 2/6 without;
    - benchmarks runs 47600433361 (`a7a0e0b`) and 47651806208 (`0fa7359`): 2/6 against 2/6.
    The earlier "1/6 vs 2/6" and the later "2/6 vs 2/6" are therefore different runs, not a
    contradiction.
  - Its effect on a real model has not been re-measured (REQ-RANK-004, REQ-RANK-005).
- **Creator-question signal is a heuristic** - REG-015 added acronym aliasing and an English-only
  pattern for "who created/developed/founded" questions. It can miss other phrasings and other
  languages (REQ-BUD-007).
- **Model-driven MCP hosts** - Claude Code CLI 2.1.337 worked over stdio in the local pilot (not CI).
  Interoperability is CI-tested with the Python SDK client and the MCP Inspector CLI. Claude Desktop
  and IDE hosts are PENDING manual verification ([MCP_HOSTS.md](../integration/MCP_HOSTS.md)).
- **NAT64 over-blocking** - addresses in `64:ff9b::/96` are treated as non-public even when the embedded
  IPv4 address is public, so IPv6-only networks that rely on DNS64/NAT64 cannot fetch IPv4-only sites
  (conservative SSRF policy, REQ-SEC-001).
- **Warm replay trade-off** - a warm repeat replays the cold request's fetch plan (ADR-0009). Live
  warm p50 is 90.4 ms ([run 47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958); it was 1719 ms before). An incomplete (`PARTIAL`) cold
  result therefore stays the same on warm repeats until its cached failures expire (30 s to 1 h, and
  sooner when the request's max age is shorter). Set `cache.replay_cached_attempt_cost: false` to let
  warm requests try further sources instead (REQ-CACHE-003).
- **Load testing is bounded**: `benchmarks/run_load_test.py` runs about 400 calls against one
  local server with the fixture backend on one runner. Its throughput and latency describe that
  workload only. They are not a production capacity estimate, and say nothing about live search
  or fetch latency. Rate limits, quotas and concurrency limits are process-local: they are
  tested for one process, and multi-process or multi-host deployments are not covered.
- **Shared extraction slots**: extraction threads are shared by every client of a server. Pages
  whose parse never finishes can delay other clients' extractions, up to
  `extraction_timeout_s` each (SECURITY_REVIEW_V03 finding 10). With
  `defaults.isolation.mode: process` (ADR-0021) the stuck worker is killed at that bound instead,
  but the mode is opt-in and off by default.
- **PDF is opt-in and limited; no Office formats** ([ADR-0022](../decisions/ADR-0022-pdf-extraction.md)).
  - Only the text layer is read (pypdf), and only in isolated workers.
  - There is no OCR, so scanned PDFs are skipped as `no_text_layer`. Encrypted PDFs with a user
    password are skipped.
  - Accuracy was measured on generated single-column documents only. Multi-column layouts,
    CID fonts and tables drawn as graphics are not evaluated, and tables come out as text lines.
  - The live benefit for primary sources is not measured.
- **Office extraction is opt-in, static and partial** ([ADR-0023](../decisions/ADR-0023-office-extraction.md)).
  - DOCX, XLSX and PPTX are supported. Legacy `.doc`, `.xls` and `.ppt`, macro-enabled and
    encrypted files are refused.
  - These are not extracted: text boxes and SmartArt (possibly duplicated or missed), charts,
    comments, headers and footers, and speaker notes.
  - XLSX number formats are not applied, so dates appear as serial numbers. Hidden sheets are
    extracted.
  - Formulas are never evaluated: only stored results, labelled as cached.
  - The fragments `#section=`, `#sheet=` and `#slide=` are a DRE convention that browsers ignore.
  - Measured on generated documents only.
- **CPU budget is cooperative, not hard** ([ADR-0017](../decisions/ADR-0017-cpu-time-budget.md)).
  Per-request CPU time is measured per thread (`time.thread_time`) and limited by `cpu_ms` per
  profile. Once the budget is spent, no new fetch or extraction starts. But a running parse cannot
  be interrupted, so a request can exceed `cpu_ms` by the extractions already in flight (at most
  `max_concurrent_extractions`, each bounded by `max_parse_chars`) plus finalization. A slow
  extraction is abandoned after `extraction_timeout_s`. Its thread keeps running in the background
  and holds a limiter slot until it finishes. Ranking and dedup run on the event loop; a deadline or
  cancellation takes effect at the next await. There are no memory limits beyond the byte and
  parser-size bounds in the default mode (REQ-BUD-004 stays in progress).
- **Process isolation is partial by platform and not a sandbox** ([ADR-0021](../decisions/ADR-0021-process-isolated-extraction.md)).
  - Hard CPU limits apply on Linux and macOS, with 1 s granularity: a 1 s allowance is killed
    between 1 and 2 s.
  - Hard memory limits apply on Linux only (`RLIMIT_AS`, which counts virtual address space, so
    it is conservative for mmap-heavy code). Windows has wall-clock kills only, and job objects
    are not implemented. `strict` is refused outside Linux.
  - The no-fork limit (`RLIMIT_NPROC`) does not bind root. Socket blocking stops Python code
    paths only.
  - Workers run as the server's user, with no seccomp, namespaces or file-read restriction.
  - Worker start-up costs about 0.4 s, and memory exposure is `workers × memory_mb`.
  - The request CPU budget itself stays cooperative between documents.
