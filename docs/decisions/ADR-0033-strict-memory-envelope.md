# ADR-0033: Strict-mode memory envelope and worker memory reservations (REG-039)

- Status: **accepted** (owner-authorized approach: [defect resolution directive §3–§4](../specifications/V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md))
- Date: 2026-12-09
- Kind: defect fix (resource control, security-relevant)
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015. Related: ADR-0021,
  ADR-0026, ADR-0030, ADR-0032.
- Code: [src/dre/isolation/envelope.py](../../src/dre/isolation/envelope.py),
  [src/dre/isolation/pool.py](../../src/dre/isolation/pool.py), engine start-up
  (`ResearchEngine._admit_memory`).

## Problem

REG-039: the strict container check was killed with no output in 3 recorded runs (for example
ci 48200983983 on `main` `ff1220b`). The kernel log shows one memcg OOM event with two kills:

1. the worker (`oom_score_adj` 1000, 748 MB anonymous memory), as designed;
2. 0.6–1.6 ms later, before the worker's memory was freed, the service (`oom_score_adj` 0, 34 MB).

`memory.oom.group` was 0. Worker OOM priority chooses the first victim; it does not guarantee
that the service survives. The cause is the configuration the kernel was allowed to reach:
the workers' permitted memory (`RLIMIT_AS`) was larger than what the cgroup had left. In the
check it was 4× the ceiling. The defaults (2 × 768 MiB workers) also exceed a 768 MiB ceiling.

## Decision

Never let the workers' **permitted** memory exceed what the cgroup has left for them.

A strict worker's address space is capped by `RLIMIT_AS`, which the kernel enforces: its
allocations fail and it reports `memory_limit`. Its resident memory therefore cannot exceed
`memory_mb`.

### Start-up admission (strict, fail closed)

The engine computes the envelope before any worker exists and refuses to start strict mode
(`IsolationUnavailable`, CLI exit 2, the full breakdown in the message) unless:

```text
service_reserve_mb                                   (declared, default 384)
+ other consumers in the cgroup                      (measured: unreclaimable usage - own RSS)
+ workers x 48 MiB IPC buffers                       (24 MiB request frame + 12 MiB response
                                                      frame + 12 MiB decoded response)
+ workers x (memory_mb + worker_kernel_overhead_mb)  (RLIMIT_AS + page tables, stacks, pipes; 16)
+ memory_headroom_mb                                 (64)
<= effective memory.max
```

It also refuses when the measured service floor (its RSS plus in-flight fetch buffers:
`max_concurrent_fetches × 2 × max(max_decompressed_bytes, max_document_bytes)`) already exceeds
`service_reserve_mb`.

- **Effective ceiling:** the tightest `memory.max` on the process's cgroup **and every
  ancestor**. The limiting level's usage is the enforcement scope.
- **Missing or unreadable information:** if a level's `memory.max` exists but cannot be read
  or parsed, the ceiling is unknown, so strict mode is refused. If usage in the limiting cgroup
  cannot be measured, strict mode is also refused.
- **Nothing is adjusted automatically:** no limit is raised, no safeguard is reduced, and strict
  is never downgraded. The operator lowers `workers` or `memory_mb`, or gives the service more
  memory.
- **Defaults:** 2 × 768 MiB workers need 2112 MiB. The CI check uses 2 × 152 MiB workers and a
  256 MiB reserve inside 768 MiB, which comes to 752 MiB.

### Runtime reservations (atomic)

- Each spawn reserves `memory_mb + overhead` under a lock before the process is created. The
  reservation is all-or-nothing, so concurrent spawns never claim the same memory.
- The reservation is released **only after the process has been reaped**. A killed worker whose
  exit is not confirmed within `reap_timeout_s` keeps its reservation in `_unreaped` until it is
  swept. A replacement therefore never overlaps the memory of a worker that is still exiting,
  which was the 0.6 ms window in the kernel log.
- Before each spawn, the service side is measured again: the cgroup's unreclaimable usage minus
  the live workers' RSS. If it has outgrown `service_reserve + other + ipc`, the spawn is
  refused.
- A refused spawn fails with `memory_unavailable`. The page is reported as an explicit
  "Isolated extraction unavailable" limitation. Nothing runs in-process instead.
- `WorkerPool.start()` now counts busy workers, so live workers (and their reservations) never
  exceed the pool size. Before this change it counted only idle workers.
- The reservation ledger takes any number of worker classes. ADR-0032 stage workers reserve
  from the same envelope.

## What this guarantees, and what it does not

- **Guaranteed (Linux, strict, ceiling present):** the workers, even at their `RLIMIT_AS` limits
  and together, cannot push the cgroup over its ceiling while the service side stays within its
  reserve. Measured locally (Codespace Docker, cgroup v2, `--memory 768m`): three container runs,
  each with 5 rounds of 2 concurrent workers allocating 4× the ceiling. All 30 allocations failed
  inside their workers (`memory_limit`), `oom_kill` stayed 0, `OOMKilled=false`, and
  `memory.peak` was 259–267 MiB of 768 MiB. The CI container job runs the same check three times
  per run; its results are in the defect resolution report.
- **Not guaranteed:** this is start-up validation plus accounting, **not a kernel-level memory
  isolation guarantee**. The service process has no kernel limit separate from the workers. If
  the service itself outgrows its declared reserve, the cgroup can still reach OOM. The L1 cache
  is bounded by entries, not bytes, and pages queued for a worker are bounded by request
  concurrency, not bytes. The kernel may then kill the service. The per-spawn check narrows this
  window; it does not close it.
- **Not covered:** `process` mode (the default) performs no admission. A `process` deployment
  with a cgroup ceiling below `workers × memory_mb` keeps the REG-039 hazard
  (KNOWN_LIMITATIONS). Without a ceiling (`service_memory_ceiling: optional`), nothing is
  validated.

## Alternative evaluated: delegated worker cgroup (not implemented)

Workers would run in a child cgroup with its own `memory.max`, so a worker OOM stays inside that
child. This is the stronger form of containment.

- **Feasibility:** it needs a writable, delegated cgroup v2 subtree:
  - systemd `Delegate=yes`, or a container started with a writable `/sys/fs/cgroup` and the
    `memory` controller enabled in `cgroup.subtree_control`;
  - the "no internal processes" rule, which forces the service itself into a leaf.
- **Default `docker run`:** `/sys/fs/cgroup` is mounted read-only, so this needs operator
  configuration (`--cgroupns=private` with a writable mount, or a privileged container). That
  is a new deployment requirement.
- **Not needed for this defect:** the envelope removed the measured OOM.
- **Status:** recorded for owner review if the service-side residual risk above must be closed.

## Consequences

- Strict deployments need `memory.max` ≥ the envelope (2112 MiB with defaults). Smaller
  containers must lower `workers` or `memory_mb`.
- A smaller `memory_mb` makes large pages fail with `memory_limit` sooner. That is an explicit
  and bounded outcome.
- The old check stage 4 (one worker allowed 4× the ceiling) is now refused at start-up. The
  same allocation workload is repeated under the validated envelope instead.
