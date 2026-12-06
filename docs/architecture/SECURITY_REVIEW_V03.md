# Security review, v0.3 (2026-12-06)

- **Scope:** the review items in V03 §24, applied to the code on `feature/v03-security-review`,
  which is stacked on PRs #6–#11. It covers what v0.3 added: the compact representation and
  canonical archive (ADR-0015), the CPU budget (ADR-0017), the load test (REQ-TST-007) and
  metrics (ADR-0018). It also re-checks the v0.2 findings in
  [SECURITY_REVIEW_2026-12.md](SECURITY_REVIEW_2026-12.md).
- **Method:** code review, plus the CI-run load test, which exercises the access controls end to
  end. **This is not a penetration test. DRE must not be exposed publicly.** Its static-token
  access control is not production-grade multi-tenant security.

## Findings

| # | Area | Finding | Severity | Resolution |
|---|---|---|---|---|
| 1 | Canonical archive retention | Expired packets were pruned only when their own scope wrote again. A client that stopped calling, or packets left by a previous process, stayed on disk past `max_age_s`. `load()` refused them, but the files, which include the objective echo, remained | Medium (privacy) | **REG-022 fixed.** Every scope is swept at start-up and at most once a minute during writes. Stale temporary files from interrupted writes are removed. Only directories the archive creates are touched. Test `test_reg022_archive_expires_every_scope` |
| 2 | Audit retention | The audit log used a plain `FileHandler`. After `logrotate` renamed the file, records kept going to the rotated file, so retention could not be enforced without a restart | Medium (operability, retention) | **REG-023 fixed.** On POSIX the audit log uses a `WatchedFileHandler`, which reopens the file when it is rotated. DRE still deletes no audit records itself: retention is the operator's `logrotate` policy (DEPLOYMENT.md). Test `test_reg023_audit_log_follows_rotation` |
| 3 | Resource cleanup on shutdown | SIGTERM killed `dre serve` and `dre-mcp` (HTTP) before `engine.aclose()` | Low | **REG-021 fixed** in PR #10. Calls in flight drain and the process exits 0 (load test `shutdown_graceful`, CI) |
| 4 | Token entropy | v0.2 finding 1 was left open: no generator command | Low | `dre token` prints a 256-bit token and the SHA-256 to register. `DRE_AUTH_TOKEN` still needs at least 24 characters. Randomness cannot be verified, so the docs require generated tokens |
| 5 | Tenant isolation, cache boundaries | Search-cache keys are scoped per client and the public-document cache is shared (INV-010). The canonical archive uses one directory per scope, named by SHA-256, and never lists across scopes. Request ids are validated against `[0-9a-f]{8,64}` | None | Unchanged. CI evidence: load test `isolation_scoped_search_cache` (run 47656700932) and `test_archive_scoped_bounded_and_private` |
| 6 | Compact-to-canonical access | The canonical packet is never served over a network transport, never offered to the model, and has no second tool or MCP resource. Lookup is in-process only (`CanonicalArchive.load(scope, id)`) | None | Unchanged (ADR-0015) |
| 7 | Authentication / authorization | Static bearer tokens, compared in constant time against SHA-256 digests. There is one read-only tool, so there are no roles. Missing or wrong tokens get 401 | Accepted limitation | CI evidence: load test `auth_refused`. OAuth/OIDC is still planned (REQ-SEC-012) |
| 8 | Rate limits, quotas, concurrency | Per-client token bucket, daily quota and concurrency cap, plus a global admission cap on REST and MCP HTTP | None | CI evidence: load test `rate_limit_enforced`, `quota_enforced`, `per_client_concurrency_enforced`, `global_cap_enforced`, `disconnect_releases_slot` |
| 9 | Restart behaviour | Limits and quotas are in memory and reset on restart. Archive expiry now also applies across restarts (finding 1) | Accepted limitation | Documented (KNOWN_LIMITATIONS). Distributed limits are planned |
| 10 | Cross-tenant interference (DoS) | Extraction threads (`max_concurrent_extractions`, 4) and the CPU budget are engine-wide and cooperative (ADR-0017). A page whose parse never finishes holds one slot until it does, and the request stops waiting after `extraction_timeout_s`. If pathological pages took every slot, other tenants' extractions would wait up to their own timeout and return PARTIAL. The process does not crash or grow without bound. Callers cannot choose pages directly; they come from search results | Low | Documented. Parser input is bounded by `max_parse_chars`. Process isolation for parsers is the EXT-006 plan ([ADR-0019](../decisions/ADR-0019-document-extraction-plan.md)) |
| 11 | Telemetry privacy | Metric label names are closed and values are sanitized, so request ids, client ids, objectives, queries, URLs and evidence never become metric series. The OpenTelemetry bridge is off by default and bundles no exporter | None | Test `test_engine_records_request_stage_cache_and_encoding_metrics` (privacy assertions) |
| 12 | Audit-log privacy | Records hold the client id, outcome and an HMAC of the objective. They hold no token, objective text, query or URL. Failed authentications are sampled per peer | None | Unchanged since v0.2 (findings 7 and 8 there) |
| 13 | Worktree provenance (V03 §24) | No unexplained changes appeared during v0.3 work. Every modified file at each session start was traced to this work stream before it was committed | None | No action |

## Not covered

- A penetration test, fuzzing of the HTML parser, TLS termination (the reverse proxy's job),
  and multi-process deployments.
- Browser rendering. There is no browser, and REQ-SEC-005 stays NOT_STARTED.

DRE stays unexposed (REQ-SEC-012 IN_PROGRESS) until the production gates in the v0.2 review plan
pass.
