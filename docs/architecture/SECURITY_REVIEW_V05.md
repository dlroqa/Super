# Security review, v0.5 convergence (2026-12-08)

## Scope and method

- **Scope (V05 §32):** the integrated v0.5 code on `feature/v05-security-review`. That branch
  merges both open PR stacks:
  - #21 → #24 (OAuth/OIDC) → #25 (shared limits) → #26 (release mechanics) → #27 (audit
    retention);
  - #21 → #22 (parser sandbox) → #23 (strict Linux profile) → #28 (REG-031) → #30 (REG-033),
    plus #29 (parser fuzzing).

  The review covers the 22 areas the directive lists. Each is re-checked against the code, not
  only against earlier reviews ([V03](SECURITY_REVIEW_V03.md), [V04](SECURITY_REVIEW_V04.md),
  [production plan](SECURITY_REVIEW_2026-12.md)).
- **What this is not.** This is an engineering review by the implementing agent. **It is not an
  independent penetration test**, and no independent professional test has been done. **DRE
  must not be exposed publicly.** Nothing in this review authorizes public deployment.

### Methods used, and not used

| Method | Done? | What exactly |
|---|---|---|
| Automated security tests | yes | `tests/security/` (17 modules) and the regression suite run in every CI `unit`/`security` job on Linux, macOS and Windows; the Valkey-backed tests run in the `shared-limits` job; the container `strict` checks run in the `container` job |
| Static analysis | yes, automated | `bandit -r src`, `ruff` with the `S` (flake8-bandit) and `ASYNC` rule sets, and `mypy` in CI. No semantic analyzer (CodeQL, Semgrep) is configured |
| Dependency scanning | yes, automated | `pip-audit --strict` over the locked requirements in the CI `security` job; Dependabot; the dependency record in ADR-0003 is checked by `check_docs.py` |
| Threat-model review | yes | [THREAT_MODEL.md](THREAT_MODEL.md) updated for v0.5 boundaries (identity provider, shared-limits backend, release pipeline, hostile documents) |
| Controlled penetration-style tests | yes, limited | Agent-written hostile inputs against local processes only: SSRF and rebinding probes, hostile tokens against a local signing key, hostile documents and seeded fuzzing (REG-032), a fake RESP server sending malicious replies (REG-034), container OOM and CPU kills. Nothing was run against third-party or public services |
| Independent professional penetration testing | **no** | Not performed. Required before any public or multi-tenant deployment (owner decision) |

## Findings of this review

| # | Area | Finding | Severity | Resolution |
|---|---|---|---|---|
| 1 | Shared resource controls | **REG-034.** The RESP reply parser trusted the server. Bulk lengths, array sizes and nesting were unbounded. A malformed integer or undecodable bytes raised `ValueError`/`UnicodeDecodeError`, and a missing delimiter raised `DelimiterNotFound`. An admission reply of the wrong shape raised `IndexError`/`TypeError`. A misbehaving backend, the wrong service on the port, or a man in the middle of a plain `redis://` connection could force unbounded buffering or recursion. It could also bypass the configured outage policy with an unexpected exception | Medium (availability; needs a hostile or wrong backend, or plain-text network position) | **Fixed.** Replies are capped (line 64 KiB, bulk 1 MiB, array 64, depth 4). Any malformed reply closes the connection as `BackendError("protocol error")`. The admission reply shape is validated, so `fail_closed`/`local_fallback` always decides. `tests/security/test_resp_protocol.py`: 15 tests against a fake server, 13 of which fail on the previous code. Use `rediss://` across hosts (DEPLOYMENT) |
| 2 | Parser isolation / archive attacks | **REG-032** (found by the §20 fuzzing, PR #29). Three OOXML exceptions escaped `extract_office_sync` instead of `DocumentRejected`: corrupt deflate, an unsupported ZIP version and an unknown XML encoding | Low (contained by the worker as `parse_error`) | **Fixed** in PR #29; seeded fuzzing in CI ([DOCUMENT_FORMATS.md](DOCUMENT_FORMATS.md)) |
| 3 | CPU exhaustion | A 2,000,000-character HTML page of small elements costs about 9.2 s of trafilatura CPU. Trafilatura checks its tree bound on its output only | Medium in `off` mode (the default); none in `process`/`strict` | **Accepted, documented.** In `off` the CPU budget is cooperative: the abandoned thread runs on and holds one of 4 extraction slots, so a sustained attack can occupy extraction capacity. `process`/`strict` kill the worker at 2 s. Operators who fetch untrusted pages at volume should run `process` or `strict` (KNOWN_LIMITATIONS) |
| 4 | Authentication | The JWKS URI is fetched without the SSRF network policy | Informational | **Accepted.** The URI is operator-configured (the identity provider may legitimately be internal). The fetch is HTTPS only, with no redirects, a timeout, size and key-count caps, and rate-limited refresh. Clients cannot influence it (ADR-0027) |
| 5 | Threat model | THREAT_MODEL.md still described v0.1 residual risks (no OIDC, process-local limits, no audit integrity, no SBOM) | Documentation | **Updated** in this branch |

No other area produced a new finding. The per-area review follows.

## Area-by-area review

Numbers in parentheses are collected test cases (parametrized cases counted).

| Area | Controls in the code | Evidence | Residual risk |
|---|---|---|---|
| SSRF | URL policy: scheme, port, credentials, local names (trailing-dot and percent-encoded forms), private, link-local, ULA, NAT64, 6to4, Teredo and mapped addresses. Every resolved address is validated at connect time, and the validated IP is dialed. Environment proxies are ignored | `test_ssrf.py` (42 collected tests); live workflow probes from a real runner | IPv6 transition ranges beyond the listed set; no browser (none implemented) |
| DNS rebinding | Resolve and dial in one step (`GuardedNetworkBackend`); Host/Origin allow-list on HTTP transports | `test_dns_resolving_to_private_is_blocked_at_connect`, `test_real_client_refuses_rebound_name`, `test_rest_auth_and_host_checks` | — |
| Redirect validation | Every hop is re-validated; a bounded redirect count | `test_redirect_to_metadata_endpoint_blocked`, `test_redirect_loop_bounded` | — |
| URL normalization | Canonicalization before policy and caching. Obfuscated IP literals (octal, hex, integer) are refused | `test_validate_url_blocks` | — |
| Provider configuration | The search endpoint is the only trusted internal destination, matched narrowly. The spend ceiling defaults to 0, so a provider of unknown cost is refused | `test_trusted_endpoint_is_narrow`, budget tests | The endpoint is trusted as configured |
| Untrusted web content | The pipeline is fixed code. Content cannot change configuration, budgets or credentials. The heuristic filter drops instruction-like passages. Every packet carries an untrusted-content notice | `test_untrusted_content.py`, REG-005 | Heuristics are bypassable: hosts must treat evidence as data |
| Parser isolation | Opt-in worker processes. On Linux x86_64/aarch64 they run under `no_new_privs` and a seccomp deny-list (sockets, exec/fork, file opens, path-based filesystem changes, signals), with `RLIMIT_NOFILE`, `RLIMIT_AS` and `RLIMIT_CPU`. The environment is sanitized and IPC is JSON only. PDF and Office are parsed only in workers. `strict` fails closed | `test_isolation.py` (11), `test_parser_sandbox.py` (9), `test_*_isolation.py`, `test_parser_fuzz.py` (30) | macOS has no syscall boundary or memory limit, and Windows only a wall-clock kill. HTML runs in-process by default |
| CPU exhaustion | Per-request cooperative budget (ADR-0017). Workers: a supervisor (20 ms poll, Linux) plus `RLIMIT_CPU`. `strict` reserves CPU atomically. REG-030 caps in-process analysis at 200,000 characters per document (deep worst case 2.8 s on CI, 4.6–4.9 s locally) | `test_strict_profile.py`, `test_inprocess_cpu_reg030.py`, container job | Finding 3; in-process stages are bounded by measurement, not by the kernel |
| Memory exhaustion | Byte and parser caps; `RLIMIT_AS` per worker; in `strict`, a required cgroup v2 `memory.max`, with the OOM killer choosing workers (`oom_score_adj` 1000) | `test_memory_exhaustion_is_contained`, `container_strict_check.py` (worker `killed`, service survives) | Checked in one container configuration (768 MB, no swap) |
| Archive attacks | Central-directory pre-checks: entries, total size, per-entry size, compression ratio, unsafe paths, encrypted entries, macros. Actual-byte reads are bounded. DTD and ENTITY declarations are refused. Nested archives and embeddings are never opened | `test_office.py`, `test_parser_fuzz.py`, `documents` benchmark (17/17 hostile) | — |
| Authentication | Static per-client tokens stored as SHA-256 and compared in constant time; a remote bind requires credentials. Optional OAuth 2.1/OIDC resource server: exact issuer, asymmetric algorithms bound to key type, `exp`/`aud`/`sub` required, bounded JWKS | `test_access_control.py` (16), `test_oauth.py` (9), `test_http_transport_security.py` | Static tokens never expire. OIDC: no introspection or revocation before `exp`, and tested with local keys only |
| Authorization | One research scope (OIDC `scope`/`scp`). Per-client limits; static IDs cannot claim the OIDC namespace | `test_oauth.py::test_static_ids_cannot_claim_the_oauth_namespace` | No roles or RBAC (KNOWN_LIMITATIONS) |
| Tenant isolation | Tenant identity comes from the validated credential (`oidc.<alias>.<hash(sub)>`), never from the request. Cache and archive scopes are per client. The document cache holds public pages only | `test_rest_endpoint_metadata_challenge_and_tenant_isolation`, `test_tenant_scope_never_contains_secret`, cache tests | One process serves all tenants: no OS-level or storage separation |
| Shared resource controls | Optional Valkey/Redis: an atomic Lua admission script, leases with TTL, outage policies, TLS through `rediss://` | `test_shared_limits.py` (17, real Valkey in CI), `test_resp_protocol.py` (15) | Finding 1 fixed. The backend is trusted for counts. A single backend instance is a shared failure point (`fail_closed` default) |
| Cache boundaries | Keys include scope, provider fingerprint and pipeline version. Freshness policy. Query text is never stored in document entries | `test_cache.py`, `test_warm_cache.py` | Local SQLite file permissions are the operator's |
| Audit integrity | Opt-in keyed HMAC chain. `dre audit-verify` detects modification, insertion, removal and reordering. Opt-in bounded retention with chained segment records, verifiable after old files expire | `test_audit_chain.py` (9), `test_audit_retention.py` (13) | Truncation of a chain's tail needs an external anchor; no central audit store |
| Telemetry privacy | Query redaction on by default. Metrics are low-cardinality. OpenTelemetry is off by default (the exporter is the operator's). Audit stores objectives as a SHA-256 prefix only | `test_telemetry_metrics.py`, REG-029 tests | An operator-enabled exporter receives span attributes |
| Secret handling | Secrets come from the environment or files, never from requests. Tokens never appear in logs, audit records or error bodies. Workers get a sanitized environment. The shared-limits password stays in the service process | `test_worker_environment_has_no_credentials`, `test_audit_fingerprint_is_keyed` | No secret manager integration |
| Dependency vulnerabilities | Locked `uv.lock`; `pip-audit --strict` in CI; Dependabot | CI `security` job on the review commit (below) | Point-in-time; new advisories appear daily |
| Supply-chain integrity | SHA-pinned actions; pinned base image digest; reproducible builds checked (two builds must be byte-identical); CycloneDX SBOM cross-checked with `uv export`; the release workflow uploads nothing | `release-mechanics` CI job, `test_release_check.py` (16) | Nothing is signed or published (no release authorization); no SLSA provenance |
| Graceful shutdown | In-flight calls complete; workers are terminated; no orphan processes | REG-021 test, `test_shutdown_leaves_no_worker_processes`, load test (8/8 in-flight completed) | — |
| Failure recovery | Worker restart budget; the pool serves again after crashes, OOM and CPU kills; shared-limits outage policies; the CLI fails closed with exit 2 | `test_restart_budget_is_bounded`, `test_*_isolation.py`, `test_resp_protocol.py` | A restart storm beyond the budget fails fast by design |

## Unresolved risks and mitigations

1. **No independent penetration test.** Mitigation: loopback default, and no public deployment.
   An external test is an owner decision before any exposure.
2. **CPU-heavy HTML in the default mode** (finding 3). Mitigation: run `isolation.mode:
   process` or `strict` for untrusted volume; `extraction_timeout_s` bounds request latency.
3. **Single-process tenancy.** Tenants share one process and its memory. Mitigation: per-tenant
   scopes and limits. A strong isolation requirement needs separate deployments.
4. **Static tokens never expire.** Mitigation: use OIDC where expiry and rotation matter, and
   rotate client files.
5. **Platform gaps.** macOS and Windows workers lack syscall and memory boundaries. Mitigation:
   `strict` is Linux-only and refused elsewhere.
6. **Audit tail truncation** cannot be detected without an external anchor. Mitigation: ship
   records to an append-only store (operator).
7. **Shared-limits backend trust.** Mitigation: `rediss://`, network policy and an ACL user,
   with `fail_closed` by default.
8. **Unsigned artifacts.** No signing or provenance until a release is authorized.

## CI evidence

On the integrated head `0064785`:

- [ci 47985756518](https://github.com/dlroqa/Super/actions/runs/47985756518) (pull_request) and [ci 47985747613](https://github.com/dlroqa/Super/actions/runs/47985747613) (push) passed all 14 jobs:
  - lint and types;
  - unit on Ubuntu (Python 3.11–3.13), macOS and Windows;
  - integration, MCP compliance and host interop;
  - security (`pip-audit --strict`, `bandit`, regression);
  - build, container (with the strict checks), release mechanics;
  - shared limits against a real Valkey.
- Documentation passed (47985756516, 47985747656).
- [Benchmarks 47985756526](https://github.com/dlroqa/Super/actions/runs/47985756526) concluded **failure**:
  - all fixture reports were VALID_PASS (discovery, documents, isolation with parity 0/75,
    ranking, representation, telemetry, baseline), and so were load and the 5 live-discovery
    conditions;
  - 4 live-benchmark reports were INVALID_ENVIRONMENT, because the search provider returned no
    results (8/8 cases `provider_empty`). They are not evidence for or against this code;
  - the discovery report is identical per case to PR #30's fully passing run 47984230727.
- Worker cold start was 736 ms, against 423.6 ms in the #30 run. Local measurement of both
  branches shows no difference (568–615 ms against 579–703 ms), so this is treated as runner
  variance, as with the earlier 663.5 ms reading. It is not proven.

## Addendum 2026-12-08: V05-RC residual-risk re-assessment (V05-RC §29)

This is an engineering re-assessment on the acceptance branch. It is **not an independent
penetration test**. No paid security service was used. An independent external test remains an
outstanding consideration before any public or multi-tenant production exposure.

| Area | Re-assessment | Evidence |
|---|---|---|
| Parser resource exhaustion (finding 3) | **Worse than recorded, then partly fixed.** REG-035: timed-out `off`-mode threads gave back their slot and stacked without a cap. Fixed: the cap now holds, so sustained hostile input starves instead of stacking. `off` still has no running-CPU or memory limit (REQ-BUD-004 reopened). | ADR-0030; REG-035 test; `default_extraction` CI diagnostic |
| Strict Linux enforcement | Holds on CI: kill at allowance +40 to +56 ms; no CPU after return; workers gone after close. New test: failed workers release every CPU reservation. | `test_strict_profile.py`; benchmarks `default_extraction` |
| Seccomp sandbox boundaries | Unchanged. Linux x86_64/aarch64 only; macOS and Windows have no syscall boundary. | `test_parser_sandbox.py` |
| SSRF, DNS rebinding, redirects | Unchanged and still verified. The browser gate reuses the same URL policy for future subrequests (14 refused probes). | `test_ssrf.py`; `test_browser_admission.py` |
| Browser activation (REQ-SEC-005) | New fail-closed gate. No browser exists, and none can be enabled. | ADR-0029 |
| JWT validation, JWKS trust | The accepted exception (JWKS fetch outside the research SSRF policy) is confined to operator configuration. **New test:** `jku`, `x5u` and an embedded `jwk` in a token are ignored; the only fetch is the configured URI; a token from another issuer triggers no fetch. | `test_token_headers_cannot_redirect_the_jwks_destination` |
| Tenant isolation, cache boundaries, archive isolation | Unchanged (single-process tenancy remains a documented risk). | as before |
| Shared controls, RESP handling (REG-034) | Preserved. Malformed replies take the configured outage path. | `test_resp_protocol.py` in the `security` job |
| Audit retention, graceful shutdown | Unchanged. | as before |
| Dependency vulnerabilities | `pip-audit --strict` passes in the `security` job on the acceptance commits. Point in time. | CI `security` |
| Secret handling | The Fireworks key is read only from the Codespaces secret, sent only in the Authorization header to a fixed HTTPS endpoint with no redirects, never logged or stored. Staged diffs and records were scanned for it before each commit (never present). No credential reaches CI. | `test_fireworks_pilot.py` (redaction, CI refusal) |
| Real-world documents | A real 58-page PDF needs 5.7 s of extraction CPU (killed and disclosed under `process`/`strict` defaults). The 200k analysis cap truncates long documents (disclosed). | REAL_WORLD_EVAL.md |

Accepted residual risks, with scope:

1. The `off` isolation default limits neither running CPU nor memory. It is safe only for trusted
   input. Use `process` for untrusted content, and `strict` (Linux) for volume or multi-tenant use.
   The default change is prepared, not applied (ADR-0030).
2. There is no hard whole-request CPU ceiling in any profile. In-process stages are bounded by
   measurement (7.5 s deep worst case locally).
3. Single-process tenancy, static tokens without expiry, no RBAC: as before.
4. Lexical coverage can report COMPLETE with a wrong value on real documents. This is a
   correctness risk, not a security one, but hosts must treat COMPLETE as heuristic.
5. No independent penetration test. DRE must not be exposed publicly.
