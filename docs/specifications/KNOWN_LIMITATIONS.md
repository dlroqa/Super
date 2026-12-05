# Known limitations

Current as of this branch. Each item links to a requirement ID.

- **Live provider access not yet verified in CI** - SearXNG integration is tested against recorded
  responses; live behaviour needs a manual `live-integration` run (REQ-MVP-002), which GitHub will only
  dispatch after the workflow exists on the default branch (PR #1 merge, owner decision). The same applies
  to the `benchmarks` workflow.
- **`compose.yaml` not exercised in CI** - the image is built and smoke-tested; the two-service compose
  stack has not been run in CI.
- **No LICENSE** - awaiting owner decision; the project must not be redistributed or published until one
  is chosen (REQ-GOV-007). Publishing is not implemented (REQ-GOV-008).
- **Coverage is heuristic** - lexical/stemmed matching plus value "slots" (dates, prices, numbers); it is
  not factual verification and can mark a fact resolved by an irrelevant mention (REQ-BUD-007).
- **Token counts are estimates** - conservative bytes/3; no model tokenizer (REQ-EVD-007).
- **Static extraction only** - no JavaScript rendering, no PDF/Office parsing; such pages fall back to
  search snippets (`snippet_only: true`) (REQ-EXT-005, REQ-EXT-006).
- **No semantic ranking/dedup or LLMLingua** - optional Phase 5 features (REQ-RANK-006, REQ-QRY-005,
  REQ-EVD-003). Ranking weights are uncalibrated (REQ-RANK-005).
- **Authority signal is provisional** - cross-query agreement or admin overrides, not source quality
  assessment. Contradictions are retained but not explicitly flagged (REQ-RANK-004).
- **TTL by requested freshness, not content class** (REQ-CACHE-006).
- **Foundational auth only** - single static bearer token; no OAuth, per-tenant quotas, audit log or
  per-client rate limiting (REQ-SEC-009, REQ-SEC-012). Do not expose publicly.
- **Process-local limits** - concurrency limits and single-flight are per process.
- **Telemetry** - stderr logs only; no OpenTelemetry export (REQ-TEL-001).
- **Benchmarks** - 10-case fixture suite measuring backend behaviour only; Baselines A/C, live latency,
  host inference savings, CPU/memory are NOT MEASURED (REQ-TST-006).
- **MCP cancellation** - engine-level cancellation is tested; protocol-level `notifications/cancelled`
  is handled by the SDK but not yet covered by a dedicated test (REQ-IF-007).
