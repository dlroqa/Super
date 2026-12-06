# Security review of the access controls (2026-12-06)

**Scope:** the Phase 6 foundations from [ADR-0010](../decisions/ADR-0010-per-client-access-control.md):

- per-client tokens, cache scopes, rate limits, quotas and the audit log;
- the HTTP transports;
- the engine's shared resources.

**Method:** code review of `src/dre/transports/access.py`, `http_security.py`, `rest.py`,
`mcp_server.py` and `retrieval/scheduler.py`, against the items in section 13 of the v0.2 directive.

Fixes have tests in `tests/security/test_access_control.py` and `tests/unit/test_budget.py`
(REG-017). **This review is not a penetration test, and DRE is still not fit for public
exposure.**

## Findings

| # | Area | Finding | Severity | Resolution |
|---|---|---|---|---|
| 1 | Token entropy | `DRE_AUTH_TOKEN` must be at least 24 characters, but its randomness cannot be checked: "aaaa…" passes. Clients-file tokens are stored as unsalted SHA-256, so a leaked file allows offline guessing of *weak* tokens | Medium (weak tokens only) | Docs now require generated tokens (`secrets.token_urlsafe(32)`, 256 bits), which makes offline guessing infeasible. A slow KDF is not needed for random tokens. Open: no generator command |
| 2 | Timing | The presented token is hashed once and compared in constant time against every registered hash, with no early exit | None | No change |
| 3 | Auth scheme | `Bearer` was case-sensitive, while RFC 9110 makes the scheme case-insensitive | Low (interoperability) | Fixed; test `test_bearer_scheme_is_case_insensitive` |
| 4 | Isolation | Cache scope is `client:<id>` per client and `local` for stdio, so private search results are not shared. Public documents are shared by design (INV-010) | None | No change. Single process for all clients (see 11) |
| 5 | Rate / quota | Order: daily quota, then concurrency, then token bucket. Denied calls consume no quota | None | No change; test added |
| 6 | Global admission | REST capped concurrent calls across clients (a fixed 8). **MCP over HTTP had per-client caps only**, so many clients could queue unbounded work in one process | Medium (DoS) | Fixed: `security.http.max_concurrent_total` (8) applies to MCP HTTP (`AccessController.max_total`) and REST. Test `test_global_admission_cap_across_clients` |
| 7 | Audit flooding | Each failed authentication wrote one audit line, so a client sending bad tokens could fill the disk | Medium (DoS) | Fixed: per-peer sampling (first 5 per minute, then one `auth_failed_suppressed` count), at most 4 096 peers tracked. Test `test_auth_failure_audit_is_sampled_per_peer` |
| 8 | Audit privacy | Records carried a 12-hex-digit prefix of an **unkeyed** SHA-256 of the objective, so anyone with the log could confirm a guessed objective by hashing it | Medium (privacy) | Fixed: keyed HMAC-SHA256 (`objective_hmac`) with `DRE_AUDIT_KEY` (at least 16 characters, stable across restarts) or a random per-process key. Test `test_audit_fingerprint_is_keyed`. **Audit format change:** `objective_sha256` is now `objective_hmac` |
| 9 | Resource growth | One per-domain semaphore was kept for every domain ever fetched, for the engine's lifetime (REG-017) | Low (slow memory growth) | Fixed: idle semaphores are evicted above 1 024 domains, and semaphores in use are never dropped |
| 10 | Cancellation cleanup | The per-client slot is released in `finally` on both transports, also on cancellation. The engine cancels outstanding searches and fetches (REG-010, CI-tested) | None | No change |
| 11 | Restart behaviour | Rate, concurrency and quota state is in memory, so a restart resets daily quotas. Limits are per replica | Accepted limitation | Documented. A production plan is below |
| 12 | Brute force | Authentication failures are not throttled per peer. Throttling by peer address behind a reverse proxy would lock out every client sharing the proxy's address | Accepted | With 256-bit tokens, online guessing is infeasible. Failures are audited (sampled, finding 7) for alerting |
| 13 | Browser rendering | No browser in the baseline. REQ-SEC-005 (browser subrequest revalidation, sandbox) stays NOT_STARTED | n/a | No browser until its isolation is verified (ADR-0011) |

## Plan toward production (not implemented)

1. **Authorization:**
   - OAuth 2.1 / OIDC with a resource-server role, following the MCP authorization specification;
   - token expiry and rotation without restart;
   - scopes for the single read-only tool.
2. **Distributed limits:** move token buckets, concurrency counters and quotas to a shared store
   with atomic operations (for example Redis with a Lua script), keyed by client and UTC day, so
   restarts and replicas share state.
3. **Observability:**
   - OpenTelemetry traces and metrics (REQ-TEL-001), with redaction kept;
   - audit log shipping with retention and tamper evidence (append-only storage or a hash chain);
   - alerts on `auth_failed_suppressed` and `denied` rates.
4. **Isolation:** a process or container per tenant for high-assurance deployments, because the
   document cache is shared.
5. **Gates before any public exposure:**
   - an external penetration test;
   - load tests (REQ-TST-007) at the configured caps;
   - all of the above verified in CI.

DRE stays unexposed until then (REQ-SEC-012).
