# ADR-0026: Strict Linux profile: CPU supervisor and reservations, service memory ceiling, spend accounting

- Status: **accepted** (implemented; CI verification pending). REQ-BUD-004 stays **IN_PROGRESS**.
- Date: 2026-12-07
- Requirements: REQ-BUD-004. Related: ADR-0017 (cooperative CPU budget), ADR-0021 (process
  isolation), ADR-0025 (parser sandbox).
- Directive: [V05 §14–§16](../specifications/V05_DIRECTIVE.md)

## Context

REQ-BUD-004 (MASTER "Budgets") reads: "Estimated spend and CPU/memory limits; unknown cost not
zero". Before this change there were four gaps:

- CPU was cooperative per request.
- Worker CPU was killed by `RLIMIT_CPU` at 1 s granularity.
- Concurrent documents of one request each received `min(cap, CPU left)`. A request could
  therefore overshoot its budget by up to concurrency × cap.
- There was no service memory ceiling and no spend accounting.

## Decision

### Profiles

- **Portable** (`isolation.mode` `off` or `process`) runs on every platform. Guarantees differ by
  platform (README table).
- **Strict** (`isolation.mode: strict`) is Linux x86_64/aarch64 only and fails closed. It
  needs, at start:
  - hard CPU (`RLIMIT_CPU`) and hard memory (`RLIMIT_AS`) per worker;
  - the system-call filter (ADR-0025);
  - a service memory ceiling (below).

  Each worker must also confirm every protection (`STRICT_REQUIRED`). There is no silent
  downgrade.

### CPU

1. **Supervisor kill (Linux, every isolated mode).** While a document runs, the pool reads the
   worker's user+system CPU from `/proc/<pid>/stat` every `cpu_poll_s` (20 ms). Once CPU since
   dispatch exceeds the document allowance, it kills the worker (`cpu_limit`) and records the
   overshoot.
   - Enforcement latency is one poll interval plus the 10 ms `/proc` tick. The worker is
     single-threaded (`RLIMIT_NPROC` 0, seccomp), so CPU grows at most 1 s per wall second.
   - `RLIMIT_CPU` stays as the kernel backstop if the supervisor itself stalls.
   - Measured locally: **10 ms** overshoot for a 300 ms allowance.
   - Test bound: 150 ms (`tests/security/test_strict_profile.py`). CI measurement is pending.
2. **Atomic reservations (strict).** Each document's allowance is
   `min(cap, CPU left unreserved, CPU left / extraction slots)`. It is reserved before dispatch
   and released afterwards, while the actual CPU is charged separately. The sum of in-flight
   allowances never exceeds the request's CPU left.
3. **Whole-request bound in strict.** Parsing in workers is bounded by `cpu_ms` plus one
   supervisor overshoot per document in flight. In-process stages are not covered by a kernel
   kill: ranking, dedup, compression and serialization run in the server process and are
   checked at stage boundaries only (ADR-0017). Their input is size-bounded, but **their
   maximum overshoot has not been measured**. This is why REQ-BUD-004 stays IN_PROGRESS.

A cgroup `cpu.max` quota was considered and rejected for this purpose. It limits rate, not
cumulative CPU time (V05 §15), and needs cgroup delegation.

### Memory

| Layer | Mechanism | Enforced by |
|---|---|---|
| Per worker | `RLIMIT_AS` (`memory_mb`, virtual address space) | kernel; allocation fails and the worker reports `memory_limit` and exits |
| All workers | `workers × memory_mb` (bounded pool) | structure + kernel per worker |
| Inputs | download, decompression, frame, parse and output caps | application |
| Whole service (strict) | cgroup v2 `memory.max` on the service's cgroup or an ancestor (container `--memory`, systemd `MemoryMax=`) | kernel; **required** by strict (`service_memory_ceiling: required`) unless the operator explicitly sets `optional` |

Workers set `oom_score_adj` 1000, so if the service ceiling is reached the kernel's OOM killer
chooses a parser first, not the server and its other clients. DRE does not create cgroups. That
needs delegation or privileges, which V05 §16 says ordinary operation must not require. The
operator provides the ceiling.

### Spend

- Providers declare `cost_per_request_usd`; SearXNG (self-hosted) and the fixture declare 0.
- A provider that declares nothing has an **unknown** cost. It is charged
  `providers.unknown_cost_usd` (0.01) per request, never zero.
- Each profile has a `spend_usd` ceiling, default 0. A provider of unknown cost is therefore
  refused until its cost is declared or the ceiling raised. The request ends
  `BUDGET_EXHAUSTED` with a `spend_usd` limitation.
- Spend is checked before each request, retries included, and is an **estimate**, never a
  billed amount.

## Consequences

- Portable mode on Linux gains the supervisor kill (finer than 1 s). macOS and Windows are
  unchanged: no `/proc`, so there is no supervisor and the wall-clock kill remains the bound.
- Strict mode does not start on a host without a cgroup memory ceiling. Examples are a bare
  GitHub runner process or a developer shell without `MemoryMax`, unless the operator chooses
  `optional`.
- Remaining for REQ-BUD-004:
  - measure the worst case of the in-process stages on pathological maximum-size inputs and
    document it as the strict whole-request bound;
  - verify CI on Linux;
  - verify the cgroup ceiling end to end inside a memory-limited container.
