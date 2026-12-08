# ADR-0028: Optional shared resource controls on Redis/Valkey

- Status: **accepted** (implemented; CI verified on `224a642`: ci 47944302846 and 47944290356)
- Date: 2026-12-07
- Requirements: REQ-SEC-009 (rate limits), REQ-SEC-012 (tenant and global limits, recovery).
  Related: ADR-0010 (per-client limits in memory per process) and ADR-0027 (OAuth tenants).
- Directive: [V05 §25–§26](../specifications/V05_DIRECTIVE.md)

## Context

ADR-0010 keeps each client's rate limit, concurrency limit and daily quota in memory, per
process. Two consequences follow:

- With N instances behind a load balancer, every limit is multiplied by N.
- A restart resets every daily quota.

V05 authorizes optional shared controls on a free, self-hosted Redis-compatible server. It
forbids paid managed databases and forbids making the shared backend required for local use. It
also asks for an explicit outage policy.

## Decision

`src/dre/transports/shared_limits.py` is enabled only by `DRE_SHARED_LIMITS_URL`
(`redis://` or `rediss://`). Without it nothing changes, and `AccessController` from ADR-0010 is
used as before.

- **One atomic Lua script per admission.** It checks and updates global concurrency, the
  per-client daily quota, per-client concurrency and the per-client token bucket in a single
  step on the server, so no request can slip between a check and its accounting. Time comes from
  the server's `TIME`, so instance clocks never disagree about the quota day (UTC) or the token
  refill.
- **Leases.** Each admitted call holds a lease: a sorted-set member scored by its expiry.
  Request deadlines are capped at `admin_ceilings.max_deadline_s`, so a lease lasts that cap
  plus 30 s and never needs renewal. Release removes the lease at once. The leases of a crashed
  or killed instance expire by themselves.
- **Keys** are `{prefix}:...`. The braces are a hash tag, so all keys share one slot and the
  script can also run on a cluster. `DRE_SHARED_LIMITS_PREFIX` separates deployments that share
  one server.
- **Outage policy** (`DRE_SHARED_LIMITS_ON_OUTAGE`). An outage is a connection failure, a
  0.5 s timeout or an error reply.
  - `fail_closed` (the default) denies every call with `limits backend unavailable` and
    `Retry-After: 5`.
  - `local_fallback` applies this process's in-memory limits from ADR-0010. They are bounded,
    never unlimited.
  - In both cases the first failure is audited (`shared_limits_unavailable`, with the policy),
    and so is the recovery (`shared_limits_restored`).
- **Client.** A minimal RESP2 client over anyio: `AUTH`, `SELECT`, `EVAL`. It adds no
  dependency, and `rediss://` uses TLS with certificate and hostname verification. Credentials
  come only from the URL, which is a secret, and are never logged. Commands go over one
  connection, serialized, and it reconnects after any error.
- **Where it applies.** The REST server (`dre serve`) and MCP Streamable HTTP. stdio serves one
  local user and keeps the in-memory controller.

## Alternatives considered

- **The `redis` Python package.** Rejected because it is a new runtime dependency for four
  commands. The protocol subset is small and fully tested against a real server.
- **A database (SQLite file) shared between processes.** Rejected because it does not span
  hosts, and file locking on network filesystems is unreliable.
- **Leases with heartbeats.** Rejected because hard deadlines make a fixed TTL sufficient and
  simpler.

## Consequences

- Limits hold across instances and across DRE restarts. CI shows four processes racing for a
  quota of 25 get exactly 25.
- Quotas live in the server. If Valkey or Redis restarts without persistence, the quotas are
  reset, so operators should enable AOF or RDB. That is a server setting, not checked by DRE.
- Admission costs one round trip to the server, measured on loopback in CI. There is no capacity
  estimate.
- A crashed instance's slots stay occupied until its leases expire: at most `max_deadline_s` +
  30 s.
- Verification: `tests/security/test_shared_limits.py` runs in the `shared-limits` CI job
  against a `valkey/valkey:8.1.12` service container, pinned by digest. With
  `DRE_REQUIRE_VALKEY=1` the job fails instead of skipping. The tests cover:
  - quota shared across instances and across a DRE restart;
  - shared rate limit;
  - per-client and global concurrency under contention;
  - lease expiry after a crash;
  - fail_closed, local_fallback and timeout outages, with audit;
  - a multi-process exact quota;
  - two REST instances sharing one quota;
  - a multi-instance load test that never exceeds the global cap and leaks no lease.
- Not done: audit-log retention in a shared store, and per-tenant policies beyond the existing
  per-client limits. REQ-SEC-012 stays IN_PROGRESS.
