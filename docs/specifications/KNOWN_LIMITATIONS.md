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
- **Access control is basic** - per-client static tokens (SHA-256 in `DRE_CLIENTS_FILE`) with rate limits,
  quotas and an audit log. There is no OAuth/OIDC, token expiry or role-based authorization; rotation
  requires a restart; limits are in memory per process; the audit log has no retention or tamper
  evidence; TLS must be terminated by a reverse proxy. This is not production multi-tenant security.
  Do not expose publicly (REQ-SEC-009, REQ-SEC-012, REQ-IF-010).
- **Process-local limits** - concurrency limits, single-flight and circuit breakers are per process.
- **Telemetry** - stderr logs only; no OpenTelemetry export (REQ-TEL-001).
- **Benchmarks** - 10-case fixture suite and 8-objective live suite measuring backend behaviour.
  Baseline A is a scripted *simulation* of a host loop, whose rounds and tokens are computed, not
  measured from a model. Real-model inference savings, Baseline C and the 850-case suite are NOT
  MEASURED (REQ-TST-006). Live results are not reproducible: expected-fact recall was 8/8 in one run
  and 7/8 in the next.
- **Model-driven MCP hosts unverified** - interoperability is tested with the Python SDK client and the
  MCP Inspector CLI. Claude Desktop, Claude Code and IDE hosts are PENDING manual verification
  ([MCP_HOSTS.md](../integration/MCP_HOSTS.md)).
- **NAT64 over-blocking** - addresses in `64:ff9b::/96` are treated as non-public even when the embedded
  IPv4 address is public, so IPv6-only networks that rely on DNS64/NAT64 cannot fetch IPv4-only sites
  (conservative SSRF policy, REQ-SEC-001).
- **Warm replay trade-off** - a warm repeat replays the cold request's fetch plan (ADR-0009). Live
  warm p50 is 90.4 ms ([run 47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958); it was 1719 ms before). An incomplete (`PARTIAL`) cold
  result therefore stays the same on warm repeats until its cached failures expire (30 s to 1 h, and
  sooner when the request's max age is shorter). Set `cache.replay_cached_attempt_cost: false` to let
  warm requests try further sources instead (REQ-CACHE-003).
- **CPU work is not interruptible** - extraction runs in worker threads and ranking/dedup run on the event
  loop; a deadline or cancellation takes effect at the next await. Dedup is bounded (REG-013) but the
  pipeline has no CPU-time budget (REQ-BUD-004).
