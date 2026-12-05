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
- **Warm latency when pages timed out** - live warm p50 is 1719 ms
  ([run 47550525481](https://github.com/dlroqa/Super/actions/runs/47550525481)), above the <500 ms
  target. Fully cached requests take 72-158 ms after REG-013 (previously 750-3050 ms in
  [run 47549353442](https://github.com/dlroqa/Super/actions/runs/47549353442)). The slow warm requests
  re-attempt pages whose fetch was cut off by the request deadline. Such fetches are not negatively
  cached, because the page did not fail, our deadline did. A deadline-aware negative cache is open
  work (REQ-TST-006).
- **CPU work is not interruptible** - extraction runs in worker threads and ranking/dedup run on the event
  loop; a deadline or cancellation takes effect at the next await. Dedup is bounded (REG-013) but the
  pipeline has no CPU-time budget (REQ-BUD-004).
