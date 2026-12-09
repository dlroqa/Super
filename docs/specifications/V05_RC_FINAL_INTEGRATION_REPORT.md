# v0.5-RC final integration report

Response to the [final integration directive](V05_RC_FINAL_INTEGRATION_DIRECTIVE.md), 2026-12-09.

Terms used in this report:

- **Measured:** observed in a run cited here.
- **CI:** a GitHub Actions run.
- **Local:** the development Codespace (Linux x86_64, 4 vCPU, Python 3.14). Local baseline and
  candidate figures come from the same machine and script, worst of 3 runs per allowance.
- **Estimate:** labelled as such.
- **Unavailable:** said explicitly.

The directive mentions a "previous FINAL INTEGRATION-ONLY DIRECTIVE". It was never saved to the
repository, so it could not be consulted. It is superseded.

## 1. PR #40–#43 merge outcomes

Every merge used `gh pr merge --merge --match-head-commit`. There was no force-push and no
protection bypass. The reviewed heads were unchanged when this phase began.

| PR | Reviewed head | Merged head | Verification on the merged head | `main` after |
|---|---|---|---|---|
| #40 REG-046 | `cf593e8` | `cf593e8` (base already `601f651`) | ci and benchmarks of the review (48228016052, 48269935678) | `c1183e9` |
| #41 ADR-0035 | `2b644e1` | `7671abd` (merge of `main`, no conflict) | ci 48284581481 and 48284596964, all jobs including the real-kernel delegated job; documentation | `f627fc0` |
| #42 ADR-0036 | `82afdce` | `7863296` (merge of `main`; conflicts in records and one import, both sides kept) | ci 48285327021 and 48285342464, including the delegated job on the combined #41 + #42 code; benchmarks 48285342727, all four jobs | `d4da9ac` |
| #43 report | `1d28309` | `b1ced89` (merge of `main`, directive saved, addendum) | ci 48288578468; documentation 48288579588; benchmarks 48288592482, all four jobs | `0392672` |

The #43 synchronization also carried these records: this directive saved verbatim, CLAUDE.md
and AGENTS.md updated, a dated addendum on the consolidation report (its original text kept),
and the ADR status rows. The same was done for #39 in the previous phase.

## 2. Final integrated main revision

**`main` = `0392672`.** Post-merge [ci 48291379005](https://github.com/dlroqa/Super/actions/runs/48291379005)
and documentation 48291379282 passed: every job, including the real-kernel delegated job.

## 3. CI and benchmark references

| Run | Commit | Result |
|---|---|---|
| ci 48284581481 / 48284596964; documentation 48284581475 / 48284596983 | #41 `7671abd` | passed |
| ci 48285327021 / 48285342464; documentation 48285326922 / 48285342461 | #42 `7863296` | passed |
| benchmarks 48285342727 | #42 `7863296` | passed (all four jobs) |
| ci 48288196119 | `main` `d4da9ac` (post-merge) | **failed**: delegated job, one check (REG-048, §4) |
| ci 48288578468; documentation 48288579588; benchmarks 48288592482 | #43 `b1ced89` | passed (all four jobs) |
| ci 48291379005; documentation 48291379282 | `main` `0392672` | passed |
| CPU-correction PR #44 | see §15 | see §15 |
| release dispatch | `main` `0392672` | HTTP 403 |

No run was retried. No external-provider failure occurred in this phase: the live jobs passed
each time.

## 4. Combined cgroup and hybrid verification

**Real kernel:** the delegated-cgroup job (kernel 7.0, cgroup v2, operator setup by `sudo` on the
ephemeral runner) ran against the combined ADR-0035 + ADR-0036 code four times:

- passed (22/22 checks) on `7863296` twice, and on `0392672`;
- failed one check on `d4da9ac`, whose tree is the same as `7863296`.

**The failure (REG-048, open):**

- In 1 of 6 rounds of the REG-039 workload, a replacement worker was killed by the group's OOM
  killer during start-up, before its ready message. It was reported as `start_failed`, where
  the check expects `memory_limit`.
- The module documentation promises `memory_limit` for group OOM kills, so this is a real,
  intermittent attribution defect.
- **Containment held in that run:** service cgroup `oom` 0 and `oom_kill` 0; group
  `oom_kill` 13; no process or group left; reservations released; the escape probes denied.
- It was not corrected. The directive's only implementation exception is the CPU gap, and the
  check was not relaxed. It is recorded in KNOWN_LIMITATIONS.

What the passing runs verified (record from 48291379005 on `0392672`):

| Property | Result |
|---|---|
| Combined parser and stage workers in the group | `workers_confirmed_in_group`, `stage_workers_in_group`, `service_outside_group`: true |
| Atomic CPU and memory reservations | `reservations_released`; strict envelope 3648 of 4096 MiB fits |
| Strict fail-closed | explicit refusals (missing delegation, foreign owner, memory not enabled, above the ancestor ceiling, process mode); join failure is `start_failed` with no orphan |
| Worker memory exhaustion, service survival | one worker, concurrent workers and the REG-039 workload: `memory_limit`; service `oom_kill` 0 |
| Cancellation, reaping, cleanup | `cancel_reaps_and_releases`, `close_kills_stragglers`, `no_remaining_processes`, `no_group_left` |

**Canonical and compact equivalence:**

- default vs hybrid on fixture_v1: 10/10 and 10/10, in benchmarks 48285342727 and 48288592482;
- eval850 on the combined code: unchanged from REG-046 (§11).

**Defaults are unchanged:** `process` parser isolation, `stage_workers: off`,
`worker_cgroup: off`.

Delegation was **not** enabled on the owner's infrastructure. No host cgroup setting was changed.
The systemd `Delegate=yes` and container-delegation limitations stand (KNOWN_LIMITATIONS).

## 5. Corrected attribution diagnostic

The repaired `benchmarks/attribute_realworld.py` (#43) ran against the integrated code in
benchmarks [48288592482](https://github.com/dlroqa/Super/actions/runs/48288592482):

- **Evidence extraction executes:** packets now have real statuses (COMPLETE, PARTIAL,
  BUDGET_EXHAUSTED) and first-loss stages (recovered, selection, download).
- **Unawaited-coroutine warnings:** 0. The affected runs had 4–5 each.
- **Regression test:** `tests/regression/test_attribution_probe_async.py` passed in every CI run
  above.
- **Results are correct:** the aggregate over the 68 expected values is *identical* to the
  committed record from before the async change
  (`benchmarks/reports/corrective/attribution_after`, 2026-12-08):

  | Status / first loss | Count |
  |---|---|
  | COMPLETE / recovered | 19 |
  | PARTIAL / recovered | 11 |
  | BUDGET_EXHAUSTED / selection | 11 |
  | PARTIAL / selection | 10 |
  | BUDGET_EXHAUSTED / recovered | 10 |
  | PARTIAL / – | 3 |
  | BUDGET_EXHAUSTED / – | 3 |
  | BUDGET_EXHAUSTED / download | 1 |

- **Affected historical results:**
  - Invalid: the attribution step of every benchmark run from `16d340a` (ADR-0034) to the fix
    `b06b173`. Every packet was FAILED and every value was attributed to `ranking`. Verified in
    48220892469, 48228016125, 48269816410 and 48285342727. These were CI logs only and were
    never recorded as results. They are qualified in KNOWN_LIMITATIONS.
  - The committed attribution records predate `16d340a` and are valid. They are kept.
- **`eval_realworld.py` stays valid:** it is scored separately. realworld_v1 recall is
  0.621 / 0.672 (quick / standard) with 0 incorrect COMPLETE, the same as before.

No evidence optimization was undertaken from the diagnostic.

## 6. Reproduced CPU-overshoot baseline

**Workload:** `benchmarks/eval_inprocess_cpu.py`'s worst case (deep, 20 pages of 2,000,000
characters, 20 facts), hybrid on.

**Baseline:** integrated `7863296`, the tree of `main` `d4da9ac`, run in the real tree. The
benchmark script was the candidate's, copied in, because the baseline's script cannot measure
the new allowances.

**Service-thread CPU by stage** (unbounded, local):

| Stage | CPU |
|---|---|
| pairwise passage dedup (3 rounds, ≤ 600 passages) | ≈ 656 ms |
| finalization | ≈ 341 ms (sizing ≈ 230, integrity ≈ 68) |
| coverage assessment | ≈ 107 ms |
| total service thread | 1394 ms |
| stage workers | ≈ 6 s |

This confirms the directive's attribution: dedup, finalization and residual work.

**Measurement defect REG-047.** `cpu_ms_charged`, which the overshoot benchmark subtracted the
allowance from, left finalization CPU out, and coverage assessment was never charged. The
historical overshoot figures, including the **555 ms**, therefore understate the whole request.
The corrected figures, from the ledger total `cpu_ms_request`:

| Allowance (local, worst of 3) | Whole-request overshoot | Old definition |
|---|---|---|
| 0.5 / 1 / 2 / 4 s | 14 / 22 / 24 / 28 ms | 13 / 21 / 23 / 27 ms |
| just before scoring completes (5157 ms) | 14 ms | 13 ms |
| just after scoring completes (5476 ms) | **987 ms** | 649 ms |
| 25 / 50 / 75 % into dedup and finalization | **996** / 989 / 491 ms | 626 / 626 / 125 ms |
| 90 / 97 % of the request's CPU | 672 / 210 ms | 333 / −138 ms |
| 4 concurrent at 1 s | 28 ms | 27 ms |

The worst observed baseline overshoot is **996 ms**. It is a workload result, not a maximum.

## 7. Final CPU correction and scope

PR #44, [ADR-0037](https://github.com/dlroqa/Super/pull/44): opt-in, `stage_workers: off`
unchanged. One cycle, using only the directive's permitted approaches:

1. **Moved into the existing stage worker:**
   - `dedup_passages`: the pairwise loop, the same function in both paths;
   - `size_evidence`: adaptive sizing.

   Outputs are validated as untrusted.
2. **Bounded fallbacks:** a stopped or refused stage falls back to exact-only dedup (O(n), no
   tokenization) and skips sizing. Both are disclosed. Strict never runs them in process.
3. **Accounting (REG-047, all modes):**
   - a cooperative CPU window charged before every stage reservation;
   - coverage assessment and finalization charged.
4. **Checkpoint:** no further round once no stage can be granted CPU.
5. **Headroom:** `stage_cpu_headroom_ms` (150) as `cpu_keep_ms` in the shared ledger. Neither a
   stage nor a strict parser reservation can claim it. It is an **estimate**: the measured
   residual of ≈ 100–120 ms plus the stage overshoot of 10–30 ms.
6. **Integrity check:** each source is normalized once per finalization, with the same result.

**Not introduced:** a worker subsystem, a dependency, a public contract, a cgroup architecture or
an optional capability.

## 8. Before-and-after resource measurements

**Local, the same machine and script, worst of 3 runs.** Overshoot is the whole-request ledger
total minus the allowance:

| Allowance | Baseline | Candidate |
|---|---|---|
| 0.5 / 1 / 2 / 4 s | 14 / 22 / 24 / 28 ms | −124 / −126 / −129 / −137 ms |
| just before / just after scoring completes | 14 / 987 ms | −128 / −47 ms |
| 25 / 50 / 75 % into dedup and finalization | 996 / 989 / 491 ms | −52 / −52 / −39 ms |
| 90 / 97 % of request | 672 / 210 ms | −58 / −48 ms |
| 4 concurrent at 1 s | 28 ms | −101 ms |

**Other measurements:**

| | Baseline | Candidate |
|---|---|---|
| Service-thread CPU, unbounded hybrid | 1347 ms | 504 ms |
| Stage-worker CPU, unbounded | not reported | 7226 ms |
| Total request CPU (ledger), unbounded | 7451 ms | 7398 ms (not a saving) |
| fixture_v1 packets identical (canonical / compact) | 10/10 / 10/10 | 10/10 / 10/10 |
| fixture_v1 latency p50, default / hybrid | 26.4 / 30.6 ms | 26.8 / 36.6 ms |
| Stage worker cold start; warm round trip | 616 ms; 0.57 ms | 622 ms; 0.41 ms |
| 1 MB scoring stage (compute and IPC) | 959 ms | 993 ms |
| Cancel during execution, to reaped | 18.1 ms | 18.4 ms |
| Cancel during worker start-up, to return | 2.4 ms | 2.6 ms |
| Live workers after cancel; processes left after close | 0; none | 0; none |

The candidate figures are negative because the headroom is held back: requests stop up to
150 ms early.

**Independent cross-check** (candidate): service-thread CPU minus the CPU spent awaiting stages,
plus worker CPU.

- 42–52 ms of service CPU (search, fetching, ranking, orchestration) is outside the charged
  windows. Counted in, the worst overshoot is **+5 ms**.
- **Not charged to any request:** the service-thread CPU spent *while* awaiting stages. This is
  the supervisor's `/proc` polling and IPC encoding: 270–290 ms here, about 4 % of worker CPU.
  ADR-0034 excludes it because, under concurrency, it cannot be attributed to one request.
  Counted as request CPU, the worst overshoot is about **+290 ms**.

**CI:** PR #44 benchmarks (§15).

**Process-group memory:**

- Stage workers are bounded per worker by `RLIMIT_AS` (Linux), and with ADR-0035 by the group's
  `memory.max`.
- The delegated job's group `memory.peak` reached its 512 MiB limit under the exhaustion tests,
  as designed.
- Service peak RSS in eval850: about 240 MB.
- Process-group memory of the hybrid worst case at each allowance was **not measured**
  separately.

## 9. Proposed acceptance targets

| Target | Result |
|---|---|
| Whole-request overshoot ≤ 50 ms | **Met for the ledger**: local worst −39 ms, CI worst −91 ms. **Met for the ledger plus uncharged service CPU**: local +5 ms, CI −66 ms. **Not met** if supervision and IPC CPU are counted as request CPU: local about +290 ms, CI +99 ms. |
| Concurrent CPU over-reservation violations: 0 | met. The headroom is protected from every reservation (`test_no_reservation_can_claim_the_headroom`); the existing concurrent-reservation test passes with it. |
| Abandoned computation after cancellation: 0 | met: live workers after cancel 0, during execution and start-up |
| Orphaned worker processes: 0 | met: child-process scan empty; delegated job `no_remaining_processes` |
| Evidence equivalence with sufficient allowance | met: fixture_v1 10/10 canonical and compact; eval850 unchanged (§15) |
| Default configurations unchanged | met: `stage_workers: off`; the default path computes the same packets. Its CPU diagnostics now include finalization (REG-047). |
| New mandatory runtime dependencies: none | met |

## 10. Remaining resource-enforcement limitations

- **No hard whole-request ceiling:**
  - the headroom is an estimate;
  - service CPU outside stage windows (42–52 ms here) is uncharged;
  - supervision and IPC CPU are charged to no request.
- **Polling supervisor:** a stage overshoots its grant by 10–30 ms. The headroom absorbs this
  but does not remove it.
- **Platforms:** macOS has only `RLIMIT_CPU` at 1 s granularity and no memory limit; Windows has
  a wall-clock kill only.
- **Aggregate service memory:** bounded by ADR-0033 admission, not by the kernel.
- **ADR-0035:** REG-048, the start-up OOM attribution; systemd and container delegation
  unverified.
- **What a hard ceiling would need** (ADR-0037):
  - per-stage charging of supervision CPU, or a supervisor outside the service;
  - bounding of the remaining orchestration;
  - a kernel CPU limit for the service.

  This is an architecture change, and was not started.

## 11. Final 850-case evaluation

Integrated code, benchmarks [48288592482](https://github.com/dlroqa/Super/actions/runs/48288592482):

- **eval850_v1, 784 generated cases:** 771 VALID_PASS, 13 VALID_TARGET_MISS, 0 execution
  failures; fact recall 0.973; 2 incorrect COMPLETE (calibration `e850-nonr-015`, the disclosed
  REG-046 side effect left uncorrected, and one validation case, not inspected).
  - Calibration: 190 / 5.
  - Validation, aggregate only: 581 / 8, recall 0.975, 1 incorrect COMPLETE, abstention 90/90.
- **The 66 existing scored cases** ran in the same job, with unchanged quality figures.
- **Regression and validation suites:**
  - realworld_v1: recall 0.621 / 0.672, 0 incorrect COMPLETE;
  - realworld_v2 (untouched): recall 0.714, 2 incorrect COMPLETE.
- 771/784 is **not** a pass rate of the whole 850-case suite.

These match REG-046's accepted figures. Nothing was tuned. No validation case was inspected
individually.

## 12. BUD-004 and TST-006 reconciliation

**REQ-BUD-004** (wording unchanged; Linux-first scope):

| Aspect | Linux | macOS | Windows |
|---|---|---|---|
| Per-document CPU | hard (supervisor, `RLIMIT_CPU`) | `RLIMIT_CPU` 1 s | wall only |
| Per-stage CPU (hybrid, opt-in) | hard; grant overshoot 10–30 ms | `RLIMIT_CPU` 1 s | wall only |
| Whole-request CPU | **not hard**. On `main`: up to 996 ms after scoring (local). With #44: ledger ≤ allowance at every tested allowance, but supervision CPU is uncharged and the headroom is an estimate. | not hard | not hard |
| Per-worker memory | `RLIMIT_AS` | none | none |
| Delegated worker-group memory | kernel `memory.max` (ADR-0035, opt-in); REG-048 attribution | none | none |
| Aggregate service memory | admission (ADR-0033), not kernel | none | none |
| Cancellation and wall clock | kill and reap, 13–18 ms | yes | yes |

**Status: stays IN_PROGRESS.** Meeting the 50 ms ledger target in a candidate PR does not close
the requirement (§11 of the directive).

**REQ-TST-006: stays VERIFIED.** The owner-accepted framework holds on the integrated `main`:
850 scored cases, the historical pilots, Baselines A and B, the representation comparison
(10/10 citations and numbers), CPU and memory measurements, and conditional Baseline C.
Remaining target misses and incorrect COMPLETE outcomes are preserved.

## 13. Requirement classifications

**Mandatory (131) on `main` `0392672`, unchanged:**

- 126 VERIFIED;
- 2 IN_PROGRESS: BUD-004, GOV-008;
- 1 IMPLEMENTED: GOV-001;
- 1 BLOCKED: GOV-007;
- 1 CONDITIONALLY_SATISFIED: SEC-005.

**Optional (8):** 7 NOT_STARTED, 1 IN_PROGRESS. No requirement was promoted.

REG-011, the remaining incorrect COMPLETE outcomes and the historical governance deviations
(DEV-007, DEV-008, DEV-011) are retained. `ci_runs` now point to `0392672`.

## 14. Non-publishing release validation

- **Inspection:** `.github/workflows/release.yml` on `main` `0392672` is byte-identical to the
  version on `601f651`. It has `contents: read` and contains no upload, publish, tag push,
  registry login, secret or deployment step. The `v*` trigger exists, but no tag was created.
- **Dispatch:** `gh workflow run release.yml --ref main` returned **HTTP 403** ("Resource not
  accessible by integration"). It was not bypassed.
- **Manual action for the owner:**
  - commit: `main` `0392672`;
  - workflow: <https://github.com/dlroqa/Super/actions/workflows/release.yml>;
  - steps: Actions, **release**, **Run workflow**, branch `main`, no inputs. Validation only.
- **GOV-001** stays IMPLEMENTED until that run passes and is recorded. **GOV-007** stays BLOCKED
  (licence). **GOV-008** stays IN_PROGRESS (publication).

## 15. CPU-correction PR

**[PR #44](https://github.com/dlroqa/Super/pull/44)** (`feature/cpu-enforcement-final`): opt-in,
open for owner review, **not merged** when this report was written.

> **Post-report update (final closure directive, 2026-12-09):** the owner authorized the merge.
> PR #44 was merged at its reviewed head `10fda1b` as `main` `08c6d36`, with no further change.
> ADR-0037 remains opt-in (`stage_workers: off` by default) and REQ-BUD-004 stays IN_PROGRESS.

**Reviewed head: `10fda1b`.**

**CI on that head:**

- ci 48292262107 and 48292214031 passed every job: Linux, macOS and Windows units;
  integration; MCP compliance and host interop; security; container; build; release mechanics;
  and the real-kernel delegated job, which ran the new dedup and sizing stages inside the
  delegated group.
- documentation 48292262103 passed.
- [benchmarks 48292261852](https://github.com/dlroqa/Super/actions/runs/48292261852) passed all
  four jobs.

**Default path unchanged:**

- eval850: 771 VALID_PASS, 13 VALID_TARGET_MISS, recall 0.973, 2 incorrect COMPLETE;
- validation, aggregate only: 581 / 8;
- realworld_v1: 0.621 / 0.672, 0 incorrect COMPLETE;
- realworld_v2: 0.714, 2 incorrect COMPLETE;
- attribution diagnostic: 0 warnings.

**Hybrid on the CI runner** (Python 3.13, worst of 3 runs per allowance; the request needed
4298 ms unbounded):

| Allowance | Ledger overshoot | Excluding stage waits | Counting supervision and IPC CPU |
|---|---|---|---|
| 0.5 / 1 / 2 / 4 s | −143 / −136 / −128 / −95 ms | −120 / −111 / −103 / −70 ms | −74 / −6 / +28 / +82 ms |
| just before / just after scoring completes | −130 / −131 ms | −106 / −105 ms | +29 / +37 ms |
| 25 / 50 / 75 % into dedup and finalization | −93 / −91 / −92 ms | −67 / −67 / −67 ms | +90 / +85 / **+99** ms |
| 90 / 97 % of request | −101 / −94 ms | −76 / −69 ms | +83 / +98 ms |
| 4 concurrent at 1 s | −124 ms | – | – |

**Other CI figures:**

- fixture_v1 packets identical, 10/10 canonical and compact;
- latency p50 default / hybrid: 15.6 / 20.7 ms;
- stage worker start 338 ms; warm round trip 0.19 ms;
- cancel to reaped 6.2 ms; cancel during start-up 2.0 ms;
- no live or child process after close (`ok: true`).

**CI baseline:** only the old definition is available, because the integrated `7863296` ran the
previous script (benchmarks 48285342727). Its worst figure there was 413 ms, by
`cpu_ms_charged`, which leaves finalization out (REG-047). The same-runner, whole-request
comparison is the local one in §6 and §8.

**Merge:** not merged at the time of this report; merged afterwards as `08c6d36` under the
[final closure directive](V05_RC_FINAL_CLOSURE_DIRECTIVE.md).

## 16. Confirmations

- **Inference:** zero paid inference requests. No Fireworks request and no Claude model-driven
  benchmark. The ledger is unchanged: cumulative debit USD 0.143312600, remaining operational
  0.656687400, ceiling 1.00. The remaining allowance was not treated as permission.
- **Accounts:** no billing, quota, reload, credential or account change. No paid service.
- **Merges:** only #40, #41, #42 and #43, in order, at verified heads. #44 and this report's PR
  are open.
- **Not done:** no licence selection, tag, publication, image push or deployment.
- **Cgroups:** no delegation was enabled on the owner's infrastructure, and no host setting was
  changed.
- **Validation discipline:** no label changed, no validation case inspected individually, and no
  tuning. `e850-nonr-015` was left uncorrected, as directed.

## 17. Engineering development has stopped

The directive's eleven steps are complete:

- the integration is merged;
- the verification is repaired and executed;
- one bounded correction is submitted;
- validation and documentation are done.

**Engineering development has stopped.** After this:

- No further corrective phase, resource-control mechanism, false-COMPLETE tuning, optimization,
  inference or v0.6 work will be started.
- REG-048 and the remaining BUD-004 gaps are recorded for the owner.
- The only actions left are owner decisions: merging #44 and this report's PR, and running the
  release workflow manually.

**Accepted milestone:** the consolidated `main` `0392672` is the internal v0.5-RC engineering
milestone (§16). It is scoped to controlled, trusted deployments with operator configuration
and the documented limitations. It is not public production readiness, not a universal hard
resource guarantee, and not v1.0.
