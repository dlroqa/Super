# ADR-0037: Whole-request CPU correction in the hybrid stage worker

- Status: **implemented as opt-in and experimental**, an extension of ADR-0034 and ADR-0036
  ([final integration directive §6–§10](../specifications/V05_RC_FINAL_INTEGRATION_DIRECTIVE.md));
  separate PR pending owner review. Default unchanged: `stage_workers: off`.
- Date: 2026-12-09
- Kind: resource control, opt-in; one shared accounting correction (REG-047)
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015, INV-018. Related:
  ADR-0017, ADR-0026, ADR-0032, ADR-0034, ADR-0036.

## Context

With ADR-0036, a stage worker could stop a request's computation within 10–30 ms of its CPU
allowance whenever the allowance ended inside a supervised stage. When it ended after passage
scoring, the cooperative stages that followed (pairwise passage deduplication, adaptive sizing
and the rest of finalization) ran in the service process regardless. The consolidation report
measured up to 555 ms of overshoot in CI.

The baseline was re-established on the integrated `main` (`7863296`, the tree of `d4da9ac`)
before any change. Local measurements on the worst case
(`benchmarks/eval_inprocess_cpu.py`: deep, 20 pages of 2,000,000 characters, 20 facts, hybrid
on), unbounded, service-thread CPU per stage (`time.thread_time`):

| Stage (service thread) | CPU |
|---|---|
| pairwise passage dedup, 3 rounds, ≤ 600 passages | ≈ 656 ms |
| finalization | ≈ 341 ms, of which adaptive sizing ≈ 230 ms and integrity checks ≈ 68 ms |
| coverage assessment | ≈ 107 ms, partly never charged |
| total service thread | 1394 ms |

**REG-047, a measurement defect.** Two kinds of CPU were missing from the figures:

- Finalization CPU was added to the request ledger (`cpu_ms_request`) but not to
  `cpu_ms_charged`. Every earlier overshoot figure, including the 555 ms, was computed from
  `cpu_ms_charged`, so finalization was left out.
- The per-round coverage assessment was never charged at all.

With the whole-request ledger, the local baseline's worst overshoot is **996 ms**. The historical
definition gives 649 ms for the same row.

## Decision

The smallest combination the profile justifies, all inside the existing ADR-0034 stage worker
and request CPU ledger:

1. **Two more pure stages** in `dre.evidence.stages`, run by the same stage worker:
   - `dedup_passages`: the engine's pairwise loop, unchanged in substance. It returns kept
     indices, lineage pairs and conflict pairs.
   - `size_evidence`: `sizing.select` over plain rows with conflict index pairs.

   Both outputs are validated as untrusted (`_validate_dedup`, `_validate_sizing`). The default
   path calls the same functions in process, so packets are identical by construction.
2. **Fail closed, bounded.** When a stage is refused or stopped at the allowance, or strict
   isolation has no worker:
   - dedup falls back to exact-hash merging only. This is O(n) with no tokenization, and it is
     disclosed.
   - sizing is skipped. The token allowance still bounds the evidence, and this is disclosed.

   Portable mode with a worker failure (not a CPU stop) falls back in process, as ADR-0034 does.
3. **Cooperative CPU window** (accounting correction, all modes):
   - Service-thread CPU from scoring to coverage assessment is charged to the ledger before
     every stage reservation. A stage is never granted CPU the service already used.
   - Coverage assessment and finalization are charged into `cpu_ms_charged` (REG-047).
4. **Checkpoint** (hybrid only): when no stage could be granted any more CPU, no further round
   starts. Coverage assessment and query expansion are skipped.
5. **Headroom** (hybrid only): `defaults.isolation.stage_cpu_headroom_ms`, default 150, range
   0–5000.
   - It is a `cpu_keep_ms` in the shared `BudgetController`, so no reservation can claim it:
     neither a stage nor a strict parser document.
   - It covers two things: the bounded cooperative work after a stopped stage (exact-only dedup,
     finalization) and the supervisor's kill latency.
   - It is an **estimate**, not a kernel guarantee. The figure came from the measured residual
     (≈ 100–120 ms on the worst case after step 6) plus the stage overshoot (10–30 ms).
6. **Integrity check bounded**: each source document is normalized once per finalization, not
   once per evidence item (`integrity_reference`). The result is identical, and on the worst
   case the check fell from ≈ 65 ms to < 1 ms per item set.

## Measurements

Local, same Codespace and same script (`eval_hybrid_stages.py --repeat 3`), worst of 3 runs per
allowance. Overshoot means the ledger total (`cpu_ms_request`) minus the allowance:

| Allowance | Baseline `7863296` | Candidate |
|---|---|---|
| 0.5 / 1 / 2 / 4 s | 14 / 22 / 24 / 28 ms | −124 / −126 / −129 / −137 ms |
| just before scoring completes | 14 ms | −128 ms |
| just after scoring completes | 987 ms | −47 ms |
| 25 / 50 / 75 % into dedup and finalization | 996 / 989 / 491 ms | −52 / −52 / −39 ms |
| 90 / 97 % of the request's CPU | 672 / 210 ms | −58 / −48 ms |
| 4 concurrent at 1 s | 28 ms | −101 ms |
| fixture_v1 packets identical (canonical / compact) | 10/10 / 10/10 | 10/10 / 10/10 |
| processes left after cancel and close | 0 | 0 |

The candidate figures are negative because the headroom is held back: every request now stops
about 150 ms before its allowance in the worst case.

**Independent cross-check** of the candidate: service-thread CPU minus the CPU spent awaiting
stages, plus worker CPU.

- The service thread spends **42–52 ms** outside the charged windows (search, fetching, ranking,
  orchestration). The ledger never charged this CPU, before or after.
- Counted in, the worst whole-request overshoot is **+5 ms**.
- **Not counted anywhere:** the service-thread CPU spent *while* awaiting a stage. This is the
  supervisor's `/proc` polling and IPC encoding, about 4 % of worker CPU (270–290 ms for this
  request).
  - ADR-0034 excludes it because, with concurrent requests, it cannot be attributed to one
    request.
  - If it is attributed to the request, the worst-case whole-request overshoot is about
    **+290 ms**.

The proposed 50 ms target is therefore met for the ledger, and for the ledger plus the uncharged
service CPU outside stage waits. It is **not** met if supervision and IPC CPU are counted as
request CPU. CI measurements: see the final integration report.

**Not a CPU saving.** The total CPU per request is about the same, and slightly higher with IPC.
The work moved into supervised workers.

## Consequences

- With `stage_workers: on`, every request stops up to `stage_cpu_headroom_ms` before its
  allowance. A request whose stages need more than `allowance − headroom` ends earlier and
  explicitly incomplete (BUDGET_EXHAUSTED), where it would previously have overshot.
- The default path (`stage_workers: off`) runs the same functions. Its packets are unchanged.
  Its CPU diagnostics now include finalization and coverage assessment (REG-047), so a
  `process`-mode request is charged slightly more than before.
- Two more stage kinds in the closed set of the stage worker. Inputs are bounded by
  `MAX_STAGE_PASSAGES` and IPC frame limits, as before.
- No new worker subsystem, dependency, public contract, cgroup architecture or optional
  capability.

## What would still be required for a hard whole-request ceiling

- Charging supervision and IPC CPU per request. This needs per-stage accounting of the polling
  thread, or a supervisor outside the service process.
- Bounding the remaining cooperative work outside the stage windows: search handling, fetching,
  ranking, orchestration.
- A kernel-enforced service CPU limit, for example a CPU-controller cgroup for the service.
  This would be an architecture change outside this directive.
- The same guarantees on macOS (only `RLIMIT_CPU` at 1 s granularity) and Windows (wall clock
  only).

REQ-BUD-004 stays **IN_PROGRESS**.
