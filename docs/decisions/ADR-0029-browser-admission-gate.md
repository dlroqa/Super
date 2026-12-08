# ADR-0029: Conditional REQ-SEC-005 and a fail-closed browser admission gate

- Status: **accepted** (owner interpretation, [V05-RC §8–§9](../specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md))
- Date: 2026-12-08
- Kind: security-critical change; governance extension (status `CONDITIONALLY_SATISFIED`)
- Requirements: REQ-SEC-005 ("Revalidate browser subrequests; sandbox browsers"). Related:
  REQ-EXT-005 (optional Crawl4AI browser fallback, NOT_STARTED), ADR-0011, ADR-0025, ADR-0026.

## Context

The master specification requires DRE to "revalidate redirects and all browser subrequests" and
to "sandbox browsers". DRE has no browser: static HTTP plus trafilatura is the baseline, and the
optional Crawl4AI fallback (REQ-EXT-005) was never started. REQ-SEC-005 was therefore
NOT_STARTED, and the v0.5 report asked the owner how to read it.

The owner decided (V05-RC §8): REQ-SEC-005 applies to browser rendering **when browser rendering
is implemented and enabled**. The requirement text stays as it is. A browser must not be built
just to satisfy it, and nothing may present a browser sandbox as implemented.

V05-RC §9 then requires an enforceable gate, not a README statement. The gate must keep the
baseline browser-free, and must make a future browser adapter impossible to activate without the
protections REQ-SEC-005 names.

## Decision

`src/dre/security/browser.py` is the only path by which a browser can become active.

| Check | Where | Refusal |
|---|---|---|
| `security.browser.rendering` is `disabled` (default) | settings validation and `admit()` | none: no browser |
| A budget profile has `browser_calls` > 0 while rendering is disabled | settings validation and `admit()` | a budget cannot enable rendering |
| `rendering: enabled` without `defaults.isolation.mode: strict` | settings validation and `admit()` | missing isolation |
| No adapter name, or the adapter is not registered | `admit()` | "not available in this build" (always, today: none is registered) |
| The adapter does not implement `BrowserAdapter` | `admit()` | refused |
| The adapter does not declare `BrowserIsolation(process_isolated, syscall_sandbox, network_via_subrequest_validator)` all `True` (truthy is not enough) | `admit()` | missing isolation |
| The adapter's `validate_subrequest` accepts any of 14 probe destinations: loopback, `localhost`, private IPv4/IPv6, link-local metadata, an obfuscated literal, embedded credentials, `file:`, `ftp:`, `javascript:`, `data:` | `admit()` | missing subrequest validation |

- `ResearchEngine.__init__` calls `admit()` before anything else starts, including the strict
  worker pool. Every transport (SDK, CLI, REST, MCP stdio and Streamable HTTP) builds its engine
  this way, so the check also covers settings built without validation (`model_copy`,
  `model_construct`).
- The CLI reports a refusal as `error: ...` with exit code 2 and no traceback, like a strict
  refusal.
- There is no environment variable and no request field for browsers: the request contract
  rejects unknown fields. There is no configuration switch that skips a check.
- `ssrf_subrequest_validator(settings)` gives a future adapter the fetcher's own SSRF URL policy.
  Registering an adapter does not admit it.
- Static extraction does not use this module and is unchanged.

### Governance extension: `CONDITIONALLY_SATISFIED`

The status set had no way to say "the condition that makes this requirement apply is absent and
is held absent by a verified gate". VERIFIED would claim a browser sandbox. NOT_STARTED would
hide the gate. Reclassifying the requirement as optional is forbidden (V05-RC §7).

The smallest extension is one new status with fixed semantics:

- **CONDITIONALLY_SATISFIED:** the requirement applies only under the condition stated in the
  row's `condition` key. That condition is currently absent, and a fail-closed gate keeps it
  absent unless the requirement is met. The gate is implemented and has recorded passing CI on
  the listed jobs, the same evidence rule as VERIFIED.
- It is **never** counted as VERIFIED. Matrices, the readiness register and reports list it
  separately.
- `scripts/gen_traceability.py` requires `condition` and `notes`, and recorded passing runs for
  every listed CI job. `--promote` moves a row that has a `condition` to CONDITIONALLY_SATISFIED,
  never to VERIFIED.
- `scripts/readiness_gate.py` requires such a row's register entry to have
  `remaining: [activation]`. It is reported in its own verdict row and never counted as open
  technical work.
- If a browser is ever implemented, REQ-SEC-005 leaves this status. It then needs its full
  original verification (a browser sandbox plus subrequest revalidation) to become VERIFIED.

## Verified guarantee (exact)

With this build and any configuration, environment or request, **no browser can be started**.
`rendering: enabled` fails at settings load (without `strict`) or at engine construction (no
adapter is installed), and the process does not serve. A future adapter can be admitted only if:

- isolation is `strict`;
- it declares process isolation, a system-call sandbox and full network mediation;
- its subrequest validator refuses all 14 probe destinations.

What the gate does **not** prove: that a future adapter's declared isolation is real. Those
declarations are claims that the gate checks for presence. A real adapter needs its own sandbox
tests before REQ-SEC-005 could become VERIFIED. The gate makes skipping that step a startup
failure, not a silent default.

## Tests

`tests/security/test_browser_admission.py` (27 tests, `security` and `unit` CI jobs) covers:

- the disabled baseline, and static extraction unaffected;
- an unavailable browser, and a missing adapter name;
- `off` and `process` isolation, through both configuration and the engine;
- six forms of missing or untrue isolation declarations;
- an accept-all validator, a scheme-only validator and a missing validator method;
- the SSRF validator refusing every probe;
- a compliant test adapter, to show the gate can be passed;
- bypass attempts: adapter registration, a browser budget, unvalidated settings, unknown values
  and keys, environment variables, request fields, and the CLI.
