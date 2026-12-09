# v0.5-RC final consolidation report

Response to the [final consolidation directive](V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md), 2026-12-09.

> **Addendum (2026-12-09, [final integration directive](V05_RC_FINAL_INTEGRATION_DIRECTIVE.md)).**
> This report is kept as written. Its statements that #40, #41 and #42 are "not on `main`"
> describe the state at the time. Under the final integration directive the owner authorized
> their merging: #40 was merged at its reviewed head `cf593e8` (`main` `c1183e9`); #41 after
> synchronization at `7671abd` (`main` `f627fc0`); #42 after synchronization at `7863296`
> (`main` `d4da9ac`); this report PR (#43) after synchronization. Two corrections to figures in
> this report are recorded in the final integration report: the overshoot figures of §7
> (including 555 ms) were computed from `cpu_ms_charged`, which left finalization CPU out
> (REG-047), so they understate the whole-request overshoot; and the per-stage attribution
> diagnostic is re-run there with the §13 fix.

Terms used in this report:

- **Measured:** observed in a run cited here.
- **CI:** a GitHub Actions run.
- **Local:** the development Codespace (Linux x86_64, 4 vCPU, Python 3.14). Local figures are
  single runs unless stated otherwise.
- **Estimated:** labelled as such.
- **Unavailable:** said explicitly.

## 1. PR #37–#39 merge outcomes

Every merge below used `gh pr merge --merge --match-head-commit`. There was no force-push and no
protection bypass.

| PR | Reviewed head | Integrated verification | Outcome |
|---|---|---|---|
| #37 REG-045 | `87f4349` (unchanged since review) | Its base tree equals `main` `8362014`, so its CI is the integrated result: ci 48212964456 / 48212942755, benchmarks 48215644550 (eval850 744 VALID_PASS / 40 VALID_TARGET_MISS, inspected in the log). | merged, `main` = `7c9cb61` |
| #38 ADR-0034 | `769095c`, synchronized by merge `884d902` (one conflict in IMPLEMENTATION_STATUS, both entries kept) | ci 48220892546 and 48220885709, documentation 48220892471, benchmarks 48220892469: all four jobs passed; eval850 744 / 40; hybrid packets identical (`ok: true`) | merged at `884d902`, `main` = `5375ec5` |
| #39 report | `a35d415`, synchronized by merge `f932b3c` (the directive saved verbatim, an addendum, `ci_runs` refreshed to `5375ec5`) | ci 48223381624, documentation 48223381622; benchmarks label-gated and skipped, as at review, because `src/` was identical to `main` | merged at `f932b3c`, `main` = `601f651` |

## 2. Final integrated main revision

**`main` = `601f651`.** Post-merge
[ci 48223798788](https://github.com/dlroqa/Super/actions/runs/48223798788) and documentation
48223798754 passed. On the intermediate `5375ec5`, ci 48222928358 and documentation 48222928354
passed.

## 3. Baseline verification

The integrated baseline is `main` `5375ec5`, whose `src/` equals `601f651`. Benchmarks
48220892469 ran on the merged head `884d902`:

- **eval850 (784 generated cases):**
  - 744 VALID_PASS, 40 VALID_TARGET_MISS, 0 execution failures;
  - 5 incorrect COMPLETE;
  - fact recall 0.928.

  These are the figures §3 of the directive asks to preserve. The 66 existing scored cases ran
  in the same job.
- **Defaults kept:** `process` parser isolation, `stage_workers: off`, ADR-0033 admission.
- **Validity gates:** passed in all four benchmark jobs.
- **Experimental measurements** below are kept separate from this baseline.

## 4. Delegated worker cgroup: implementation and real-kernel verification

PR #41, [ADR-0035](https://github.com/dlroqa/Super/pull/41): opt-in, strict only, default
`off`.

**What it does:**

- Parser and stage workers run in an engine-specific child cgroup with its own `memory.max`,
  inside an operator-delegated cgroup v2 directory.
- Each worker joins the group before it imports a parser or reads input, and the supervisor
  confirms membership from `/proc`.
- The strict seccomp filter blocks leaving the group or raising its limit.
- A group OOM kill is reported as `memory_limit`.
- `engine.aclose` kills any straggler and removes the group.

**Real kernel:**

- **Run:** CI job `delegated-cgroup`,
  [ci 48226266381](https://github.com/dlroqa/Super/actions/runs/48226266381) on `c1fc93e`.
  Kernel 7.0, cgroup v2. The job acted as the operator with `sudo` on the ephemeral runner.
- **Configuration:** ancestor `memory.max` 4 GiB, workers with `RLIMIT_AS` 1536 MiB, group
  `memory.max` 512 MiB.
- **Result: 22/22 checks passed.**

| Recorded | Value |
|---|---|
| Configured ceilings | group 512 MiB; effective ancestor 4096 MiB; strict envelope 3648 of 4096 MiB |
| Worker exhaustion: one worker / concurrent / REG-039 workload | `memory_limit` ×1 / 6/6 / 6/6 |
| Group `memory.events` at the end | `max` 655, `oom` 24, `oom_kill` 13; `memory.peak` 512 MiB |
| Service cgroup `memory.events` | `oom` 0, `oom_kill` 0, throughout |
| Service memory | RSS 63 MiB, alive |
| Escape probes from a worker (D's `cgroup.procs`, the service leaf's `cgroup.procs`, the group's `memory.max`) | all `PermissionError` |
| Cancellation under memory pressure | live 0, group empty, reservations 0 |
| Start-up failure (unwritable `cgroup.procs`) | `start_failed`, no orphan, reservation released |
| Remaining processes after cleanup | none; no group left |
| Overhead, strict vs strict + delegated | engine start 1.5 / 2.0 ms; fixture request cold 1396 / 1404 ms, warm 17–19 / 18 ms; worker start 685–688 / 689–695 ms |

Later CI on the final head `2b644e1` passed: ci 48268923734, including Windows, macOS and the
delegated job; documentation 48268923728.

**Defects found and fixed in this workstream:**

1. Simulated-tree test: the pre-5.14 kill fallback could signal a process group.
2. First real-kernel run: settings built without validation silently ignored `delegated`.
3. First real-kernel run: with two OOM kills in one episode, only one was attributed.
4. Windows: the simulated-tree tests used Windows paths.

**Not established:**

- repeated independent runs: one CI job, with three rounds inside each case;
- other kernels;
- systemd `Delegate=yes` and container deployments with a writable cgroup mount.

Delegation was **not** enabled on the owner's infrastructure, including this Codespace, where
`/sys/fs/cgroup` is writable but was not used.

## 5. Cgroup security and deployment prerequisites

**Operator prerequisites:**

- a cgroup v2 directory delegated to the service's user: the directory, `cgroup.procs`,
  `cgroup.subtree_control` and `cgroup.threads`;
- the service running in a leaf below it;
- `memory` enabled in its `cgroup.subtree_control`.

DRE validates these, refuses start-up with the reason, and never changes host settings. It also
refuses start-up when:

- the path is not absolute or contains a symbolic link;
- the subtree is foreign-owned or not writable;
- an ancestor ceiling is unknown;
- the group would exceed the ancestor ceiling or the envelope's worker share, or is below
  64 MiB;
- the mode is not `strict`.

**Concurrency:** each engine has its own exclusive group. Separate users give OS-enforced
separation between instances.

**Limits of the guarantee:**

- The service process has no kernel memory limit of its own. It remains under ADR-0033 admission.
- Interpreter start-up before a worker joins is charged to the service's cgroup.

## 6. Extended supervised-stage implementation

PR #42, [ADR-0036](https://github.com/dlroqa/Super/pull/42): opt-in, because the
`stage_workers: off` default is unchanged.

**Reprofile of the integrated baseline** (local; worst case, 24 pages of 2,000,000 characters;
hybrid on; `thread_time` per stage):

- At 0.5–2 s allowances the service CPU left was 1.14–1.19 s: document bounding ≈44 %,
  injection screening ≈48 %, alias screening 0.
- Unbounded: dedup 761 ms and finalization 370 ms. These run after scoring.
- The earlier 55 % / 40 % attribution is confirmed in shape.

**What was moved:** bounding and injection screening, as one `prepare_document` stage per page.

- It reuses the ADR-0034 worker and request CPU ledger, so there is no new worker subsystem.
- It runs the same functions as the in-process path, so packets are identical.
- Strict, or a spent allowance, leaves an unprepared page out of the analysis. This is disclosed,
  and nothing runs in-process instead.
- Portable mode falls back with disclosure.
- The output is validated as untrusted.

**What was not moved:**

- alias screening (measured 0);
- dedup and finalization (not prioritised by §7; "do not migrate the entire engine").

**Tests:** 23 new. Local suites: 867 passed.

## 7. Before and after: CPU, memory and latency

**Worst case, whole-request CPU overshoot** (CPU charged minus allowance):

| Allowance | Integrated baseline (ADR-0034 hybrid) | With ADR-0036 |
|---|---|---|
| 0.5 / 1 / 2 / 4 s | CI 48215649303: 364 / 381 / 372 / 829 ms. This session, local: 580 / 587 / 615 / 1504 ms. | Local: **11 / 11 / 24 / 23 ms**. CI: see below. |
| 90 % / 97 % of the request's own CPU | not measured | Local: **552 / 91 ms** |
| 4 concurrent at 1 s, worst | CI: 389 ms | Local: **20 ms** |

**Other measurements:**

| | Before | After |
|---|---|---|
| Service-thread CPU, unbounded hybrid | ~2.5 s (default path 7.4 s) | 1.40 s (local) |
| fixture_v1 packets identical to default (canonical / compact) | 10/10 / 10/10 | 10/10 / 10/10 (local) |
| fixture_v1 latency p50, default / hybrid | 32.3 / 34.4 ms | 25.8 / 30.4 ms (local) |
| Cancel to reaped; processes left after close | 11.5 ms (CI), 0 | 13.2 ms, 0 (local) |
| Stage worker start; warm round trip | 447 ms; 0.32 ms (CI) | 606 ms; 0.40 ms (local) |
| Packaging | – | no new dependency |

**Measured CI figures for #42**
([benchmarks 48269816410](https://github.com/dlroqa/Super/actions/runs/48269816410) on `3fa66a0`,
same runner type as the baseline's 48215649303):

| | Integrated baseline (CI) | #42 (CI) |
|---|---|---|
| Overshoot at 0.5 / 1 / 2 / 4 s | 364 / 381 / 372 / 829 ms | **23 / 27 / 25 / 92 ms** |
| 4 concurrent at 1 s, worst overshoot | 389 ms | **16 ms** |
| Service-thread CPU, worst case unbounded: default / hybrid | 5749 / 1898 ms | 4060 / **819 ms** |
| fixture_v1 packets identical (canonical, compact) | 10/10, 10/10 | 10/10, 10/10 (`ok: true`) |
| Stage worker start; warm round trip; cancel to reaped | 447 ms; 0.32 ms; 11.5 ms | 341 ms; 0.20 ms; 6.4 ms |
| eval850 (default path unchanged) | 744 / 40 | 744 / 40 |

The 4 s row is close to the request's own CPU on this runner: the unbounded hybrid request was
charged 4071 ms. Scoring completed there (14 evidence items), so its 92 ms is the residual
cooperative dedup and finalization. The 90 % and 97 % rows were skipped by a filter defect in
the benchmark, fixed in `67f1ae8`. The re-run on `67f1ae8`
([48272498737](https://github.com/dlroqa/Super/actions/runs/48272498737), fixture job):

| Allowance | Overshoot |
|---|---|
| 0.5 / 1 / 2 s | 7 / 14 / 8 ms |
| 4 s | **555 ms**: on this runner the request needed 5125 ms in all, so scoring completed and the residual stages ran over |
| 90 % / 97 % of the request's CPU (4612 / 4971 ms) | **552 / 221 ms** |
| 4 concurrent at 1 s, worst | 23 ms |

Overshoot is timing-dependent. It stays small whenever the allowance ends inside a supervised
stage. When the allowance ends after scoring, the cooperative stages that follow overshoot it by
up to about 0.55 s. That is the measured whole-request gap (§8).

**Not a CPU saving:** total CPU per request is about the same; the work moved into supervised
workers.

**Memory:** the process-group memory of stage workers is bounded per worker by `RLIMIT_AS`
(Linux) and, with ADR-0035, by the group's `memory.max`. The service's peak RSS in eval850 was
about 240 MB in every run.

## 8. Remaining whole-request enforcement gaps

- **Cooperative stages after scoring.** Pairwise dedup and finalization stay cooperative, about
  1.1 s of service CPU on the worst case. An allowance just above what scoring needs is overshot
  by up to 552 ms locally and 555 ms in CI (48272498737).
- **Polling supervisor.** It is not zero-overshoot. Supervised stages overshoot by a measured
  10–25 ms.
- **Other platforms.** Windows has a wall-clock kill only; macOS has `RLIMIT_CPU` at 1 s
  granularity and no memory limit.
- **Aggregate service memory.** It is bounded only by ADR-0033 admission and the per-spawn check,
  not by the kernel. ADR-0035 contains the workers, not the service.

## 9. BUD-004 reconciliation

The wording is unchanged ("Estimated spend and CPU/memory limits; unknown cost not zero"). The
owner-authorized scope is Linux-first.

| Aspect | Linux | macOS | Windows |
|---|---|---|---|
| Per-document CPU | hard (supervisor, `RLIMIT_CPU`) | `RLIMIT_CPU` 1 s | wall only |
| Per-stage CPU (hybrid, opt-in) | hard, measured 10–25 ms overshoot | `RLIMIT_CPU` 1 s | wall only |
| Whole-request CPU | **not hard**: residual dedup and finalization | not hard | not hard |
| Per-worker memory | `RLIMIT_AS` (address space) | none | none |
| Worker-group memory | kernel `memory.max` with ADR-0035 (opt-in, operator delegation) | none | none |
| Aggregate service memory | admission (ADR-0033), not kernel | none | none |
| Wall-clock termination | yes | yes | yes |
| Cancellation | kill and reap, measured 11–15 ms | yes | yes |
| Concurrent reservations | atomic CPU and memory ledgers | same | same |

**Status: stays IN_PROGRESS.** Whole-request CPU is not hard, aggregate service memory is not
kernel-enforced, and macOS and Windows lack hard limits. The authorized implementation is
complete, but completion is not satisfaction (§10). No further redesign was started.

## 10. Calibration defect `e850-cont-058`: root cause and correction

PR #40, REG-046.

**Root cause.** The product page's `<dl><dt>Rated power draw</dt><dd>30.2 W</dd></dl>` lost its
structure on the way to the packet:

1. Trafilatura renders it as `- Rated power draw` followed by an indented `30.2 W`.
2. Line normalization stripped the indent.
3. The segmenter dropped the term, a short item without a digit, and attached the value as a
   heading to an unrelated paragraph.
4. That passage scored below another product's `- Rated power draw: 34.4 W` and was sized out.
5. The blog's outdated 53.5 W resolved the fact, so the packet was COMPLETE with neither the
   page's value nor the contradiction.

**Not the cause:**

- the expected label, which is unambiguous;
- ranking weights;
- contradiction handling;
- subject-value association beyond the lost label.

**Correction** (whitespace only, HTML extraction only):

- A continuation line keeps a marker.
- The segmenter keeps term and value as one record, with or without a digit.

**Development history.** All of it was judged on calibration and regression data.

- The first version joined the lines into one line. Name values (no digit) were then dropped,
  which affected `fact-032` and `fact-061`. The correction was refined.
- The CI benchmarks of `c0d50be` then showed a realworld_v1 regression: q12 became incorrectly
  COMPLETE and q11's recall fell. Cause: a plain-text RFC's indented contents list was joined
  into one record. The correction was restricted to HTML.
- realworld_v1 is now identical to `main`.

**Tests:** 17 regression tests. 6 fail without the correction, including the end-to-end
calibration case.

**Side effect (disclosed, not corrected):** `e850-nonr-015` ("Pick a random number between one
and ten") becomes COMPLETE.

- Objectives without required facts are COMPLETE once they have the profile's target number of
  full-text sources.
- This case reached that target because a fourth irrelevant page's record now carries its value.
- This is a separate, pre-existing rule and outside §11's scope (KNOWN_LIMITATIONS).

## 11. Aggregate validation and regression results

Frozen REG-046 candidate `cf593e8`, CI benchmarks
[48228016125](https://github.com/dlroqa/Super/actions/runs/48228016125), fixture job.

**Validation discipline:**

- Validation partitions were never inspected individually.
- The aggregate figures of the superseded `c0d50be` (48224845667) were seen but not used. The
  only change after them came from the regression corpus.
- This is the single comparison on the frozen implementation.

| | `main` (48220892469) | REG-046 `cf593e8` |
|---|---|---|
| eval850 validation (589): VALID_PASS / target miss | 559 / 30 | **581 / 8** |
| validation fact recall | 0.929 | **0.975** |
| validation incorrect COMPLETE | 4 | **1** |
| validation abstention | 90/90 | 90/90 |
| validation contradiction retained | – | 1.0 |
| calibration (195): VALID_PASS / incorrect COMPLETE / recall | 185 / 1 / 0.926 | 190 / 1 / 0.967 |
| realworld_v1 (regression): recall quick / standard; incorrect COMPLETE | 0.621 / 0.672; 0 | 0.621 / 0.672; 0 |
| realworld_v2 (untouched): recall; incorrect COMPLETE | 0.714; 2 | 0.714; 2 |
| citation grounding (citations resolve), all eval850 | yes | yes |
| evidence size, eval850 packet bytes p50 | – | 3467 (compact 1860.5) |
| resource overhead, eval850 service CPU / reaped worker CPU | 113.7 / 69.3 s | 104.9 / 65.3 s (different runners; not a controlled comparison) |

**Validity:**

- The live benchmark jobs of #40 were INVALID_ENVIRONMENT twice: live upstream search engines
  returned no results. This was an external provider, not the change.
- One bounded retry was made per commit. On `cf593e8` the retry
  ([48269935678](https://github.com/dlroqa/Super/actions/runs/48269935678)) passed all four jobs.
- The deterministic fixture job passed both times.

**Remaining incorrect COMPLETE with REG-046:**

- eval850: 2 (calibration `e850-nonr-015`; validation 1, not inspected);
- realworld_v2: 2 (not inspected).

The historical results are kept: 9, then 5, on `main`.

## 12. Final 850-case evaluation status

- 850 = 784 generated cases (eval850_v1) + 66 existing scored cases. All 784 are valid in every
  run, with 0 execution failures.
- `main`: 744 VALID_PASS / 40 VALID_TARGET_MISS.
- REG-046 candidate (unmerged): 771 / 13.
- **744/850 and 771/850 are not pass rates of the whole suite:** the 66 existing cases are
  scored by their own benchmarks, and their quality figures are unchanged.

## 13. TST-006 reconciliation

**VERIFIED is kept.** The owner-accepted framework holds on the integrated baseline:

- 850 unique scored cases;
- the historical Claude and Fireworks pilots;
- Baselines A and B;
- canonical and compact comparison;
- CPU and memory;
- Baseline C conditional on an auxiliary model (none exists).

Evaluation is complete; targets are not all met. The 40 target misses and 5 incorrect COMPLETE on
`main`, and the earlier 44 and 9, are preserved. Revised measurements are reported separately in
§11. No model inference was run.

**Verification-tooling defect found and fixed (this PR):**

- `benchmarks/attribute_realworld.py` called the now-async `_extract_evidence` without awaiting
  it, since ADR-0034. The CI log showed "coroutine was never awaited".
- The per-stage attribution diagnostic has therefore not run evidence extraction since #38.
- The scored realworld figures come from `eval_realworld.py` and were not affected.
- Regression test: `tests/regression/test_attribution_probe_async.py`.

## 14. Release workflow

- **Inspection:** `.github/workflows/release.yml` on `main` `601f651` is byte-identical to the
  version the owner inspected on `ff1220b`. It has `contents: read` and contains no upload,
  publish, tag push, registry login or secret. The `v*` tag trigger exists, but no tag is
  authorized or created.
- **Dispatch:** `gh workflow run release.yml --ref main` returned **HTTP 403** ("Resource not
  accessible by integration"). It was not bypassed.
- **Manual action for the owner:**
  - commit: `main` `601f651`;
  - workflow: <https://github.com/dlroqa/Super/actions/workflows/release.yml>;
  - steps: Actions, **release**, **Run workflow**, branch `main`, no inputs. Validation only.
- **GOV-001** stays IMPLEMENTED until that run passes and is recorded. **GOV-007** stays BLOCKED
  (licence), and **GOV-008** stays IN_PROGRESS (publication).

## 15. Requirement classifications

**Mandatory (131), on `main`, unchanged in this phase:**

- 126 VERIFIED;
- 2 IN_PROGRESS: BUD-004, GOV-008;
- 1 IMPLEMENTED: GOV-001;
- 1 BLOCKED: GOV-007;
- 1 CONDITIONALLY_SATISFIED: SEC-005, with the browser admission gate preserved.

**Optional (8):** 7 NOT_STARTED, 1 IN_PROGRESS.

No requirement was promoted. The open PRs add evidence to BUD-004 (#41, #42) and EXT-004
(#40) without changing a status.

## 16. CI references

| Run | Commit | Result |
|---|---|---|
| ci 48212964456 / 48212942755; benchmarks 48215644550 | #37 `87f4349` | passed |
| ci 48220892546 / 48220885709; documentation 48220892471; benchmarks 48220892469 | #38 `884d902` | passed |
| ci 48222928358; documentation 48222928354 | `main` `5375ec5` | passed |
| ci 48223381624; documentation 48223381622 | #39 `f932b3c` | passed (benchmarks skipped, label-gated) |
| ci 48223798788; documentation 48223798754 | `main` `601f651` | passed |
| ci 48225338489 | #41 `1a470c6` | cancelled after a check-script bug (duplicate keyword) |
| ci 48225627771 | #41 `3392ccf` | failed: delegated job, 3 real findings fixed in `c1fc93e` |
| ci 48226266381 | #41 `c1fc93e` | delegated job passed (22/22); Windows unit failed (simulated-tree paths) |
| ci 48268923734; documentation 48268923728 | #41 `2b644e1` | passed |
| ci 48224845599; benchmarks 48224845667 | #40 `c0d50be` | ci passed; benchmarks: live-discovery INVALID_ENVIRONMENT; fixture passed but showed the realworld_v1 regression |
| ci 48228016052; documentation 48228016122; benchmarks 48228016125 | #40 `cf593e8` | ci passed; fixture passed; live-benchmark INVALID_ENVIRONMENT |
| ci 48269813852; documentation 48269813574; benchmarks 48269816410 | #42 `3fa66a0` | passed (all four benchmark jobs) |
| ci 48272498648; benchmarks 48272498737 | #42 `67f1ae8` | ci passed; fixture passed (near-limit rows); live-benchmark INVALID_ENVIRONMENT, retried once by label |
| benchmarks 48269935678 | #40 `cf593e8` (retry) | passed (all four jobs) |
| ci 48275929688; documentation 48275927739; benchmarks 48275927646 | #42 `82afdce` (final head) | passed (all four benchmark jobs) |
| release dispatch | `main` | HTTP 403 |

## 17. New PRs awaiting owner review

None of these is authorized for merge. None of their content is on `main`.

| PR | Content | Default changed? |
|---|---|---|
| **#40** REG-046 | definition-list value stays with its term (`e850-cont-058`) | yes: extraction of HTML definition lists |
| **#41** ADR-0035 | optional delegated worker cgroup | no (opt-in, strict only) |
| **#42** ADR-0036 | bounding and injection screening in the hybrid stage worker | no (opt-in) |
| this report | report, verification-tooling fix, records | no |

**Merge notes:**

- The PRs touch the same records (README, KNOWN_LIMITATIONS, traceability, IMPLEMENTATION_STATUS,
  ADR index). Whichever is merged second needs a history-preserving synchronization, which
  resolves those conflicts.
- #41 and #42 both change `engine.py` and `worker.py`. #42's stage handler is used by #41's
  delegated check, which runs stage workers. After both merge, the delegated job should be
  re-run.

## 18. Remaining defects and deviations

- **REQ-BUD-004:** gaps listed in §8 and §9.
- **Incorrect COMPLETE:** on `main`, 5 (eval850) + 2 (realworld_v2); with REG-046, 2 + 2. The
  pre-existing rule for objectives without required facts is recorded.
- **ADR-0035:** not verified on systemd or container deployments; one kernel; one run.
- **Live benchmarks:** live-provider outages (INVALID_ENVIRONMENT) recurred during this phase.
- **Carried over:**
  - REG-011, still open with no new evidence;
  - DEV-007, DEV-008 and DEV-011;
  - the absence of independent security assessment.
- **No new deviation.** One working-practice note: the original test scratch directory was lost
  at a session restart. Nothing committed was lost.

## 19. Internal milestone acceptance scope

**v0.5-RC is accepted as an internal engineering milestone on `main` `601f651`** (§18 owner
authorization).

**Scope:**

- controlled, trusted deployments with operator configuration;
- `strict` (Linux) for untrusted content within that scope;
- the documented limitations.

**What it is not:**

- public production readiness;
- complete satisfaction of the mandatory requirements: BUD-004, GOV-001, GOV-007 and GOV-008 are
  open;
- v1.0.

The candidate improvements (#40, #41, #42) are separately verified and **not** part of the
accepted baseline until the owner merges them.

## 20. Confirmations

- **Inference:** zero paid inference. No Fireworks request and no Claude model-driven benchmark.
  The ledger is unchanged: cumulative debit USD 0.143312600, remaining operational 0.656687400,
  safety reserve 0.20, ceiling 1.00.
- **Accounts and infrastructure:** no billing, quota, reload, credential or account change. No
  paid infrastructure or security service.
- **Merges:** only #37, #38 and #39, in order, at exact heads. #40, #41, #42 and this report are
  open.
- **Not done:** no licence selection, tag, package or image publication, or deployment.
- **Cgroups:** no delegation was enabled on the owner's infrastructure, and no host cgroup
  setting was changed. Cgroup tests ran only on the ephemeral CI runner.
- **Validation data:** no validation case was inspected individually, and no label was changed.

Development stops here, per §20.
