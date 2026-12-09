# ADR-0034: Opt-in hybrid stage workers (ADR-0032 option 4)

- Status: **accepted as opt-in and experimental** (owner approval of option 4 behind an opt-in
  setting: [defect resolution directive §6–§10](../specifications/V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md)).
  The production default is unchanged.
- Date: 2026-12-09
- Extended by [ADR-0036](ADR-0036-hybrid-document-preparation.md) (final consolidation §7):
  document bounding and injection screening also run in the stage worker.
- Kind: resource control (security-relevant), opt-in
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015. Related: ADR-0021,
  ADR-0026, ADR-0032, ADR-0033.
- Code: [src/dre/evidence/stages.py](../../src/dre/evidence/stages.py),
  `ResearchEngine._run_stage` / `_stage_fallback`, `WorkerPool(worker_args=("--stages",))`,
  worker `--stages`.
- Benchmark: [benchmarks/eval_hybrid_stages.py](../../benchmarks/eval_hybrid_stages.py) (CI
  fixture job).

## Scope: chosen from measurements

The scope was chosen from a profile of the in-service stages on the worst-case input
(`eval_inprocess_cpu.py`: deep mode, 20 pages of 2,000,000 characters, 20 facts). The shares are
of in-service CPU under cProfile, which inflates totals about 4× but keeps proportions:

| Stage | Share | Moved |
|---|---|---|
| Passage scoring (`EXTRACT_EVIDENCE`: passage views, BM25, fact coverage) | ~62 % | **yes** |
| Document fingerprints (`simhash`, `DEDUPLICATE_EVIDENCE`) | ~18 % | **yes** |
| Segmentation and bounding of documents | ~16 % | no |
| Finalization, compression, serialization | ~4 % | no |
| Candidate ranking | < 0.2 % | no |

Only the two largest pure stages moved. They are factored into `dre.evidence.stages`, and the
in-process path and the stage worker call the **same functions**, so results are identical by
construction. The worker receives passage texts and page context strings only: no URLs beyond
that context, no tenant, no request id, no credentials.

The service keeps authentication, tenant isolation, search providers, cache, audit, orchestration
and resource admission. There is no new public tool or contract field.

## Mechanism

- **Setting:** `defaults.isolation.stage_workers: on`, plus `stage_pool_size` (2) and
  `stage_memory_mb` (512). It requires `mode: process` or `strict`; `on` with `off` is a
  configuration error.
- **Workers:** the existing worker and pool, not a second worker system. `--stages` registers
  the closed `stage` handler. Stage workers get the same limits, sanitized environment, frame
  bounds and (in strict) seccomp as the parser workers. Stage output is untrusted. Score indices
  must be strictly increasing and in range, and scores must be finite. Hashes must be 64-bit
  non-negative integers. Anything else is `malformed`.
- **Request CPU ledger:** this is the existing `BudgetController` (`reserve_cpu`, `release_cpu`,
  `charge_cpu`), now shared by parser documents and stages.
  - Before a stage starts, the request's remaining CPU is reserved atomically: limit minus used
    minus reserved. A concurrent document gets nothing from that reservation.
  - The worker is killed by the `/proc` supervisor when its CPU passes the reservation.
  - The charge is the worker's measured CPU. A stage killed at its limit is charged the limit
    plus the measured overshoot. A crash or wall timeout is charged its elapsed time, an upper
    bound for a single-threaded worker. A stage that never started is charged nothing.
  - The reservation is released only after the pool returns, which is after a failed worker was
    killed and reaped.
- **No double counting:** service-thread CPU spent while awaiting a stage belongs to other
  coroutines. It is excluded from the request's in-service charge, so stage CPU is counted once,
  in the worker.
- **Memory:** in strict mode, stage workers are a second worker class in the ADR-0033 memory
  envelope and reserve from the same ledger.
- **Fail closed (strict):**
  - A stage worker that cannot start, crashes, returns malformed output, or exceeds its CPU or
    memory limit is never replaced by in-process execution.
  - Scoring yields no evidence: a bounded partial outcome, disclosed in `limitations`.
  - Fingerprinting skips near-duplicate detection for the affected pages; exact duplicates are
    still merged.
  - An exhausted CPU allowance refuses further stages in every mode.
- **Portable (`process`):** an unavailable stage worker falls back to the in-process function,
  with cooperative accounting, and says so in `limitations`. This is never presented as
  equivalent to strict.
- **Cancellation:** it kills and reaps the stage worker. A defect found while testing this:
  cancellation **while a worker was still starting** left it live until pool close. This
  affected parser workers too. It is fixed in `WorkerPool._new_worker`, with a regression test.

## Measured (Codespace, Linux x86_64, 4 vCPU, Python 3.14; single runs; CI figures in the report)

| Measurement | Default (`process`) | Hybrid |
|---|---|---|
| fixture_v1 packets, canonical and compact (timestamps excluded) | – | **10/10 and 10/10 identical** |
| fixture_v1 latency p50 / max | 32.3 / 937.8 ms | 34.4 / 1504.3 ms (max includes the stage worker's cold start) |
| Worst case, service-thread CPU (no CPU limit) | 7898 ms | **2524 ms** (the rest ran in stage workers) |
| Worst case, CPU charged (no CPU limit) | 6892 ms | 6405 ms |
| Stage killed at allowance, overshoot of the stage itself (test) | – | 10 ms (bound 150 ms) |
| Whole request at allowance 0.5 / 1 / 2 / 4 s: charged minus allowance | – | **561 / 539 / 966 / 1214 ms** |
| 4 concurrent requests at 1 s each, worst overshoot | – | 575 ms |
| Stage worker cold start (imports and warm-up) | – | 613 ms |
| Warm stage round trip (1 passage) | in-process | 0.52 ms |
| 1 MB scoring stage (1,000 passages; compute plus IPC) | – | 921 ms |
| Cancel to reaped | – | 14.8 ms |
| Processes left after cancel and close | – | 0 |
| Packaging | – | no new dependency; standard library and existing modules only |

**The whole-request overshoot comes from service-side work, not the stage.** A profile of the
hybrid at a 1 s allowance puts the residual in two places:

- `_bounded`: cutting each document to `max_analyzed_chars_per_document` and re-segmenting it,
  about 55 %;
- the service part of `EXTRACT_EVIDENCE` (injection screening per passage, alias detection over
  document texts, building the stage input), about 40 %.

IPC encoding is about 24 ms. These steps run **before** the stage and are accounted
cooperatively. They are bounded by input caps, not by a kernel limit.

The worst-case's `BUDGET_EXHAUSTED` status in the unbounded runs is the deep profile's other
limits, the same in both architectures. At small allowances the hybrid returns no evidence: the
scoring stage is stopped at the allowance and disclosed. This is timing-dependent only in where
the kill lands, never in which evidence a completed stage selects.

## What this does not establish

- **No hard whole-request CPU ceiling.** Stage CPU is hard (kernel-measured, supervisor kill).
  The residual in-service work above, about 1.1–2.5 s on the worst case, remains cooperative.
  Moving `_bounded` and injection and alias screening as well would be the next step. It was not
  taken: the directive asks for the smallest scope and no repeated redesign.
- **Platforms:**
  - Windows has no CPU or memory kill for stage workers (wall clock only, as for parsers).
  - macOS kills CPU through `RLIMIT_CPU` at one-second granularity, with no `/proc` supervisor,
    and has no memory limit.
  - Linux has the `/proc` supervisor and `RLIMIT_AS` per worker, plus the strict envelope for
    aggregate memory.
- **Cold start** of a stage worker (about 0.6 s) is paid on first use and after each failure.

REQ-BUD-004 therefore stays **IN_PROGRESS**. Its original wording is unchanged. The
owner-authorized Linux-first scope is recorded in KNOWN_LIMITATIONS and the defect resolution
report; it does not weaken the requirement.
