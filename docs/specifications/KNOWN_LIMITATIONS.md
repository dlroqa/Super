# Known limitations

Current as of this branch. Each item links to a requirement ID.

- **Live verification is label-gated.** SearXNG live access, live web retrieval, the Compose stack,
  provider outage/recovery, MCP cancellation over a live HTTP server and real serialized evidence
  sizes are checked only by the `live-integration` workflow. It runs on manual dispatch (after
  merge) or when a maintainer adds the `run-live` label to a same-repository PR (ADR-0007).
  Routine CI uses recorded fixtures only (REQ-MVP-002, REQ-PRV-001, REQ-PKG-002).
- **No LICENSE** - awaiting owner decision; the project must not be redistributed or published until one
  is chosen (REQ-GOV-007). Publishing is not implemented (REQ-GOV-008). An Apache-2.0 compatibility
  assessment exists ([docs/decisions/LICENSE_ASSESSMENT_APACHE-2.0.md](../decisions/LICENSE_ASSESSMENT_APACHE-2.0.md)).
- **Coverage is heuristic** - lexical/stemmed matching plus value "slots" (dates, prices, numbers); it is
  not factual verification and can mark a fact resolved by an irrelevant mention (REQ-BUD-007).
- **Token counts are estimates** - conservative bytes/3 over the whole serialized result; no model
  tokenizer at runtime. Benchmarks record OpenAI BPE (tiktoken) counts for calibration; Claude and
  Gemini tokenizers are not available offline and are NOT MEASURED (REQ-EVD-007).
- **Static extraction only** - no JavaScript rendering, no PDF/Office parsing; such pages fall back to
  search snippets (`snippet_only: true`) (REQ-EXT-005, REQ-EXT-006).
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
- **Foundational auth only** - single static bearer token; no OAuth/OIDC, per-client identity, per-tenant
  quotas, audit log or per-client rate limiting; TLS must be terminated by a reverse proxy. This is not
  production security. Do not expose publicly (REQ-SEC-009, REQ-SEC-012, REQ-IF-010).
- **Process-local limits** - concurrency limits, single-flight and circuit breakers are per process.
- **Telemetry** - stderr logs only; no OpenTelemetry export (REQ-TEL-001).
- **Benchmarks** - 10-case fixture suite and an 8-objective live suite measuring backend behaviour only;
  Baselines A/C and host inference savings are NOT MEASURED (REQ-TST-006). Live results are not
  reproducible.
- **NAT64 over-blocking** - addresses in `64:ff9b::/96` are treated as non-public even when the embedded
  IPv4 address is public, so IPv6-only networks that rely on DNS64/NAT64 cannot fetch IPv4-only sites
  (conservative SSRF policy, REQ-SEC-001).
- **Warm-cache latency on large live pages** - the first live benchmarks
  ([47549353442](https://github.com/dlroqa/Super/actions/runs/47549353442),
  [47549879934](https://github.com/dlroqa/Super/actions/runs/47549879934)) measured warm p50 of 1.9-2.5 s
  against the <500 ms target. Two causes were identified: CPU-bound processing of large cached documents
  (re-segmentation, SimHash, quadratic passage dedup; the dedup part is fixed as REG-013), and fetches
  cut off by the request deadline are not negatively cached, so warm runs wait on the same slow pages
  again. Caching extracted passages and a deadline-aware negative cache are open work (REQ-TST-006).
- **CPU work is not interruptible** - extraction runs in worker threads and ranking/dedup run on the event
  loop; a deadline or cancellation takes effect at the next await. Dedup is bounded (REG-013) but the
  pipeline has no CPU-time budget (REQ-BUD-004).

