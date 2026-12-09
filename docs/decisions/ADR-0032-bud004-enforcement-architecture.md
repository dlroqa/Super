# ADR-0032: Smallest enforcement architecture for REQ-BUD-004 (proposal and bounded prototype)

- Status: **PROPOSED for owner review. Nothing is changed in the product.**
- Date: 2026-12-09
- Kind: architecture decision proposal (resource control, security-relevant)
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015. Directive:
  [mandatory closure §11–§12](../specifications/V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md).
  Related: ADR-0021, ADR-0025, ADR-0026, ADR-0030.
- Prototype:
  [benchmarks/proto_bud004/supervised_stage.py](../../benchmarks/proto_bud004/supervised_stage.py).
  It is experimental, outside `src/dre`, not imported by the product and not on any default
  path.

## Problem

ADR-0030's review left four gaps against "CPU/memory limits" and "hard resource budgets":

1. **No hard whole-request CPU ceiling.** Parsing is killed per document in `process` and
   `strict` modes. Ranking, deduplication, coverage, compression and serialization run in the
   service process under cooperative accounting only.
2. **Request CPU can overshoot under concurrency.** The accounting is charged after each stage
   finishes, so a stage that is already running finishes even when the budget is spent.
3. **No memory limit on macOS or Windows.** `RLIMIT_AS` is set on Linux only.
4. **Service-wide memory is enforced only in `strict`,** through an operator-provided cgroup v2
   ceiling.

## Options

The four options compared:

- **(1) Status quo:** parser isolation, with the other stages cooperative.
- **(2) Supervised per-request process:** the whole request runs in a child process.
- **(3) cgroup per request or worker group** (Linux).
- **(4) Minimal hybrid:** keep the architecture, and run the CPU-heavy post-retrieval stages in a
  supervised stage worker charged to the request ledger.

| | (1) Status quo | (2) Per-request process | (3) cgroup per request or group | (4) Minimal hybrid (proposed) |
|---|---|---|---|---|
| Enforcement scope | parsing only | everything in the request | everything in the cgroup | parsing plus the selected CPU-heavy stages; I/O and orchestration stay cooperative |
| CPU accounting and termination | per document: `RLIMIT_CPU`, supervisor, wall clock | one CPU-time allowance for the child; supervisor kill and `RLIMIT_CPU` backstop | `cpu.max` is **bandwidth, not an allowance**; a finite allowance needs `cpu.stat` polling plus `cgroup.kill` | one ledger per request across parser and stage workers; `/proc` poll kill plus `RLIMIT_CPU` backstop |
| Memory | `RLIMIT_AS` per worker (Linux) | `RLIMIT_AS` on the child (Linux); Job Object needed on Windows | `memory.max`: aggregate resident memory, real enforcement | `RLIMIT_AS` per stage worker (address space, not RSS); cgroup optional in `strict` |
| Cancellation | parser killed; other stages finish at their next checkpoint | kill the child | `cgroup.kill` | kill the stage worker's process group; parser as today |
| Process-tree cleanup | per worker | process group | complete (cgroup) | process group, verified by `/proc` scan |
| IPC | documents in, text out | the whole request and packet; the provider, cache and auth state must cross or be re-created | none extra | stage inputs and outputs: passages and scores, a bounded size |
| Cache | in service | the child needs cache access (SQLite sharing, or proxying) | unchanged | unchanged: stages are pure functions of their inputs |
| Auth and tenant context | in service | must be passed to the child and re-validated | unchanged | stays in the service; workers see no credentials or tenant ids |
| Concurrency | pool of 2 workers | one process per request: memory multiplies with concurrency | needs a cgroup per request: creation cost and a delegation limit | a small pool of stage workers, queued like the parser pool |
| Platforms | Linux/macOS CPU kill; Windows wall clock | the same mechanisms, applied per request | Linux only, with a writable delegated subtree (root or systemd `Delegate=`) | Linux measured; macOS through `RLIMIT_CPU` and `ps`/`proc_pidinfo`; Windows needs Job Objects (not prototyped) |
| Start-up and runtime overhead | measured (ADR-0021) | a spawn per request, or a pool; a full engine import per child | cgroup creation per request (not measured: no writable subtree) | measured: 49 ms cold start (pooled, so paid once), 0.19 ms warm round trip, 11 ms per MB of IPC |
| Security | parsing sandboxed | strongest isolation; the largest new attack surface (the whole engine, including provider and cache, in a child) | kernel-enforced; needs privilege or delegation | small: the workers get no network and no secrets, and stage code is our own |
| Packaging | none | none, but the engine must be importable in the child | needs privileged deployment or systemd | none; standard library only |
| Compatibility and migration | – | changes the engine's process model; affects cache and archive semantics | deployment-specific; `strict` already requires a ceiling | additive: an opt-in setting, with stage outputs identical to in-process |

## What the prototype measured

Linux x86_64, Python 3.14, 4 vCPUs (Codespace). Synthetic controlled workloads:

- BM25 ranking with the product's `dre.ranking.bm25`;
- quadratic Jaccard deduplication;
- JSON serialization;
- a hostile CPU loop;
- a hostile memory allocation.

CI figures are in the benchmark run recorded in the closure report.

| Measurement | Result |
|---|---|
| CPU allowance 0.1 / 0.25 / 0.5 / 1.0 / 2.0 s, hostile loop | killed every time. Charged (rusage of the reaped worker) 0.111 / 0.265 / 0.507 / 1.007 / 2.019 s. **Overshoot 7–19 ms** |
| Cumulative request (rank, dedup, serialize, rank) needing 1.10 s against a 0.66 s allowance | rank done (0.37 s); dedup killed (0.316 s); the next two stages refused without running. Charged 0.686 s, **overshoot 26 ms** |
| Concurrency (2, 4 and 8 requests at 0.5 s each, on 4 CPUs) | all killed. Maximum overshoot 18 / 20 / 22 ms. Wall time rises to 1.15 s at 8 because CPUs are shared; a CPU-time allowance is unaffected by contention |
| Memory (`RLIMIT_AS` 512 MB, 1 GB requested) | refused as `MemoryError` inside the worker, which survived. Sampled peak RSS 495 MB. This is an **address-space** limit, not a resident-memory limit |
| Cancellation (after 0.05, 0.2 and 0.5 s) | cancel to reaped ≤ 10 ms. No process left in the group |
| Cleanup | no process left after any experiment (`/proc` scan by process group) |
| Start-up | cold 49 ms (p50, isolated interpreter without the engine imported) |
| Warm overhead | 0.19 ms per stage round trip (in-process no-op: 0.001 ms) |
| IPC | 11 ms per 1 MB round trip |
| cgroup | cgroup v2 present with `cpu` and `memory` controllers; the subtree is **not writable** for the Codespace user, so option 3 needs privileged or delegated deployment |

What these numbers are, and are not:

- The overshoot is the **measured supervisor latency** (10 ms poll, kernel tick accounting). It
  is not a kernel guarantee. A stalled supervisor falls back to `RLIMIT_CPU`, which has
  whole-second granularity.
- All results are for synthetic stages. Moving DRE's real stage state (candidates, passages,
  coverage) across IPC has not been measured. It is bounded by the packet and pool sizes, about
  1 MB at most, so about 11 ms.

## Recommendation: option (4), the minimal hybrid

It is the smallest change that can close BUD-004's CPU part on Linux and macOS:

- **Request ledger:**
  - one finite CPU-time allowance per request (it already exists as `cpu_ms`);
  - charged with the exact rusage of parser and stage workers;
  - stages refused once spent (REG-038 already does this for parsing).
- **Stage worker pool:**
  - two processes, reused like the parser pool;
  - for the CPU-heavy pure stages: passage ranking, deduplication and compression;
  - each runs with the request's remaining allowance and is killed by the supervisor on overrun;
  - orchestration, I/O, cache and auth stay in the service.
- **Fallback:** if the pool cannot start, as with REG-037, the request runs cooperatively and
  discloses it. This matches the parser pool.
- **Memory:**
  - `RLIMIT_AS` per worker, as today;
  - aggregate memory stays a `strict` property (cgroup `memory.max`), plus a documented operator
    option.

Why not the others:

- **(2) Per-request process:** it moves the provider, cache, archive and auth state into a
  child, and its memory multiplies with concurrency. It is the largest change for the same
  guarantee.
- **(3) cgroup per request or group:** it is only a CPU *bandwidth* control unless polled. It
  needs privilege or delegation, and it is Linux only. It stays the right tool for aggregate
  memory in `strict`.

What option (4) still would **not** close:

- the residual in-service work (orchestration, serialization of the final packet, cache I/O). It
  stays cooperative, bounded only by input and packet sizes. Its CPU share has not been measured
  apart from the stages that would move (REG-030's 7.8 s worst case covers all in-process stages
  together);
- Windows CPU and memory (it needs Job Objects: separate work, not prototyped);
- macOS memory (`RLIMIT_AS` is not enforced there);
- aggregate memory outside `strict`.

**So BUD-004 stays IN_PROGRESS under this proposal too**, unless the owner accepts a scoped
interpretation, such as "hard on Linux and macOS for CPU, Linux for memory", recorded as a
deviation.

## Decision requested from the owner

1. Approve or reject implementing option (4) behind an opt-in setting, as a later, separately
   reviewed PR.
2. Decide whether BUD-004's acceptance may be platform-scoped (Linux/macOS CPU, Linux memory, and
   `strict` for aggregate memory), or must include Windows Job Objects first.
