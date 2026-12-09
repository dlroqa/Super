# v0.5-RC defect resolution report

Response to the [defect resolution directive](V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md), 2026-12-09.

- "Measured" means observed in a run cited here.
- "CI" means a GitHub Actions run.
- Local figures come from the Codespace (Linux x86_64, 4 vCPU, Python 3.14) and are single
  runs unless stated otherwise.
- No figure below is estimated unless marked as such.

## 1. Repository and PR state

| Item | State |
|---|---|
| `main` | **`8362014`**: PR #36 merged at its reviewed head `9a113b7` |
| PR #36 (`feature/closure-eval850`) | **merged** after every §16 prerequisite (§17) |
| PR #37 (`feature/question-echo-reg045`) | open, owner review: REG-045 question-echo correction |
| PR #38 (`feature/hybrid-stages`) | open, owner review: ADR-0034 opt-in hybrid stage workers |
| This report (`docs/defect-resolution-report`) | open, owner review: report, TST-006 reconciliation, `ci_runs` refresh |

## 2. REG-039: root cause and containment

**Root cause:** the configuration let the workers' permitted memory exceed what the cgroup had
left. Kernel log (ci 48200983983 on `ff1220b`): one memcg OOM event killed the worker
(`oom_score_adj` 1000, 748 MB) and, 0.6–1.6 ms later, before the worker's memory was freed, the
service (34 MB). `memory.oom.group` was 0. Worker OOM priority chooses the first victim; it does
not protect the service.

**Containment** ([ADR-0033](../decisions/ADR-0033-strict-memory-envelope.md), merged in #36):

- **Strict start-up admission:** strict refuses to start (fail closed, CLI exit 2) unless the
  conservative envelope in §3 fits under the **effective** ceiling. That is the tightest
  `memory.max` over the own cgroup and every ancestor. An unreadable level makes the ceiling
  unknown, and strict is refused.
- **Runtime reservations:** each worker spawn reserves `memory_mb` plus kernel overhead
  atomically, under a lock, before the process exists. The reservation is released only after
  the process is reaped. A killed worker whose exit is not confirmed keeps its reservation.
- **Per-spawn service-side check:** cgroup unreclaimable usage minus the live workers' RSS. A
  spawn is refused (`memory_unavailable`, an explicit outcome, never in-process) when the service
  has outgrown its reserve.
- **Pool fix:** `WorkerPool.start()` no longer spawns past the pool size; it now counts busy
  workers.
- **Not changed:** no limit was raised automatically, no safeguard was reduced, and strict is
  never downgraded.

**Not a kernel-level isolation guarantee:** the service process has no memory limit separate
from the workers. A service that outgrows its declared reserve can still be OOM-killed. The L1
cache is bounded by entries, not bytes, and queued pages are bounded by request concurrency.
The stronger alternative, a delegated child cgroup for the workers, needs operator cgroup
delegation: systemd `Delegate=yes`, or a writable `/sys/fs/cgroup` in the container. On a
default `docker run` that mount is read-only. It was evaluated in ADR-0033 and is **not
implemented**; it is offered for owner review if the residual service-side risk must be closed.

## 3. Memory envelope and admission

```text
required = service_reserve_mb                    (declared; default 384)
         + other consumers in the cgroup         (measured: unreclaimable usage - own RSS)
         + workers x 48 MiB IPC buffers          (24 MiB request + 12 MiB response frame
                                                  + 12 MiB decoded response)
         + workers x (memory_mb + 16 MiB)        (RLIMIT_AS + page tables, stacks, pipes)
         + memory_headroom_mb                    (64)
         <= effective memory.max
also:      measured service RSS + in-flight fetch buffers <= service_reserve_mb
```

- **Defaults** (2 × 768 MiB): **2112 MiB**. A 768 MiB container is refused with the full
  breakdown in the error.
- **CI container check:** 2 × 152 MiB workers with a 256 MiB reserve gives **752 MiB**
  (measured floor 165 MiB). The check computes this with `max_worker_memory_mb`.
- **With stage workers** (#38): add `stage_pool_size × (stage_memory_mb + 16)` plus their IPC
  buffers.
- **`process` mode** (the default) performs **no** admission. That is documented in
  KNOWN_LIMITATIONS.

## 4. Controlled service-survival verification

Regression tests (`tests/regression/test_strict_memory_envelope_reg039.py`, 11 tests; the
cgroup, plan, ledger and reaping tests also run on Windows and macOS) cover:

- unsafe and valid configurations, including the exact boundary;
- nested limits (the tightest ancestor wins, a `max` leaf under a limited parent);
- missing, unreadable and garbage `memory.max`;
- concurrent reservations: 16 threads against capacity 3 grant exactly 3;
- the service-outgrown refusal;
- worker allocation failure, repeated concurrent memory-heavy workers, replacement and service
  survival;
- cancellation while holding resident memory, with the reservation kept until reaped;
- an exhausted envelope gives an explicit `memory_unavailable`, never in-process work;
- reservation cleanup.

**Original pathological workload under the corrected envelope** (`scripts/container_strict_check.py`,
`docker run --memory 768m`):

- the original configuration (one worker allowed 4× the ceiling) and the defaults are refused at
  start-up;
- then 5 rounds of 2 concurrent workers, each allocating 4× the ceiling;
- then resident memory near the limit, and a cancelled round.

| Run | Repetitions | Outcome | `memory.events` after | Peak | Exit / OOMKilled |
|---|---|---|---|---|---|
| Local (Docker, cgroup v2) | 3 container runs × 5 rounds | 30/30 `memory_limit`, 3/3 checks ok | `max` 0, `oom` 0, `oom_kill` 0 | 259–267 MiB of 768 | 0 / false |
| CI ci 48209903457 (`4e6776d`) | 3 × 5 | all ok | `oom_kill` 0 | 281–282 MB | 0 / false |
| CI ci 48210614461 (`9a113b7`) | 3 × 5 | all ok | `oom_kill` 0 | ok | 0 / false |

The same CI step also checks that the default strict configuration in 768 MiB exits 2 with the
REG-039 message and no traceback.

**REG-039 is resolved for strict mode by containment, not by lower frequency.** The workers
cannot exceed their `RLIMIT_AS`, and that allowance fits under the ceiling by construction. No
round in any run reached `memory.max`: the `max` and `oom` counters are 0. The residual risk is
the service-side risk stated in §2.

**Found while running the full suite on #38:** once the test process itself had grown past the
384 MiB reserve, strict admission refused, correctly. The strict tests now declare a reserve
sized for the pytest process. The rule was not weakened.

## 5. Windows CI failures

- **Evidence:** ci 48204108219 (pull_request) and 48204097123 (push) on `09f41b7`. The same 3
  tests failed in `tests/unit/test_default_extraction_checks.py`:
  `ModuleNotFoundError: No module named 'resource'`.
- **Cause:** `benchmarks/eval_default_extraction.py` imported the POSIX-only module at top
  level. This was an unsupported platform mechanism. It was **not REG-039**, and Linux and macOS
  passed.
- **Fix:** a guarded import, the same pattern as `eval_850.py`. The measured run refuses
  explicitly on non-POSIX platforms.
- **Regression test:** `test_module_loads_without_posix_resource` fails without the fix.
- **Result:** Windows passed on every later run: 48209903457, 48210614461, 48212964456 (#37),
  48215573283 (#38). No test was disabled and no assertion weakened.

## 6. ADR-0032 production scope (PR #38, ADR-0034)

The scope was chosen from a profile of in-service CPU on the worst-case input:

| Stage | Share | Moved |
|---|---|---|
| Passage scoring | ~62 % | yes |
| Document `simhash` | ~18 % | yes |
| Segmentation and bounding | ~16 % | no |
| Finalization | ~4 % | no |
| Ranking | < 0.2 % | no |

- **Opt-in:** `defaults.isolation.stage_workers: on`. The default is `off`, so the production
  path is unchanged; #38's eval850 matches `main` exactly.
- **Shared functions:** `dre.evidence.stages`, called by both paths.
- **Reuse:** the same worker module (`--stages`, a closed handler set) and the same pool; no new
  dependency and no new public contract.
- **Service keeps:** authentication, tenancy, providers, cache, audit, orchestration and
  admission.

## 7. Atomic CPU reservation verification

`tests/security/test_hybrid_stages.py` checks the following:

- **Atomic reservation:** a stage reserves all remaining request CPU. A document asking at the
  same time is granted 0. The measured stage CPU is charged once.
- **Kill at the limit:** a stage killed at a 300 ms allowance is charged its allowance plus the
  measured overshoot. Local overshoot was 10 ms (bound 150 ms).
- **Release timing:** the reservation is released only after the pool has killed and reaped the
  worker, and the next stage is refused without starting a worker.
- **No double counting:** service-thread CPU spent while awaiting a stage is excluded from the
  in-service charge.
- **Unchanged:** per-document parser limits and wall deadlines.
- **Not hard:** service-side CPU outside the moved stages stays cooperative (§10).

## 8. Strict fail-closed tests

All in `tests/security/test_hybrid_stages.py` unless noted:

- **Strict worker start failure:** no stage runs in-process. The in-process functions are
  patched to raise, and the packet is a disclosed partial result.
- **Portable fallback:** disclosed in `limitations`, with evidence equal to the default.
- **Malformed output:** stage output and garbage frames give `malformed`; the worker is reaped
  and the reservation released. Seven malformed score shapes and four malformed hash shapes are
  rejected.
- **Cancellation:** a running stage, and a worker **still starting**, are both killed and
  reaped. The second was a defect affecting parser workers too: the worker stayed live until
  pool close. It is fixed in #38 with a regression test that fails without the fix.
- **Exhausted allowance:** further stages are refused.
- **Configuration:** `stage_workers: on` with `mode: off` is a configuration error.
- **Environment:** sanitized for stage workers.

## 9. Platform guarantees (owner-authorized Linux-first scope; BUD-004 wording unchanged)

| | Linux | macOS | Windows |
|---|---|---|---|
| Parser CPU per document | hard: `/proc` supervisor about 10 ms, `RLIMIT_CPU` backstop | `RLIMIT_CPU`, 1 s granularity | wall-clock kill only |
| Stage CPU (#38, opt-in) | hard: supervisor, measured 10 ms local | `RLIMIT_CPU`, 1 s | wall-clock only |
| Per-worker memory | `RLIMIT_AS` (address space, not RSS) | none | none |
| Aggregate memory | operator `memory.max` plus strict envelope (admission) | none | none |
| `strict` | available (x86_64, aarch64) | refused | refused |
| Residual cooperative work | orchestration, bounding and segmentation, injection and alias screening, coverage, finalization | same | same |

- **Operator configuration for strict:** `memory.max` ≥ the envelope (§3).
- **Unsupported:**
  - strict without a ceiling, unless `service_memory_ceiling: optional` is set (then nothing is
    validated);
  - stage workers with `mode: off`.

## 10. Production measurements (PR #38; `benchmarks/eval_hybrid_stages.py`)

| | Local | CI (benchmarks 48215649303) |
|---|---|---|
| fixture_v1 packets identical, canonical and compact | 10/10 and 10/10 | 10/10 and 10/10 |
| fixture_v1 latency p50, default → hybrid | 32.3 → 34.4 ms | in report |
| Worst case, service-thread CPU, default → hybrid | 7898 → 2524 ms | 5749 → 1898 ms |
| Whole-request overshoot at 0.5 / 1 / 2 / 4 s | 561 / 539 / 966 / 1214 ms | 364 / 381 / 372 / 829 ms |
| 4 concurrent requests at 1 s, worst overshoot | 575 ms | 389 ms |
| Stage worker start | 613 ms | 447 ms |
| Warm round trip | 0.52 ms | 0.32 ms |
| 1 MB scoring stage (1,000 passages; compute plus IPC, not IPC alone) | 921 ms | in report |
| Cancel to reaped | 14.8 ms | 11.5 ms |
| Processes left after cancel and close | 0 | 0 |
| Packaging | no new dependency | – |

- **Where the overshoot comes from:** it is service-side, not the stage. A profile at a 1 s
  allowance puts it in `_bounded` (document cutting and re-segmentation, about 55 %) and in
  injection and alias screening (about 40 %). IPC encoding is about 24 ms.
- **Timing-dependent partial results:** at small allowances the scoring stage is stopped and the
  packet has no evidence (`BUDGET_EXHAUSTED`, disclosed). A completed stage always selects the
  same evidence.
- **Prototype figures:** the earlier figures (9–28 ms overshoot, 25 ms cold start, 0.064 ms
  warm, 6.9 ms per MB) were synthetic. The production stage costs more at start-up (it loads the
  parser and stage modules) and per call.

## 11. BUD-004: remaining gaps and status

**IN_PROGRESS**; the wording is unchanged. The remaining gaps:

- no hard whole-request CPU ceiling: residual in-service work is 1.1–2.5 s on the worst case even
  with stage workers;
- no CPU or memory kill on Windows;
- no memory limit on macOS;
- aggregate memory exists only in strict, by admission;
- `process` mode has no memory admission.

The next step, which was **not** taken, is to move document bounding and screening into the stage
worker as well. The directive asks for the smallest scope and no repeated redesign.

## 12. Question-echo correction (PR #37, REG-045)

- **Defect:** in `e850-unan-012` ("What is the default port of Yelomora? I have searched
  everywhere."), the question sentence was already a non-answer. The final term check, however,
  used the whole passage's stems, and the question-form page title was accepted as the subject.
- **Correction:** deterministic, with no models.
  - Fact terms count only from asserted sentences. Absence statements still assert their
    subject, which preserves REG-025.
  - A question title supplies no subject terms. Host labels and plain titles still do, which
    preserves REG-031.
- **Tests:** `tests/regression/test_question_echo_reg045.py` (11 tests). Five fail without the
  fix, including the end-to-end calibration case. REG-025, REG-031, REG-036 and REG-040–REG-044
  pass.

## 13. Before and after (calibration and regression inspected; validation in aggregate only)

| Set | Before (main / #36) | After (#37) |
|---|---|---|
| Calibration, 195 cases (local and CI) | 182 VALID_PASS, 4 incorrect COMPLETE, recall 0.926 | **185**, **1**, 0.926 (only the 3 `una_echo` cases changed: COMPLETE → PARTIAL) |
| Regression: fixture_v1, discovery_v1, realworld_v1 (local) | – | every quality figure unchanged; fixture_v1 packets identical (20/20 canonical and compact) |
| **Validation, 589 cases (CI 48215644550; aggregate only)** | 558 VALID_PASS, 5 incorrect COMPLETE, abstention 89/90, recall 0.929 | **559**, **4**, **90/90**, 0.929 |
| realworld_v2, untouched (CI, aggregate) | recall 0.714, 2 incorrect COMPLETE | unchanged |

Validation was run once against the candidate and not tuned against.

## 14. Remaining incorrect COMPLETE outcomes

- **Historical (kept):** 9 in eval850 on the frozen engine (5 validation, 4 calibration).
- **With #37:** 5 remain.
  - 1 calibration: `e850-cont-058`, a contradiction case of a different class.
  - 4 validation: not inspected, as §12 requires.
- **realworld_v2:** 2 (v04, v14), unchanged.

These are recorded for owner review. The authorized work was not expanded.

## 15. Updated 850-case results

850 = 784 generated (eval850_v1) + 66 existing scored. The new suite's 784 cases are
**all valid** in every run. **740/850 is not the suite's pass rate.**

| Candidate | VALID_PASS | VALID_TARGET_MISS | Execution failures | Incorrect COMPLETE | Fact recall |
|---|---|---|---|---|---|
| `main` `9a113b7` (benchmarks 48210614446) | 740 | 44 | 0 | 9 | 0.928 |
| PR #37 (48215644550) | **744** | **40** | 0 | **5** | 0.928 |
| PR #38, hybrid off (48215649303) | 740 | 44 | 0 | 9 | 0.928 |

The 66 existing cases (fixture_v1, discovery_v1, realworld_v1) ran in the same jobs. Their
quality figures are unchanged (realworld_v1 0.621 quick / 0.672 standard, 0 incorrect COMPLETE).

## 16. TST-006 reconciliation

- **Requirement text** (unchanged): "Baselines A and C; host inference rounds/tokens; CPU/memory;
  850-case suite". MASTER calls the 850 cases a proposed suite, expanded incrementally. It is an
  evaluation-and-reporting obligation with no performance threshold.
- **Owner-accepted framework (§13):**
  - 850 unique scored deterministic end-to-end cases;
  - the historical Claude and Fireworks actual-inference pilots;
  - Baselines A and B;
  - canonical and compact comparison;
  - CPU and memory;
  - Baseline C conditional on auxiliary-model activation (none exists).
- **Evidence:** every element has CI or recorded evidence. Benchmarks 48210614446: 784/784
  valid, 0 execution failures, Baseline A beside B, compact sizes, CPU and RSS.
- **Promotion:** **promoted to VERIFIED** with `gen_traceability.py --promote`, after the
  `ci_runs` refresh to `8362014` (ci 48213270364, documentation 48213270370).
- **Evaluation complete is not targets met:** 44 VALID_TARGET_MISS and 9 incorrect COMPLETE on
  `main` (40 and 5 with #37) are preserved in its notes and here.

## 17. PR #36 conditional merge

Every §16 prerequisite held on the exact head `9a113b7`:

1. **REG-039:** contained and verified (§4).
2. **Windows:** fixed (§5).
3. **Required checks on the exact head:**
   - ci 48210614461 (pull_request) and 48210606973 (push) passed: 38 checks, 4 label-gated
     skips;
   - documentation 48210614578 passed.
4. **Benchmarks:** 48210614446 passed; validity gates passed in all four jobs.
5. **History:** failed runs (48204108219, 48204097123, 48200983983, 48201567782, 48209903457
   [bandit]) and DEV-011 are recorded.

Merged with `gh pr merge 36 --merge --match-head-commit 9a113b7…`, giving `main` = `8362014`.
There was no force-push and no protection bypass. Post-merge on `main`: ci 48213270364 and
documentation 48213270370 passed.

## 18. New PRs awaiting owner review

| PR | Content | CI |
|---|---|---|
| **#37** REG-045 | question-echo correction | ci 48212964456 and 48212942755 passed; documentation passed; benchmarks 48215644550 passed |
| **#38** ADR-0034 | opt-in hybrid stage workers | ci 48215573283 and 48215541178 passed; benchmarks 48215649303 passed |
| this report | report, TST-006, `ci_runs` | pending at the time of writing |

None is authorized for merge.

## 19. Release workflow

- **Re-verified:** `.github/workflows/release.yml` on `8362014` is byte-identical to the one the
  owner inspected on `ff1220b`. It has `contents: read`, no upload, tag, publish, login or
  secret, and is guarded by `check_docs`.
- **Dispatch:** `gh workflow run release.yml --ref main` returned **HTTP 403** ("Resource not
  accessible by integration"). It was not bypassed.
- **Manual action for the owner:** GitHub, Actions, **release**, **Run workflow**, branch
  **`main`** (validated revision `8362014`), no inputs.
- **GOV-001** stays IMPLEMENTED until that run passes and is recorded.
- **GOV-007** stays BLOCKED (no licence) and **GOV-008** IN_PROGRESS (publication blockers).

## 20. Requirement counts

- **Mandatory (131):**
  - **126 VERIFIED**: was 125, plus TST-006;
  - 2 IN_PROGRESS: BUD-004, GOV-008;
  - 1 IMPLEMENTED: GOV-001;
  - 1 BLOCKED: GOV-007;
  - 1 CONDITIONALLY_SATISFIED: SEC-005, with the browser admission gate preserved.
- **Optional (8):** 7 NOT_STARTED, 1 IN_PROGRESS.

## 21. CI references

| Run | Commit | Result |
|---|---|---|
| ci 48204108219 and 48204097123 | `09f41b7` | failed (Windows `resource`) |
| ci 48209903457 | `4e6776d` | failed (bandit B101 only); Windows and container passed |
| benchmarks 48209903572 | `4e6776d` | cancelled by the next push |
| ci 48210614461 and 48210606973; documentation 48210614578; benchmarks 48210614446 | `9a113b7` | passed |
| ci 48213270364 and documentation 48213270370 | `main` `8362014` | passed |
| ci 48212964456 and 48212942755; benchmarks 48215644550 | #37 `87f4349` | passed |
| ci 48215573283 and 48215541178; benchmarks 48215649303 | #38 `769095c` | passed |

## 22. Remaining defects, deviations and blockers

- **REG-039:** residual service-side risk (§2). `process` mode has no memory admission.
- **BUD-004:** gaps in §11.
- **Incorrect COMPLETE:** 5 remain with #37 (§14), plus 2 in realworld_v2.
- **Carried over:** REG-011, still open with no new evidence; DEV-008 (DOCX/PPTX); DEV-011
  (recorded); DEV-007.
- **No new deviation:** the CI strict check now uses an operator configuration that fits its
  container (§3); the container limit was not raised.
- **Administrative:**
  - release-workflow run (owner action, §19);
  - licence (GOV-007);
  - publication (GOV-008);
  - owner review of #37, #38 and this report;
  - an owner decision on the delegated worker cgroup (ADR-0033) and on whether to move the
    remaining in-service stages (ADR-0034).

## 23. Confirmations

- **Zero paid inference.** No Fireworks request and no Claude model-driven benchmark. The ledger
  is unchanged: conservative cumulative debit USD 0.143312600, remaining operational
  0.656687400.
- **No account changes:** no quota, billing, reload, payment or credential change.
- No licence selection, tag, package or image publication, deployment or paid security service.
- **Merges:** only PR #36, after its prerequisites. #37, #38 and this report are open for review.
- No validation case was inspected for tuning, and no label was changed. Historical outputs and
  the original nine incorrect COMPLETE results are kept.

Development stops here, per §19.

## Addendum (2026-12-09): integrated baseline under the final consolidation directive

The owner's [final consolidation directive](V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md) §2
authorized merging #37, #38 and this PR in that order. The sections above are unchanged, as
written before the merges. This addendum records what changed afterwards.

| Step | Head | Verification | Result |
|---|---|---|---|
| Merge #37 | `87f4349` (reviewed head; its base tree equals `main` `8362014`) | ci 48212964456 and 48212942755; benchmarks 48215644550: 744 VALID_PASS, 40 VALID_TARGET_MISS | merged, `main` = `7c9cb61` |
| Synchronize #38 | `884d902` (merge of `7c9cb61`; one conflict in IMPLEMENTATION_STATUS, both entries kept) | ci 48220892546 and 48220885709; documentation 48220892471; benchmarks 48220892469: all four jobs passed, eval850 744/40, hybrid packets identical (`ok: true`) | merged, `main` = `5375ec5` |
| Synchronize this PR | merge of `5375ec5` | this PR's checks | pending owner-authorized merge after its checks |

**Integrated baseline** (`main` `5375ec5`, whose tree is the merged #38 head `884d902`):

- REG-045 and ADR-0034 (opt-in, `stage_workers: off`) together, with ADR-0033 strict
  admission and `process` as the default.
- eval850, 784 generated cases (benchmarks 48220892469): **744 VALID_PASS, 40
  VALID_TARGET_MISS, 0 execution failures, 5 incorrect COMPLETE, fact recall 0.928**.
- These are the #37 figures of §15; the hybrid default `off` changes nothing.
- The 66 existing scored cases ran in the same job.

**Requirement records:**

- REQ-TST-006 keeps VERIFIED on this evidence (§16): the evaluation obligations hold on the
  integrated baseline, and its notes record the integrated figures.
- REQ-BUD-004 stays IN_PROGRESS (§11).
- `ci_runs` refer to `main` `5375ec5`.
