# Security review, v0.4 (2026-12-06)

- **Scope:** V04 §29, applied to the code on `feature/v04-security-review`, which is stacked on
  PRs #14–#19. Priority goes to what v0.4 added or changed:
  - experimental source hints (ADR-0020);
  - isolated extraction workers (ADR-0021);
  - the PDF and Office parsers (ADR-0022, ADR-0023).

  The review also re-checks the v0.3 findings in [SECURITY_REVIEW_V03.md](SECURITY_REVIEW_V03.md)
  and the production plan in [SECURITY_REVIEW_2026-12.md](SECURITY_REVIEW_2026-12.md).
- **Method:**
  - code review;
  - tests that exercise each control through real worker processes;
  - the hostile-document sets of the `documents` benchmark.

  **This is not a penetration test, and parsers are not fuzzed. DRE must not be exposed
  publicly.** Its static-token access control is not production-grade multi-tenant security,
  and process isolation does not make public deployment safe.

## Findings

| # | Area | Finding | Severity | Resolution |
|---|---|---|---|---|
| 1 | Worker: local files and network | Extraction workers were already limited: no file writes (`RLIMIT_FSIZE` 0), no fork or exec (`RLIMIT_NPROC` 0), a sanitized environment and a temporary working directory. Two gaps remained. A worker could still **open and read local files**, and it could create sockets through `_socket` or native code, because only the Python `socket` module was patched. A parser exploit could therefore read, for example, a clients file or an SSH key, and return it as "extracted text" in evidence | Medium (confidentiality; needs a parser exploit) | **REG-027 fixed.** After a warm-up that loads every codec, trafilatura's settings and its lazy imports, the worker sets `RLIMIT_NOFILE` at its lowest free descriptor. From then on, any `open()`, `socket()` or `pipe()` fails with EMFILE, enforced by the kernel. Linux and macOS only. Tests: `tests/security/test_isolation.py::test_worker_capabilities_are_restricted` (read and raw-socket probes). Parity is unchanged (0/75 HTML documents), and every hostile-document outcome is unchanged. Local cold start rose by 57 ms (486 to 543 ms) |
| 2 | Extraction config read at request time | Trafilatura's settings file was read on the first extraction, and the first request's tree-size bound was cached for the worker's lifetime | Low (latent: the bound is constant per process) | Fixed as part of finding 1. The settings are read once, and each bound gets its own in-memory copy (at most 16) |
| 3 | Audit integrity | Audit records were plain JSON lines, so a modified or deleted line could not be detected | Medium (for any deployment that relies on the audit log) | **New, opt-in tamper evidence.** With `DRE_AUDIT_CHAIN=1` and `DRE_AUDIT_KEY`, each record carries `seq` and `chain`, a keyed HMAC over the previous `chain` and the record. Each process starts a new chain with a random nonce. `dre audit-verify FILES…` detects modified, inserted, removed and reordered records, unchained records and a wrong key, across rotated files. Truncation of a whole chain's tail cannot be detected without an external anchor (documented). Tests: `tests/security/test_audit_chain.py`. Off by default, so default records are unchanged |
| 4 | Source hints | Hints are an engine argument only. No transport accepts them: `src/dre/transports` has no reference to hints. They pass the URL policy and the SSRF-guarded fetcher, count against the ordinary budgets and cannot change scope | None | Unchanged. CI evidence: malicious-hint condition 0 fetches (benchmarks 47663559754), `tests/security/test_source_hints.py` |
| 5 | PDF parser | pypdf runs only in workers, which the configuration enforces (a model validator). JBIG2 is off, decoder output is capped, and page, character and stream caps apply. Hostile PDFs end in their expected outcome | None | CI evidence: `documents` VALID_PASS, 17/17 hostile documents contained (benchmarks 47667560204) |
| 6 | Office parser | Uses the standard library only. ZIP pre-checks come from the central directory, with bounded actual reads. DTD and entity declarations are refused. External relationships are dropped, embeddings are never opened and formulas are never evaluated | None | Same CI evidence. Legacy and macro formats are refused |
| 7 | Worker on root | `RLIMIT_NPROC` does not bind root | Accepted (documented) | The container image runs as uid 10001 (`USER dre`). `RLIMIT_NOFILE` binds root too, so finding 1 holds even for root |
| 8 | Platforms | Windows workers have no resource limits, and macOS has no memory limit | Accepted (documented) | Documents still require isolation. On Windows, a wall-clock kill and the input, output and frame caps are the only bounds (KNOWN_LIMITATIONS) |
| 9 | Worker IPC | JSON frames only (no pickle). Request and response frames are capped, and every response field is validated as untrusted, including locator spans and the locator syntax | None | Unchanged (ADR-0021 to ADR-0023 tests) |
| 10 | Worktree provenance | No unexplained changes appeared during v0.4 work | None | No action |

CI evidence for findings 1–3 comes from [ci run 47672323666](https://github.com/dlroqa/Super/actions/runs/47672323666) (Linux, macOS and Windows unit and
security jobs) and [benchmarks run 47672323607](https://github.com/dlroqa/Super/actions/runs/47672323607) on `3b27714`. All 21 reports are VALID_PASS.
The isolation report lists `no_new_descriptors: true` with 0/75 parity mismatches, and
`documents` contained 17/17 hostile documents.

## Production path (V04 §29): evaluated, not implemented

None of the following is part of the lightweight baseline. Each would be an optional component.

| Capability | Today | Proposed optional path |
|---|---|---|
| OAuth/OIDC | Static bearer tokens (SHA-256 compared in constant time) | MCP authorization specification: DRE as an OAuth 2.1 resource server validating JWT access tokens (issuer, audience, expiry) from an external identity provider. No embedded authorization server |
| Per-client identity | Client id from the token (`DRE_CLIENTS_FILE`) | Map the `sub` claim to the client id, so limits, cache scope and audit stay keyed by it |
| Token expiry and rotation | None; a restart reloads the clients file | JWT `exp` checks; reloading the clients file on SIGHUP for static tokens |
| Authorization | One read-only tool, so no roles | A single scope (`dre.research`); per-client mode caps (for example no `deep`) as a policy file |
| Persistent quotas, distributed rate limits, shared concurrency | Process-local token bucket, quota and caps; reset on restart | An optional Redis or Valkey backend: atomic Lua scripts per client and UTC day; a concurrency lease with a TTL. Process-local stays the default |
| Audit retention | Operator `logrotate` (REG-023) | Unchanged; ship records to append-only storage |
| Audit integrity | **Opt-in hash chain (finding 3)** | Anchor the last `chain` value externally (a log shipper or a periodic signed checkpoint) to detect tail truncation |
| Resource isolation | Opt-in worker processes with rlimits (ADR-0021) and the `RLIMIT_NOFILE` cap (finding 1) | seccomp-bpf (Linux) or a container per tenant for high-assurance use. Not a substitute for the other gates |
| Reverse-proxy deployment | Loopback by default; a token is required to bind remotely; Host checks (DEPLOYMENT.md) | TLS and request-size limits at the proxy; forward a trusted client identity only from the proxy |

The gates before any public exposure are unchanged: an external penetration test, the items above
verified in CI, and load tests at the configured caps. DRE stays unexposed (REQ-SEC-012
IN_PROGRESS).

## Not covered

- Fuzzing of the HTML, PDF and Office parsers. The hostile sets are hand-written and generated.
- A penetration test, TLS termination and multi-process deployments.
- seccomp or other syscall filtering. `RLIMIT_NOFILE` blocks new descriptors only. Syscalls that
  need none, such as `connect` on an inherited socket, are not filtered, but a worker inherits
  only stdin, stdout and stderr.
