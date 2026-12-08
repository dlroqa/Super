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
   - Test bound: 150 ms (`tests/security/test_strict_profile.py`), passing on Linux CI
     (ci 47919194658).
2. **Atomic reservations (strict).** Each document's allowance is
   `min(cap, CPU left unreserved, CPU left / extraction slots)`. It is reserved before dispatch
   and released afterwards, while the actual CPU is charged separately. The sum of in-flight
   allowances never exceeds the request's CPU left.
3. **Whole-request bound in strict.** Parsing in workers is bounded by `cpu_ms` plus one
   supervisor overshoot per document in flight.

   In-process stages are not covered by a kernel kill. Ranking, scoring, dedup, coverage,
   compression and serialization run in the server process and are checked at stage boundaries
   only (ADR-0017). Their cost is bounded **structurally** instead:
   - at most `page_fetches` documents per request;
   - at most `defaults.max_analyzed_chars_per_document` (200,000) characters analysed per
     document (REG-030; the rest is disclosed as a partial extraction);
   - at most 20 facts and an 8,192-character objective.

   `benchmarks/eval_inprocess_cpu.py` measures the worst case these allow: deep mode, 20 pages
   of 2,000,000 characters, 20 facts, a maximum-length objective.
   - **4.6–4.9 s** of service-thread CPU locally (Python 3.14), below the deep profile's 12 s.
   - Before REG-030 the same input took **355 s**. Per-fact re-tokenization of every passage,
     a 64-operation-per-shingle SimHash recomputed every round, and a per-character Unicode
     loop made the cost grow with facts × passages × rounds.

   The strict whole-request CPU bound is therefore `cpu_ms` (workers) plus one overshoot per
   document in flight plus the measured in-process worst case. That last term is a measurement
   on one machine, not a kernel guarantee.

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
- End to end in a memory-limited container (`scripts/container_strict_check.py`, CI
  `container` job, real image, `--memory 768m --memory-swap 768m`):
  - the ceiling is detected (805306368 bytes) and every strict protection is available;
  - strict completes a research request;
  - a worker under `RLIMIT_AS` ends with `memory_limit`;
  - a worker allowed 4× the ceiling is killed by the kernel OOM killer (`killed`), while the
    service process survives and the pool serves again;
  - without `--memory`, strict exits 2 with one error line. Before, it printed a traceback,
    which is now fixed.

  All of this passed locally with Docker and in the CI `container` job (run 47948712543 on
  `486cc0d`).
- CI on `486cc0d`: the in-process worst case measured **2,755 ms** on the runner (integration
  job, JUnit property `inprocess_cpu_ms`; bound 12,000 ms). REQ-BUD-004 is VERIFIED.
