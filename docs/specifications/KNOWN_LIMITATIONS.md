# Known limitations

Current as of this branch. Each item links to a requirement ID.

- **Live verification is label-gated.** Live SearXNG/web behaviour and the Compose stack are verified
  by `live-integration` ([run 47550525641](https://github.com/dlroqa/Super/actions/runs/47550525641) on
  `882a92d`). It runs on manual dispatch or when a maintainer adds the `run-live` label to a
  same-repository PR (ADR-0007). Routine CI uses recorded fixtures only, so a live regression is caught
  only when the workflow is run (REQ-MVP-002, REQ-PRV-001, REQ-PKG-002).
- **No LICENSE** - awaiting owner decision; the project must not be redistributed or published until one
  is chosen (REQ-GOV-007). Publishing is not implemented (REQ-GOV-008). Release mechanics are
  checked without publishing (`release-mechanics` CI job). The SBOM covers the Python runtime
  closure of `uv.lock` only, not the container image's OS packages. There is no build provenance
  or attestation, and reproducibility is shown for one runner image and toolchain only. An Apache-2.0 compatibility
  assessment exists ([docs/decisions/LICENSE_ASSESSMENT_APACHE-2.0.md](../decisions/LICENSE_ASSESSMENT_APACHE-2.0.md)).
- **Intermittent macOS cancellation-counter failure (deferred technical debt).**
  - In ci 48541489716 attempt 1 (macOS 15, Python 3.13, head `1af7d99`), the `[starting]` case of
    `tests/security/test_hybrid_stages.py::test_cancellation_kills_reaps_and_releases_the_reservation`
    saw `stage_pool.stats["cancelled"]` as 0 instead of 1.
  - The CPU reservation was released and no worker was left alive.
  - The owner-authorized retry passed on the unchanged head.
  - A timing-sensitive cause in the counter is plausible but not established. It was not
    investigated or changed. Opt-in hybrid stage workers only (`stage_workers: off` by default).
- **Completion-policy reliability (high-priority technical debt).**
  - Incorrect COMPLETE outcomes remain: 1 in eval850 validation and 2 in realworld_v2.
  - They are kept without inspection or tuning for the next separately authorized phase.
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
  - REG-045 (fixed, defect resolution §11, branch `feature/question-echo-reg045`): a passage that
    repeats the question no longer resolves a fact through the question's words.
    - Fact terms count only from asserted sentences.
    - A page title that is itself a question supplies no subject terms. Host labels and
      non-question titles still do.
    - Found on calibration `e850-unan-012` ("What is the default port of Yelomora? I have searched
      everywhere." under the same question as title).
    - Calibration: incorrect COMPLETE 4 → 1. The three `una_echo` cases are now PARTIAL; recall is
      unchanged (0.926) and no other calibration case changed.
    - Regression corpus (fixture_v1, discovery_v1, realworld_v1): every quality figure unchanged.
    - Still lexical: a question phrased without a question mark or question word, and a
      subject-only remark under a non-question title, can still match.
    - The remaining calibration incorrect COMPLETE (`e850-cont-058`, a contradiction case) is a
      different class and was not changed.
  - REG-046 (fixed, PR #40 merged 2026-12-09 under the final integration directive; final
    consolidation §11): a definition-list value stays with its term.
    - The extractor writes `<dt>term</dt><dd>value</dd>` as `- term` plus an indented value line.
      Normalization stripped the indentation. The term was then dropped, and the value was
      attached to the next, unrelated paragraph.
    - Found on calibration `e850-cont-058`: the product page's own 30.2 W lost its label, so only
      an outdated blog value (53.5 W) was kept and the packet was COMPLETE.
    - Correction: the continuation line keeps a marker, and the segmenter keeps term and value as
      one record. A record is kept with or without a digit. Only whitespace changes.
    - HTML extraction only. `text/plain` keeps its old stripping: on the regression corpus, a
      first version also joined a plain-text RFC's indented table of contents into one record.
      That made realworld_v1 q12 an incorrect COMPLETE and lowered q11's recall. Both match
      `main` again.
    - Calibration (195 cases, local): VALID_PASS 185 → 190; recall 0.926 → 0.967; contradiction
      retention 0.938 → 1.0.
    - Incorrect COMPLETE stays at 1, but the case changed: `e850-cont-058` was fixed, and
      `e850-nonr-015` ("Pick a random number between one and ten") is newly COMPLETE.
    - **Not caused by REG-046:** an objective without required facts is COMPLETE once it has the
      profile's target number of full-text sources (4 in standard). `nonr-015` reached 4 because
      a fourth irrelevant page's record now carries its value. This source-count rule, which a
      non-research request can satisfy, is a separate pre-existing limitation. Correcting it is
      outside the authorized scope (final consolidation §11–§12), so it is recorded for the
      owner.
      Addressed by REG-049 (below), merged to `main` by PR #46 (`3b68b1b`) under the final
      acceptance and closure authorization.
  - REG-049 (fixed, PR #46 merged as `3b68b1b`, final closure §3–§6, owner-accepted,
    [ADR-0038](../decisions/ADR-0038-source-count-completion.md)): source quantity alone no
    longer establishes COMPLETE. Without required facts, a full-text source counts toward the
    profile target only if its selected passages, title and host contain at least half of the
    objective's index terms; otherwise the packet is PARTIAL, with its evidence and a limitation.
    - Calibration (local, same machine): only `e850-nonr-015` changed (COMPLETE → PARTIAL).
      Incorrect COMPLETE 1 → 0; no other case lost COMPLETE.
    - CI (benchmarks 48305008831, frozen head `2892502`): eval850 772 / 12, incorrect COMPLETE
      2 → 1 (the remaining one is in validation, not inspected). Validation aggregate and
      real-world results unchanged.
    - Still lexical: pages on a neighbouring subject that share most of the objective's words
      still count, and a non-research objective whose words appear on relevant-looking pages can
      still be COMPLETE. No intent classification exists.
    - An objective with no index term is never COMPLETE on source count.
    - Only 12 calibration cases lack required facts (6 of them duplicate-query cases), so the
      effect on exploratory research is weakly measured.
    - **Correction (2026-12-10, v0.6 Phase 6A):** REG-049 also turned two fixture_v1 research
      objectives without required facts from COMPLETE to PARTIAL: `dup-queries` ("Quillon 4.2
      memory") and `injection` ("Quillon 4.2 tips exclude folders"). The same two changed in
      the representation benchmark. Their evidence and recall are unchanged.
      - The final closure report had stated that fixture_v1 statuses were unchanged.
      - This is an incorrect-incomplete effect on legitimate research.
      - Evidence: benchmarks 48292261852 against 48305008831,
        [V06_BASELINE_REPORT](V06_BASELINE_REPORT.md) §6.
  - REG-031 (fixed, V05 §12): coverage now needs evidence of the value itself. A quantity fact
    needs a numeric value (not a date, a bare year or a number taken from the fact). `date`/`day`
    facts need a calendar day. The page title and host may supply the subject but never the
    value. Local discovery re-run: incorrect COMPLETE fell from 69 to 3 of 384 cases.
    Remaining limits:
    - The 3 left (c04, quick) have an under-specified required fact: "first measurement of
      orbit decay" does not say a person is wanted. Coverage judges the required facts, not the
      objective's question word.
    - Coverage is lexical. An answer phrased without the fact's words is not recognised: the
      Copperline page states the quota but never says "API", so h02 dropped from COMPLETE (16
      cases, previously reached only through a question echo) to BUDGET_EXHAUSTED.
    - Any numeric value satisfies a quantity fact; units are not matched to the quantity. A
      secondary page that states the right kind of value still satisfies coverage, and coverage
      does not check whether the cited page is the primary source (ADR-0020).
    - The quantity vocabulary, bound phrases ("at most", "up to", "at least") and date patterns
      are English only.
- **Source discovery is the main primary-source gap, and it is not solved** (ADR-0020, REQ-DISC-001).
  - On the synthetic held-out set the oracle diagnostic (the labelled URL as a hint) lifts quick
    primary inclusion by 45.5 pp. Authoritative discovery (cues and citation lineage, off by
    default) lifts it by 9.1 pp, one topic, since REG-033 (V05 §10).
  - User domain hints help only in `standard`, and only through a spare `site:` query.
  - V05 §10 investigation (fixture corpus): fetch-slot allocation is not the bottleneck. Every
    primary that became a candidate was fetched, in every condition and mode. The remaining
    quick-mode gaps are primaries that search never returns:
    - site-indexed pages (they need a `site:` query, and quick has one query);
    - cited pages without a document cue or a second citing domain;
    - undiscoverable or unavailable pages.
    Closing these within one query and three fetches would need a larger quick budget, which the
    directive rules out.
  - Sources that search never returns and that no fetched page cites stay out of reach.
  - Source hints are an experimental engine argument. They are not part of the public tool
    contract (REQ-DISC-003: gate not met).
  - The corpus is small (11 labelled topics per partition), synthetic, written by one author, and
    not a blind held-out test.
  - A real-world snapshot corpus (V05 §11) is specified in
    [REAL_WORLD_SNAPSHOTS](../benchmarks/REAL_WORLD_SNAPSHOTS.md) but not acquired: storing
    third-party content in this public repository needs an owner decision on sources and reuse.
- **Token counts are estimates** - conservative bytes/3 over the whole serialized result; no model
  tokenizer at runtime. Benchmarks record OpenAI BPE (tiktoken) counts for calibration; Claude and
  Gemini tokenizers are not available offline and are NOT MEASURED (REQ-EVD-007).
- **Static extraction only** - no JavaScript rendering. PDF and DOCX, XLSX and PPTX are opt-in
  (see below). Pages that cannot be extracted fall back to search snippets (`snippet_only: true`)
  (REQ-EXT-005, REQ-EXT-006).
- **No semantic ranking/dedup or LLMLingua** - optional Phase 5 features (REQ-RANK-006, REQ-QRY-005,
  REQ-EVD-003).
- **Ranking weights are the specification's initial values** (REQ-RANK-005, ADR-0024).
  - A calibration on the synthetic `ranking_v1` set found vectors with higher candidate-level
    nDCG. None of them improved the engine-level benchmarks without a regression, so the defaults
    were kept.
  - The set is generated by one author. No real search-result snapshots are stored.
  - RRF k and the BM25 parameters are not calibrated.
  - Lexical overlap rewards pages that only repeat the question.
  - The REG-026 brand rule ("Varnex R4" makes `varnex.*` primary) is an English-oriented heuristic,
    and a capitalized common word leading a product name can misfire.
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
  quotas and an audit log. Static tokens have no expiry (optional OAuth/OIDC, ADR-0027, adds expiring
  tokens) and there is no role-based authorization; rotation requires a restart; limits are in memory
  per process unless shared controls are configured (ADR-0028). Audit retention is either the
  operator's `logrotate` or built-in bounded rotation (`DRE_AUDIT_MAX_BYTES`, `DRE_AUDIT_BACKUPS`),
  which bounds disk use per instance, not across replicas, and keeps no shared or central store.
  Tamper evidence is opt-in (`DRE_AUDIT_CHAIN`) and cannot detect
  truncation of a chain's tail without an external anchor; TLS must be terminated by a reverse proxy. This is not production multi-tenant security.
  Do not expose publicly (REQ-SEC-009, REQ-SEC-012, REQ-IF-010).
- **Process-local limits by default** - without `DRE_SHARED_LIMITS_URL`, client limits are per process
  and daily quotas reset on restart. Single-flight, circuit breakers, the REST in-flight semaphore
  and extraction slots are always per process. With shared controls
  ([ADR-0028](../decisions/ADR-0028-shared-resource-controls.md)), client rate, concurrency, daily
  quota and the global concurrency cap span instances and DRE restarts. However:
  - Quotas reset if the Valkey/Redis server restarts without persistence (enable AOF or RDB).
  - A crashed instance holds its slots until its leases expire (`max_deadline_s` + 30 s).
  - Admission costs one server round trip, and the backend is a single point of denial under
    `fail_closed`.
  - Audit retention in a shared store is not implemented.
  - The backend is trusted for counts. Replies are size-bounded and validated (REG-034), but a
    compromised backend can still admit or deny at will. Use `rediss://` and an ACL user across
    hosts.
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
  or fetch latency. Shared limits (ADR-0028) are tested with several controllers, processes and
  REST instances against one Valkey on one runner (`shared-limits` CI job). That is not a
  multi-host capacity test.
- **Shared extraction slots**: extraction threads are shared by every client of a server. Pages
  whose parse never finishes can delay other clients' extractions, up to
  `extraction_timeout_s` each (SECURITY_REVIEW_V03 finding 10). With
  `defaults.isolation.mode: process` (ADR-0021; the default since ADR-0030, PR #34) the stuck
  worker is killed at that bound instead. In the explicit `off` mode the thread keeps running.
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
  and holds a limiter slot until it finishes. (Correction, 2026-12-08: before REG-035 the slot was
  in fact released when the request stopped waiting, so abandoned threads ran outside the cap.) Ranking and dedup run on the event loop; a deadline or
  cancellation takes effect at the next await. There are no memory limits beyond the byte and
  parser-size bounds in the default mode (REQ-BUD-004 stays in progress).
  - Measured worst case for one HTML page (V05 §20,
    [DOCUMENT_FORMATS](../architecture/DOCUMENT_FORMATS.md)): a 2,000,000-character page of
    400,000 `<p>` elements costs about 9.2 s of CPU in trafilatura, which checks its tree-size
    bound only on the output. In `off` mode that thread runs to completion after the request
    stops waiting. `process` and `strict` kill it at 2 s.
  - V05-RC acceptance review ([ADR-0030](../decisions/ADR-0030-resource-control-acceptance-review.md)),
    measured locally on 2026-12-08 with `benchmarks/eval_default_extraction.py`:
    - `off`: the request returned at 5.0 s; the parse ended at 9.7 s; 4.7 s of CPU was used after
      return; about 1.2 GB peak RSS.
    - With 4 such pages in flight, a benign page timed out waiting for a slot, and the slots
      drained after 31 s.
    - `process` and `strict` killed the page at 2.07 s, with no CPU used after return, and served
      the benign page.
    - CI (benchmarks run 48067896266, ubuntu-24.04): `off` returned at 5.0 s, the parse ended at
      8.4 s, 3.4 s of CPU was used after return, and service RSS peaked at 1,198 MB.
      `process` and `strict` killed the page at 2.06 s (+56 ms overshoot), with service RSS of
      66 MB.
    - Because of this, **REQ-BUD-004 is IN_PROGRESS again**. No profile has a hard whole-request
      CPU ceiling: in-process stages are bounded by measurement only (REG-030).
    - Recommended: `process` for untrusted content; `strict` (Linux) for untrusted content at
      volume or for several tenants. A default change is prepared for owner review and is not
      applied.
- **Process isolation is partial by platform; the system-call sandbox is Linux-only** ([ADR-0021](../decisions/ADR-0021-process-isolated-extraction.md), [ADR-0025](../decisions/ADR-0025-parser-sandbox.md)).
  - Hard CPU limits apply on Linux, with 1 s granularity: a 1 s allowance is killed between 1 and
    2 s. On macOS `RLIMIT_CPU` is set, but on shared CI runners the kill came late (14.8 s for a
    1 s allowance, run 47668630976) or not before the 30 s wall bound (run 47671881023). There, the
    wall-clock kill is the bound that holds.
  - Hard memory limits apply on Linux only (`RLIMIT_AS`, which counts virtual address space, so
    it is conservative for mmap-heavy code). Windows has wall-clock kills only, and job objects
    are not implemented. `strict` is refused outside Linux.
  - The no-fork limit (`RLIMIT_NPROC`) does not bind root. On Linux the seccomp filter denies
    fork/exec for root too; on macOS a worker running as root can fork.
  - On Linux and macOS, workers cannot open files or sockets once started (`RLIMIT_NOFILE`,
    REG-027). On Windows, only the Python-level socket block applies.
  - Workers run as the server's user, without namespaces. On Linux x86_64/aarch64 a seccomp
    deny-list with `no_new_privs` blocks sockets, exec/fork, file opens, path-based filesystem
    changes and signals to other processes (ADR-0025). It still allows `stat`/`access`, so a
    worker can learn whether a path exists, and it is not a VM or container boundary.
  - **macOS and Windows have no system-call boundary:** there, a parser exploit can still
    delete, rename or re-permission the service user's files by path and signal its processes.
    Use Linux for strict operation; `strict` is refused elsewhere.
  - Other Linux architectures (e.g. riscv64, ppc64le) have no syscall table: the filter is not
    installed there, and `strict` is refused.
  - A module or data file that a parser loads lazily, and that the warm-up does not load, fails
    inside the worker (EMFILE) and becomes `parse_error`. A sweep over every fixture found only
    `_strptime`, which is now pre-loaded.
  - Worker start-up costs about 0.4–0.55 s, and memory exposure is `workers × memory_mb`.
  - The request CPU budget itself stays cooperative between documents. Strict mode reserves
    document allowances atomically, and on Linux a supervisor kills a worker within about one
    20 ms poll of its allowance (ADR-0026).
  - In-process stages (ranking, scoring, dedup, coverage, compression, serialization) are
    checked only between stages. They are bounded structurally: each document's analysis is
    capped at `max_analyzed_chars_per_document` (200,000 characters; REG-030), and the rest of
    a longer page is reported as a partial extraction.
  - Their measured worst case is about 4.8 s of service-thread CPU per deep request locally
    (`benchmarks/eval_inprocess_cpu.py`). That is a measurement, not a kernel guarantee, and a
    slower host takes proportionally longer. REQ-BUD-004 is VERIFIED on this basis (PR #23 CI).
  - Memory: `RLIMIT_AS` is a per-worker address-space limit, not a service limit. Strict needs
    an operator-provided cgroup v2 `memory.max`; DRE does not create cgroups. Without one,
    strict refuses to start (exit 2) unless `service_memory_ceiling: optional` is set
    explicitly. When the ceiling is reached, the kernel OOM killer chooses a parser worker
    (`oom_score_adj` 1000), not the service. This is checked in one container configuration
    (768 MB, no swap) only.
  - Provider spend is an estimate, never a billed amount. Providers of unknown cost are refused
    under the default `spend_usd: 0`.

- **OAuth/OIDC is resource-server only** ([ADR-0027](../decisions/ADR-0027-oauth-resource-server.md)):
  JWT access tokens only, no opaque-token introspection, no revocation before `exp`, one
  research scope and no roles, and no bundled identity provider. It was tested with local keys
  only; no real identity provider was exercised.

- **No browser rendering** (REQ-SEC-005 conditional, [ADR-0029](../decisions/ADR-0029-browser-admission-gate.md)).
  - Pages that need JavaScript yield little or no text.
  - Browser rendering cannot be enabled: the admission gate refuses it unless isolation is
    `strict` and an installed adapter proves sandboxing and subrequest validation, and no adapter
    exists.
  - The gate checks declarations and probes a validator. It cannot prove a future adapter's
    sandbox is real; that would need its own tests.

- **REG-011 determinism mismatch: unexplained** (V05-RC §15). CI run 47943126450 (unit,
  ubuntu-24.04, py3.13) once produced differing packets in the completion-order test. The push
  run on the same commit passed. That test version did not report the differing fields.
  Investigated on 2026-12-08 with `benchmarks/eval_determinism.py`, on the fixture corpus:
  - **Ruled out:**
    - Fetch completion order and hash randomization: 3 objectives × 10 explicit completion
      orders × 8 `PYTHONHASHSEED` values gave one identical packet per objective, also across
      processes.
    - Dictionary and set iteration.
  - **Found, but too rare to explain it:** wall time is an input. Freshness scores depend on
    the clock, so a passage's rounded `relevance_score` (4 decimals) and `evidence_tokens`
    change at specific instants. For the test's objective, 5 such changes in 240 simulated
    hours; two runs 0.86 ms apart across one instant differ. At that rate a ~2 s test run would
    straddle one about once in 10⁴–10⁵ runs, and the failing run's time was not near one.
  - **Not excluded:** a runner stall that hits a wall-clock bound (deadline, extraction or
    fetch timeout) in one of the 12 runs. That is a legitimate, deadline-driven difference.
  - The test now pins the clock, and adds four explicit orderings. On a mismatch it reports the
    differing fields with each run's elapsed time, status and limitations, so a recurrence can
    be classified. **The defect is not claimed resolved.** Deterministic replay requires a fixed
    clock.
  - v0.6 Phase 6A reproduction (benchmarks 48553733858 against 48305008831, same executable
    tree): no semantic difference in any status, recall or COMPLETE field, and identical
    determinism packet hashes.
    - Two results do depend on runner CPU speed: the PDF extraction depth (REG-043), which
      changes evidence-item counts and limitation text, and the CPU-allowance experiments.
    - REG-011 stays open ([V06_BASELINE_REPORT](V06_BASELINE_REPORT.md) §5).
- **Coverage remains lexical: three known cases on the discovery corpus** (V05-RC §14,
  REG-031/REG-036).
  - **c04 (calibration), 3 incorrect COMPLETEs, kept unchanged.** Its required fact, "first
    measurement of orbit decay", does not ask for a person, although the objective asks "Who
    first measured …?". The primary page's sentence "We report the first measurement of the
    orbit decay" satisfies that fact as worded. The label is ambiguous, not mislabelled, and it is
    preserved.
    - The separately labelled corrected case, `who made the first measurement of orbit decay`,
      is covered by REG-036: a fact asking who now needs a name in the passage.
    - Fact typing is per required fact; the objective's question word is not used.
  - **h02 (held-out), 16 cases PARTIAL or BUDGET_EXHAUSTED with the answer present** (fact
    recall 1.0). The primary page says "Each project has a default quota of 10,000 requests per
    day" on a page titled "Quotas", and never says "API". 3 of the fact's 4 terms are below the
    80 % threshold.
    - Not changed: loosening the threshold for a held-out case would be tuning on held-out
      labels. The outcome errs towards a deeper search, never a false COMPLETE.
  - **h09 (held-out), 16 cases PARTIAL or BUDGET_EXHAUSTED since REG-036** (fact recall 1.0).
    Before REG-036, "Kestrel creator" was resolved by "The Kestrel programming language creator
    is sometimes said to be a group of students", a passage naming nobody. The real answer,
    "Kestrel was created by Ines Varga", does not match: the light stemmer maps "created" and
    "creator" to different stems. Stemming is unchanged, because it also drives ranking.
  - Discovery benchmark effect of REG-036 (local, 384 cases):
    - incorrect COMPLETE stays at 3 (c04's original label);
    - mean fact recall stays at 0.6932, and citations at 384/384;
    - COMPLETE goes from 212 to 196, all of the 16 in h09;
    - the validity gate is VALID_PASS.

- **Real-world documents expose limits that synthetic corpora hid** (V05-RC §19–§21,
  [REAL_WORLD_EVAL.md](../benchmarks/REAL_WORLD_EVAL.md)).
  - **Analysis cap against recall** (REG-030; narrowed by REG-042, ADR-0031): at most 200,000
    characters of a document are analysed. Half is the document's start; half goes to passages
    containing the request's rarest terms. Facts that share no term with the request and lie
    beyond the first 100,000 characters are still lost. This is disclosed as partial
    extraction.
  - **Value association is lexical and narrow** (REG-041, REG-044; ADR-0031). Pre-release
    versions, cell references, comparatives and competing flow quantities no longer resolve a
    fact, and realworld_v1 has 0 incorrect COMPLETEs per mode (was 4). Other wrong-entity values
    in the same passage can still resolve a fact. The rules are English-only.
  - **Real PDFs exceed the CPU allowance** (REG-043): a 58-page EIA report needs about 5.5 s of
    extraction CPU against the default 2 s. The worker now returns the pages read by 75 % of
    the allowance, marked truncated and disclosed (about 31 of 58 pages locally), instead of
    being killed with none. Later pages are lost, and the page reached depends on CPU speed.
    Raise `cpu_s_per_document` (bounded by the request CPU budget) for report-heavy workloads.
  - **Evidence selection is the largest remaining loss:** 11 of 31 expected values (quick) and
    10 (standard) are in the scored pool but not in the packet. Ranks are 4–103 in pools of up
    to 1,800 passages. Not changed: it is ranking and budget work, not a demonstrated defect.
  - **Table headers are lost:** spreadsheet and PDF table rows keep their values but not their
    column headers.
  - Real DOCX/PPTX documents are not in the corpus (DEV-008 partially open).
  - **Real search snapshots are partial** (DEV-007): `realworld_v2` holds 33 recorded live
    Wikipedia result lists (150 results), but every page fetch was refused by Wikimedia's robot
    policy (HTTP 403; it asks for a User-Agent with contact information, which needs the owner's
    approval). No page-level replay is scored yet.
  - **The held-out partition is no longer untouched:** the per-stage attribution printed
    held-out expected values. No correction was chosen from them (ADR-0031), and q28 is a
    declared regression case.

- **Worker start-up overhead** (V05-RC §16). A cold worker costs about 0.32 s on a CI runner
  (one job: median 319.5 ms, stdev 1.3 ms) and about 0.55 s locally. Most of it is imports
  (trafilatura, pypdf); strict adds under 1 ms. Different CI runs measured 424–736 ms: that is
  runner variance between jobs. No defect was found and no optimization is claimed.

- **Read-only containers and isolated extraction** (REG-037). `process` and `strict` workers need
  a writable temporary directory. With `docker run --read-only`, mount a tmpfs at `/tmp`, for
  example `--tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777` (workers write no files, so the size only
  bounds the per-pool working directory; `compose.yaml` mounts it). Without one, every page is skipped as
  "Isolated extraction unavailable (start_failed)". Before REG-037 the request failed outright.

- **Process-mode CPU overshoot is bounded by concurrency, not zero** (REG-038). Since REG-038 a
  queued isolated extraction is refused once the request CPU budget is spent, but the documents
  already running on the 2 workers finish within their per-document allowance. Measured: a 100 ms
  budget with 150 ms documents was charged 316 ms (before the fix: 1,239 ms). There is no hard
  whole-request CPU ceiling in any profile (REQ-BUD-004 stays IN_PROGRESS).

- **Resource guarantees by platform** (defect resolution §9; owner-authorized Linux-first scope;
  REQ-BUD-004's wording is unchanged and it stays IN_PROGRESS):
  - **Linux:**
    - hard per-document parser CPU and, with `stage_workers: on`, hard per-stage CPU (`/proc`
      supervisor kill, measured overshoot about 10 ms; `RLIMIT_CPU` backstop);
    - hard per-worker address space (`RLIMIT_AS`) and the seccomp filter in `strict`;
    - aggregate memory only through the operator's cgroup `memory.max` plus the strict envelope
      (ADR-0033), which is admission, not kernel isolation of the service.
  - **macOS:** per-worker CPU through `RLIMIT_CPU` (1 s granularity, no supervisor). No memory
    limit (the kernel ignores `RLIMIT_AS`), no system-call filter, and `strict` is refused.
  - **Windows:** wall-clock kill only. No CPU or memory limit (Job Objects are not implemented),
    and `strict` is refused. `stage_workers: on` gives isolation and wall bounds, not CPU
    enforcement.
  - **Operator configuration for strict:**
    - cgroup v2 `memory.max` ≥ the envelope (2112 MiB with the defaults; more with stage workers,
      for example 2 × (512 + 16) MiB plus 96 MiB of IPC buffers);
    - Linux x86_64 or aarch64.
  - **Unsupported:**
    - `strict` without a ceiling unless `service_memory_ceiling: optional` is set (nothing is
      then validated);
    - `stage_workers: on` with `mode: off`;
    - `strict` on macOS or Windows.
  - **Residual cooperative execution in every mode:** orchestration, document bounding and
    segmentation, injection and alias screening, coverage after deduplication, finalization and
    serialization. On the worst case this was 1.1–2.5 s of service CPU with stage workers, and
    7.9 s without them.
  - **With ADR-0036** (opt-in, final consolidation §7): bounding and injection screening also run
    in the stage worker. Local worst case:
    - service CPU 1.40 s unbounded;
    - whole-request overshoot 11–24 ms when the allowance ends inside a supervised stage (CI: 7–27
      ms);
    - the remaining residual is pairwise dedup and finalization, about 1.1 s, and still
      cooperative;
    - when the allowance ends after scoring, the overshoot is up to about 0.55 s: locally
      552 / 91 ms at 90 % / 97 % of the request's own CPU; in CI 552 / 221 ms, and 555 ms at 4 s
      on a faster runner.

    The supervisor polls, so a supervised stage still overshoots by about 10–25 ms.
  - **REG-047 (fixed in the CPU-correction PR, final integration §6):** `cpu_ms_charged` left
    finalization CPU out and coverage assessment was never charged, so every overshoot figure
    above understated the whole request. Counted from the whole-request ledger, the local
    baseline overshoot reaches 996 ms when the allowance ends just after scoring (649 ms by the
    old definition).
  - **With ADR-0037** (PR #44, merged as `08c6d36`; opt-in, final integration §7): dedup and sizing also run in
    the stage worker, plus a checkpoint and a 150 ms ledger headroom. Locally, the whole-request
    ledger stays within the allowance at every tested allowance. Remaining gaps:
    - 42–52 ms of service CPU outside the charged windows (search, fetching, ranking,
      orchestration) is not charged;
    - supervisor polling and IPC CPU while a stage runs (about 4 % of worker CPU; 270–290 ms on
      the worst case) is charged to no request;
    - the headroom is an estimate from the measured residual, not a guarantee. A workload with
      more cooperative work after a stopped stage can still exceed it;
    - with stage workers on, a request ends up to 150 ms before its allowance.

- **Per-stage attribution diagnostic outputs between `16d340a` and the fix are invalid.**
  - `benchmarks/attribute_realworld.py` called the async `_extract_evidence` without awaiting it.
    This lasted from ADR-0034 (`16d340a`) until the final consolidation fix (`b06b173`), so
    scoring never ran: every packet was FAILED and every value was attributed to `ranking`.
  - Affected: the attribution step of the benchmark runs on those commits, for example
    48220892469, 48228016125, 48269816410 and 48285342727. These are CI logs only. None was
    recorded as a result.
  - Not affected:
    - the committed attribution records (`benchmarks/reports/corrective/attribution_*`,
      2026-12-08, before `16d340a`);
    - the separately scored `eval_realworld.py` figures.
  - The repaired diagnostic (benchmarks 48288592482, 0 warnings) reproduces the committed
    record's aggregate distribution exactly: 68 values, the same status and first-loss counts.
- **Delegated worker cgroup (ADR-0035, opt-in, strict only) contains worker memory, not service
  memory.**
  - Verified on one GitHub-hosted kernel (7.0) with an operator setup done by `sudo`, in one CI
    run (22/22 checks).
  - systemd `Delegate=yes`, container deployments with a writable cgroup mount, and other
    kernels are documented but not verified.
  - It needs operator delegation. A default `docker run` mounts `/sys/fs/cgroup` read-only.
  - The service process keeps no kernel memory limit of its own. It is still bounded by the
    ADR-0033 admission and per-spawn check.
  - Same-user service instances can technically write each other's groups. DRE never does, and
    separate users give OS-enforced separation.
  - Only interpreter start-up runs outside the group before a worker joins it. That memory stays
    charged to the service's cgroup (cgroup v2 does not migrate charges).
  - **REG-048 (open, found 2026-12-09, not corrected: outside the final integration directive's
    only implementation exception):**
    - A worker killed by the group's OOM killer *during start-up*, before its ready message, is
      reported as `start_failed`, not `memory_limit`. This happens when a replacement worker
      starts while another worker still fills the group.
    - The module documentation promises `memory_limit` for group OOM kills.
    - Seen once: 1 of 6 rounds of the REG-039 workload in the real-kernel job on `main`
      `d4da9ac` (ci 48288196119). That failed the check `reg039_workload_memory_limit`.
    - The same code passed the job in 3 other runs (ci 48285327021, 48285342464, and
      48291379005 on `0392672`).
    - Containment held: service `oom_kill` 0, no process or group left, reservations released.
      Both outcomes fail closed.
  - Not available on macOS or Windows (refused explicitly).

- **Strict memory containment is an admission envelope, not kernel isolation of the service**
  (REG-039; mechanism identified 2026-12-09; containment implemented under the defect resolution
  directive, [ADR-0033](../decisions/ADR-0033-strict-memory-envelope.md)).
  - **History (kept):** the strict container check was killed with no output in three recorded
    runs (two in about 58 to 2026-12-08, then `main` `ff1220b`, ci 48200983983, and push ci
    48201567782). In one memcg OOM event the kernel killed the worker (`oom_score_adj` 1000,
    748 MB) and, 0.6–1.6 ms later, the service (34 MB). Worker OOM priority does not protect the
    service.
  - **Now:** strict start-up refuses any configuration whose workers' `RLIMIT_AS` allowances,
    IPC buffers, other consumers, declared service reserve and headroom do not fit the effective
    cgroup `memory.max`. With the defaults that is 2112 MiB. Each worker's memory is reserved
    atomically before it is spawned and released only after it has been reaped. A spawn that does
    not fit, or that would start while the service has outgrown its reserve, fails with an
    explicit `memory_unavailable`.
  - **Remaining:** the service process has no kernel memory limit separate from the workers. The
    L1 cache is bounded by entries, not bytes, and pages queued for a worker are bounded by
    request concurrency. If the service outgrows its declared reserve, the cgroup can still reach
    OOM and the kernel may kill the service. A delegated child cgroup for the workers would close
    this, but it needs operator cgroup delegation. It is evaluated in ADR-0033 and not
    implemented.
  - **`process` mode (the default) performs no admission.** In a container whose ceiling is below
    `workers × memory_mb`, the REG-039 hazard remains: size the container to the envelope, or use
    `strict`.
