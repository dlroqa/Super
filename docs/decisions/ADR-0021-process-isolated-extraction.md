# ADR-0021: Process-isolated extraction with platform resource limits

- Status: **accepted**. Implemented for HTML, **opt-in** (`defaults.isolation.mode: off` by
  default). This is phase 1 of ADR-0019; the PDF and Office phases follow on their own branches.
- Date: 2026-12-06
- Requirements: REQ-BUD-004 (hard CPU and memory limits part), REQ-EXT-006 (isolated bounded
  parser adapters, worker framework). Related: REQ-SEC-004, INV-006, INV-007, INV-015, INV-019.
- Directive: [V04 §16–§21, §27, §28](../specifications/V04_DIRECTIVE.md)

## Context

ADR-0017 made the CPU budget cooperative, because a Python thread cannot be stopped: a stuck
trafilatura or lxml parse keeps running after the request stops waiting. V04 asks for
enforceable CPU and memory controls, worker lifecycle guarantees and a migration path for HTML
before any new document format.

## Decision

### Architecture

```mermaid
flowchart LR
  E[Engine _attempt_fetch] -->|extract_document pool=...| P[WorkerPool supervisor]
  P -->|bounded queue: Semaphore size N, queue wait <= extraction wait bound| W1[worker 1]
  P --> W2[worker N]
  W1 -->|length-prefixed JSON frame: text, title, date, canonical, cpu_ms| P
  P -->|validated result or IsolationError kind| E
```

| Part | Behaviour |
|---|---|
| Worker | `python -I -B -X utf8 -m dre.isolation.worker`. Environment: `PATH` only (plus `SYSTEMROOT` on Windows), so no tokens, credentials, proxies or `HOME`. Its working directory is a fresh empty directory. File descriptors are closed (POSIX default), stderr goes to DEVNULL, and stdin and stdout carry frames only. |
| Limits, applied before any input is read | `RLIMIT_CPU` hard backstop (`cpu_hard_s_per_worker`, 300 s), `RLIMIT_AS` (`memory_mb`, 768, Linux), `RLIMIT_FSIZE` 0, `RLIMIT_CORE` 0, `RLIMIT_NPROC` 0 (no fork or exec; does not bind root), `PR_SET_PDEATHSIG` on Linux. Socket creation is replaced (defence in depth). |
| Per-document CPU | Before each document the worker sets its soft `RLIMIT_CPU` to the CPU used so far plus the allowance. The allowance is `min(cpu_s_per_document, request CPU left)`. Crossing it raises SIGXCPU, and the supervisor records `cpu_limit`. Granularity is 1 s (rounded up), so a 1 s allowance is killed at 1–2 s of CPU. |
| Wall clock | The supervisor kills the worker when the extraction wait bound passes (`wall_timeout`, which becomes ExtractionTimeout). This works on every platform. |
| IPC | A 4-byte length plus a UTF-8 JSON object. Requests are capped at 24 MiB and responses at 12 MiB. **No pickle.** The response id, field types and text length (`max_output_chars`) are validated, and any deviation is `malformed` or `output_too_large`. |
| Reuse | Workers are reused, and retired (killed and reaped) after `max_documents_per_worker` (50), so memory cannot accumulate without bound. |
| Restarts | Failure-driven replacements are bounded: `max_restarts` (10) per `restart_window_s` (60). Beyond that, extraction fails fast with `restart_limit` and no new process is started. |
| Cancellation | A cancelled caller kills its worker inside a shielded scope, so the computation stops and the slot is released. |
| Shutdown | `engine.aclose()` closes the pool, which kills and reaps every worker and removes the directory. Workers also exit on stdin EOF, and on parent death on Linux. |
| Failures in the packet | `cpu_limit`, `memory_limit`, `crash`, `killed`, `malformed`, `output_too_large` and `parse_error` mean the page was **not** extracted. The failure is negatively cached as `extraction_<kind>` and noted in `limitations`. `queue_timeout`, `restart_limit`, `start_failed` and `closed` are not properties of the page and are not cached. A killed parse is charged its elapsed time as CPU (conservative). |
| Cache (V04 §28) | The document cache key includes the isolation mode when it is not `off`, so a page extracted under weaker controls never satisfies a stricter mode. Failures are never cached as successes. |

### Modes

- `off` (default): the v0.3 thread path with the cooperative CPU budget (ADR-0017), unchanged.
- `process`: workers with every limit the platform enforces.
- `strict`: needs hard CPU **and** hard memory limits. The engine refuses to start
  (`IsolationUnavailable`) where they are missing, rather than give a false guarantee. Each
  worker must also report that both limits were applied.

### Guarantees by platform

| Control | Linux | macOS | Windows |
|---|---|---|---|
| Hard CPU per document | yes (`RLIMIT_CPU`) | `RLIMIT_CPU` is set, but on shared CI runners it fired late (14.8 s for a 1 s allowance) or not before the 30 s wall bound; **the wall-clock kill is the reliable bound on macOS** | **no**: wall-clock kill only |
| Hard memory per worker | yes (`RLIMIT_AS`) | **no** (not enforced by the kernel) | **no** (job objects not implemented) |
| Wall-clock kill | yes | yes | yes |
| No file writes, no fork | yes (`RLIMIT_FSIZE`, `RLIMIT_NPROC`; NPROC not for root) | yes | no |
| No new descriptors: no file reads, sockets or pipes (REG-027) | yes (`RLIMIT_NOFILE` at the lowest free descriptor, after a warm-up; binds root too) | yes | no |
| `strict` available | **yes** | no | no |
| Cooperative request CPU budget (ADR-0017) | yes, in all modes | yes | yes |

**This is not a security sandbox.**

- There is no seccomp, no namespaces and no privilege separation.
- A parser exploit with code execution runs as the server's user. It could raise its soft limits
  up to the hard limits, but no higher.
- **Amended 2026-12-06 (SECURITY_REVIEW_V04, REG-027):** on Linux and macOS the worker can no
  longer read files or open sockets.
- **Amended 2026-12-07 ([ADR-0025](ADR-0025-parser-sandbox.md)):** on Linux x86_64/aarch64 the
  worker also runs under `no_new_privs` and a seccomp deny-list, and `strict` requires both.
  The statements above about seccomp remain true for macOS and Windows.
  - Before reading any input, it loads every codec, trafilatura's settings and its lazy imports,
    then sets `RLIMIT_NOFILE` at its lowest free descriptor.
  - Any new file, socket or pipe then fails with EMFILE, enforced by the kernel, even for native
    code and even for root.
  - The Python socket replacement stays as a second layer. On Windows only the socket
    replacement applies, and it stops library code paths, not native code.
  - Cost: about 57 ms more cold start locally. Parity and hostile outcomes are unchanged.

The process boundary contains crashes, runaway CPU and, on Linux, memory. It also keeps the
server's environment secrets out of the parser.

### Total memory exposure

The worst case is `workers × memory_mb`: 2 × 768 MiB by default on Linux. Queue size equals the
worker count, and each request frame is at most 24 MiB.

## Measurements

The isolated packets are **identical** to the thread path on all 10 `fixture_v1` cases
(`tests/integration/test_isolation_engine.py`).

`benchmarks/eval_isolation.py` measured 75 HTML documents × 3 repetitions with 2 workers, locally
on Linux with 4 CPUs (CI numbers are in the benchmark report):

| Metric | Value |
|---|---|
| Parity mismatches (text, title, date, canonical) | 0 |
| Cold worker start (spawn to ready, includes the trafilatura import) | 412 ms |
| Warm per-document p50 / p95, thread path | 2.0 / 2.7 ms |
| Warm per-document p50 / p95, isolated path | 2.2 / 3.5 ms |
| Overhead p50 (queue, IPC, framing) | 0.07–0.2 ms |
| Worker peak RSS | 60 MB |
| Cancel request to worker killed and reaped | ≤ 6.6 ms |
| First document after a kill (new worker start) | 417 ms |
| Hard CPU kill of a 1 s allowance | `cpu_limit` after 1.66 s |
| Concurrent throughput, 2 workers | about 830 documents/s (small fixture pages) |

CI ([benchmarks run 47664979600](https://github.com/dlroqa/Super/actions/runs/47664979600) on `73763a8`, Linux runner with 4 CPUs, 5 reps; `isolation`
VALID_PASS):

- parity mismatches: 0/75;
- cold start: 310 ms;
- p50: 1.76 ms thread vs 1.78 ms isolated (overhead +0.02 ms);
- worker peak RSS: 63.6 MB;
- throughput: 990 documents/s;
- cancellation: 4.4 ms;
- replacement: 311 ms;
- CPU limit kill of a 1 s allowance: at 1.97 s.

The enforcement tests passed on the Linux, macOS and Windows unit runners
([ci run 47664979570](https://github.com/dlroqa/Super/actions/runs/47664979570)). Each platform asserts what it claims: on macOS the CPU kill but not
memory, and on Windows the wall-clock kill and strict-mode refusal.

The main cost is start-up, about 0.4 s per worker. It is paid on first use and after every
failure-driven replacement. Prestarting with `pool.start()` is available but not used by the
engine, which starts workers lazily so that `off` and idle engines cost nothing.

## Tests

- `tests/security/test_isolation.py` runs on the Linux, macOS and Windows unit runners. Each
  expectation follows `capabilities()`. It covers:
  - parity and reuse;
  - CPU burn: `cpu_limit` where the CPU limit is hard, `wall_timeout` on Windows;
  - memory exhaustion (Linux; skipped elsewhere with the reason);
  - wall-clock kill, crash, garbage output, oversized output and unknown kind;
  - network, fork and write probes, and the sanitized environment;
  - the restart budget, queue saturation and cancellation (the worker PID is gone);
  - shutdown (no surviving PIDs), strict-mode refusal and oversized input.
- `tests/integration/test_isolation_engine.py` covers packet parity, explicit and cached
  failures, not caching unavailability, and separate cache keys.

## Alternatives

- `multiprocessing` pools: they pickle results and inherit the parent environment. Rejected.
- One process per document: about 0.4 s per page. Rejected as the default; recycling after N
  documents keeps most of its isolation benefit.
- Linux cgroups: they would give shared memory accounting, but need a delegated cgroup or root.
  Not in the lightweight baseline.
- Windows job objects: the only route to hard limits on Windows. Not implemented, so Windows
  stays without hard CPU or memory limits, and `strict` is refused there.
