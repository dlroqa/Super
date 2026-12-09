# ADR-0036: Document preparation in the hybrid stage worker

- Status: **implemented as opt-in and experimental**, an extension of ADR-0034
  ([final consolidation directive §7–§9](../specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md));
  PR #42, merged 2026-12-09 under the final integration directive. Default unchanged:
  `stage_workers: off`.
- Date: 2026-12-09
- Kind: resource control, opt-in
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015. Related: ADR-0032,
  ADR-0034, ADR-0035.
- Code: `dre.evidence.stages.prepare_document` and `select_for_analysis` (moved from the engine;
  the engine still exports it), the `prepare_document` stage handler,
  `ResearchEngine._prepare_in_worker`, `_validate_prepare`, `_Doc.flagged`.
- Tests: [tests/security/test_hybrid_document_stages.py](../../tests/security/test_hybrid_document_stages.py).
- Benchmark: [benchmarks/eval_hybrid_stages.py](../../benchmarks/eval_hybrid_stages.py), with two
  allowances added just below the request's own CPU.

## Scope: chosen from a reprofile of the integrated baseline

Profile of `main` `601f651`:

- Workload: the worst case (`eval_inprocess_cpu.py`: deep mode, 24 pages of 2,000,000
  characters, 20 facts) with `stage_workers: on`.
- Method: service-thread CPU per stage with `time.thread_time` wrappers, no profiler, local
  single runs.

| Service-thread CPU | Allowance 0.5–2 s | Unbounded |
|---|---|---|
| Total | 1140–1194 ms | 2560 ms |
| Document bounding (`select_for_analysis` and joining) | ~500 ms (≈44 %) | 491 ms |
| Injection screening | 543–588 ms (≈48 %) | 513 ms |
| Alias screening | 0 ms | 0 ms |
| Pairwise passage dedup (jaccard, token sets, signatures) | not reached | 761 ms |
| Finalization (sizing, coverage, packing) | 1–2 ms | 370 ms |
| Other | 86–104 ms | 424 ms |

Bounding and screening run **before** scoring, so at small allowances they made up most of the
whole-request overshoot. The directive's earlier attribution (55 % and 40 %) is confirmed in
shape.

- **Moved:** bounding and injection screening.
- **Not moved:**
  - alias screening, measured at 0;
  - dedup and finalization, which the directive did not prioritise. "Do not migrate the entire
    engine."

Encoding cost was checked before choosing:

- Shipping every worst-case page's passages to the worker costs 202 ms of JSON encoding (46 MiB
  in total).
- Every frame stays under the 24 MiB request limit, one document per stage call.
- This is against 914 ms of bounding plus 648 ms of screening (same machine, a separate
  measurement).

## Decision

With `stage_workers: on`:

- Each fetched page is prepared by one `prepare_document` stage in the ADR-0034 stage worker.
  The stage takes the passage texts, the request's terms, the analysis cap, and whether the page
  exceeds it.
- It returns the kept passage indices and the positions of passages that look like prompt
  injection.
- The service rebuilds the bounded document from the indices. `_extract_evidence` uses the
  worker's flags instead of screening again in-process.
- Search snippets are still screened in-process; they are small and come before any fetch.

**Same functions, same packets.**

- `prepare_document` calls the functions the in-process path uses: `select_for_analysis` and
  `looks_like_injection`.
- Packets are identical whenever the allowances let both paths finish.

**Ledger:** everything comes from ADR-0034's `_run_stage`.

- Atomic reservation of the request's remaining CPU before the stage.
- A supervisor kill at the reservation.
- Measured charge; a killed stage is charged its allowance plus the measured overshoot.
- The reservation is released only after the worker is reaped.
- Refusal without starting a worker once the allowance is spent.
- Bounded, validated IPC: `_validate_prepare` rejects unsorted, duplicate, out-of-range or
  non-integer indices, flags outside the kept set, and an unbounded page that does not keep every
  passage.

**Fail closed.**

- In `strict`, or once the CPU allowance is spent, a page whose preparation did not run in a
  worker is **not analysed** (`documents_not_prepared`). This is disclosed, and the page can
  still contribute its search snippet. Nothing runs in the service process instead.
- In `process` mode, the in-process path runs instead, with cooperative accounting, and this is
  disclosed (ADR-0034's fallback rule).

**Trust note.** The worker's flags are untrusted output, like its scores. A compromised stage
worker could clear a flag. Injection screening is defence in depth (MASTER: "Prompt injection
filters are defense-in-depth only"), and the passage text never comes from the worker.

## Measurements

Local single runs, `benchmarks/eval_hybrid_stages.py`, same machine:

| | Integrated baseline (ADR-0034 hybrid) | With this ADR |
|---|---|---|
| fixture_v1 packets identical to default (canonical, compact) | 10/10, 10/10 | 10/10, 10/10 |
| fixture_v1 latency p50: default / hybrid | 32.3 / 34.4 ms (earlier local run) | 25.8 / 30.4 ms |
| Worst case, service-thread CPU, unbounded hybrid | ~2.5 s | **1.40 s** (default path: 7.39 s) |
| Whole-request overshoot at 0.5 / 1 / 2 / 4 s | 580 / 587 / 615 / 1504 ms (this session); CI reference 364 / 381 / 372 / 829 ms | **11 / 11 / 24 / 23 ms** |
| At 90 % / 97 % of the request's own CPU | not measured | **552 / 91 ms** |
| 4 concurrent requests at 1 s, worst overshoot | 389 ms (CI) | **20 ms** |
| Cancel to reaped; processes left after close | 11.5 ms (CI), 0 | 13.2 ms, 0 |
| Stage worker start; warm round trip | 447 ms; 0.32 ms (CI) | 606 ms; 0.40 ms |

**CI** (benchmarks 48269816410 on `3fa66a0`; 48272498737 on `67f1ae8`):

- 0.5 / 1 / 2 s: 23 / 27 / 25 ms and 7 / 14 / 8 ms.
- 4 s: 92 ms, then 555 ms. On the second runner the request needed 5125 ms in all, so scoring
  completed within 4 s and the residual stages ran over.
- 90 % / 97 % of the request's CPU: 552 / 221 ms.
- 4 concurrent requests at 1 s: 16 ms and 23 ms.

Overshoot is timing-dependent: small when the allowance ends inside a supervised stage, up to
about 0.55 s when it ends after scoring.

- **Total CPU is not saved.** The unbounded hybrid request is charged about the same total CPU as
  before; the work moved, it did not shrink. The gain is that it is now **supervised**.
- **Timing-dependent partial outcomes.** Below the request's own CPU, the stage that crosses the
  allowance is killed and the packet is `BUDGET_EXHAUSTED`. At 0.5–4 s it has no evidence, and
  this is disclosed. A completed stage always selects the same evidence.

## Remaining gap (REQ-BUD-004 stays IN_PROGRESS)

- **Cooperative work after scoring.** Pairwise dedup and finalization still run in the service,
  about 1.1 s of service CPU on the worst case. When an allowance is just above what scoring
  needs, they overshoot: **552 ms at 90 %**. A hard whole-request ceiling therefore does not
  hold.
- **Polling supervisor.** The supervisor polls (20 ms plus `/proc` resolution), so even a
  supervised stage overshoots by a measured 10–25 ms. That is not zero.
- **Other platforms.** Windows has no CPU kill and macOS only 1 s `RLIMIT_CPU`. On both, this
  remains isolation plus wall bounds, not CPU enforcement.
- **Not taken.** Moving dedup and finalization is not done here. The directive allows one bounded
  cycle and no repeated redesign.
