# ADR-0017: Per-request CPU-time budget (cooperative)

- Status: accepted (V03 directive, CPU-time budgeting)
- Date: 2026-12-06
- Requirements: REQ-BUD-004 (CPU part only; memory limits and estimated spend stay open). Related:
  REQ-SEC-004, REG-013, INV-005, INV-006, INV-015.

## Context

Before this change, a request was bounded by counts (queries, fetches, bytes), by parser input size
(`security.max_parse_chars`) and by wall-clock time (the deadline). CPU time was neither measured nor
limited. KNOWN_LIMITATIONS said so: "the pipeline has no CPU-time budget". A pathological page could
keep a worker thread busy. The request would wait for it until the deadline, and so could other
requests queued behind the same threads.

Python cannot safely stop a running thread. HTML parsing (trafilatura/lxml) runs in C and does not
check for cancellation. A **hard** CPU limit would need a separate process per extraction, with
`RLIMIT_CPU` or a kill. That costs roughly 30–100 ms of start-up per page, or a process pool with
IPC copies of each document. It is also platform-specific (no `RLIMIT_CPU` on Windows).

## Decision

A **cooperative** per-request CPU budget, plus a wait bound and a cap on extraction threads.

| Part | Behaviour |
|---|---|
| Measurement | `time.thread_time()` deltas: in the worker thread around each extraction, and on the event-loop thread around the synchronous stages (extraction post-processing, relevance and dedup, finalization). Measurement on the loop thread never spans an `await`, so another coroutine's work is never charged to this request. |
| Budget | `cpu_ms` per profile in `config/budgets.yaml`: quick 2000, standard 5000, deep 12000 (provisional). The schema default is 10000 and the minimum is 100. |
| Enforcement | Once `cpu_used_ms >= cpu_ms`, the budget controller refuses every further reservation (`try_reserve`, `reserve_up_to`), the same way a passed deadline does. Extractions still queued are skipped when their thread starts (`should_start`, checked after the limiter grants a slot). `cpu_ms` goes into `exhausted`, so `limitations` gets "Limits reached: cpu_ms" and a note naming the budget. Skipped pages are not cached as failures. |
| Wait bound | `defaults.scheduling.extraction_timeout_s` (5 s), capped by the time left before the deadline. When it passes, the request stops waiting (`ExtractionTimeout`). The page is recorded as an `extraction_timeout` failure (negative-cached like other fetch failures) and noted in `limitations`. |
| Thread cap | `defaults.scheduling.max_concurrent_extractions` (4) is an `anyio.CapacityLimiter` per engine, shared by all of its requests. An abandoned extraction keeps its slot until it really finishes, so stuck parses cannot pile up threads beyond the cap. |
| Finalization | Always runs to completion (bounded by the evidence allowance). Its CPU is recorded but cannot stop it. |
| Diagnostics | `cpu_ms_charged`, `cpu_ms_request`, `extraction_timeouts`, `extractions_skipped_cpu` (benchmark diagnostics only; the public packet is unchanged). |

> **Correction (2026-12-08, REG-035, [ADR-0030](ADR-0030-resource-control-acceptance-review.md)).**
> The "Thread cap" row and the second bullet below were not true as implemented. With
> `anyio.to_thread.run_sync(..., abandon_on_cancel=True, limiter=...)`, the slot was released
> when the request stopped waiting, while the thread kept parsing. Since REG-035 the thread holds
> its slot until it really finishes, which is what this ADR described. The original text is
> kept unchanged below.

## What this is not

- **Not a hard limit.** A request can exceed `cpu_ms` by the CPU of the extractions already running
  when the budget runs out (at most `max_concurrent_extractions` documents, each bounded by
  `max_parse_chars`), plus finalization.
- An abandoned extraction thread keeps running until it finishes. The request no longer waits for
  it, but the process still spends the CPU, and the thread holds a limiter slot. If every slot is
  stuck, new extractions wait for a slot, up to their own wait bound and the deadline.
- Search and fetch I/O is not CPU-charged. Its network wait time is already bounded by timeouts
  and the deadline.
- No memory limit. Memory is bounded indirectly by the byte and parser-size limits.

## Alternatives rejected

- Process-per-extraction with `RLIMIT_CPU`: a true hard limit, but a large latency cost on every
  page and platform-specific. Reconsider if measurements show pathological pages on real traffic.
- Charging wall time as CPU: not a CPU measurement (V03: "Do not claim a hard CPU limit if the
  implementation only measures elapsed wall time").
- `resource.getrusage(RUSAGE_THREAD)`: Linux only. `thread_time` gives the same per-thread figure
  portably.

## Verification

- `tests/integration/test_cpu_budget.py`:
  - a pathological page that burns 150 ms of CPU against a 100 ms budget gives a non-COMPLETE
    packet with `cpu_ms` noted, queued extractions skipped and fewer sources;
  - a stuck parser is abandoned after the wait bound and the request returns promptly;
  - the limiter caps concurrent extraction threads;
  - the CPU sink also receives the time on a timeout.
- `tests/unit/test_budget.py::test_cpu_budget_charge_and_global_stop`.
- The fixture and live benchmarks run with the default budgets, which are well above the measured
  CPU per cold request (live p50 434 ms, README).
