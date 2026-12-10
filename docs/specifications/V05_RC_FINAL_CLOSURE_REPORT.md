# v0.5-RC final closure report

Directive: [V05_RC_FINAL_CLOSURE_DIRECTIVE.md](V05_RC_FINAL_CLOSURE_DIRECTIVE.md), including its
GitHub Actions First amendment to §9. Date: 2026-12-09; updated 2026-12-10 under the
[final acceptance and closure authorization](V05_RC_FINAL_ACCEPTANCE_DIRECTIVE.md) (§12).

## 1. PR #44 and #45 integration

| PR | Reviewed head | Checks on that head | Merged as |
|---|---|---|---|
| #44 (ADR-0037, REG-047) | `10fda1b` | ci 48292262107 / 48292214031, documentation 48292262103, benchmarks 48292261852: all passed | `08c6d36` |
| #45 (final integration report) | `c325a96` (synchronized from `b1ee234` by merge commit) | ci 48303153127, documentation 48303153038: passed (benchmarks label-gated, not run) | `72621d8` |

- Both merges used `--match-head-commit`. Nothing was force-pushed, and branch protection was
  not bypassed.
- The #45 synchronization conflicted only in IMPLEMENTATION_STATUS; both entries were kept.
- The #45 report, README, KNOWN_LIMITATIONS and traceability were updated to show #44 merged.
  The historical text is kept, with post-report notes.

Post-merge `main`:

- `08c6d36`: ci 48302806426 and documentation 48302806481 passed.
- `72621d8`: ci 48304927905 and documentation 48304927925 passed.

## 2. Completion-policy defect: root cause

`ResearchEngine._status` had two paths to COMPLETE:

- **With required facts:** every fact must be resolved by a selected passage.
- **Without required facts:** COMPLETE once the number of independent full-text sources reached
  the profile target (4 in `standard`). Nothing checked that a counted source addressed the
  objective.

Calibration case `e850-nonr-015`, "Pick a random number between one and ten", was COMPLETE on
four API-limit pages that share only the word "number" with it.

## 3. Correction (merged as `3b68b1b`)

[PR #46](https://github.com/dlroqa/Super/pull/46), REG-049,
[ADR-0038](../decisions/ADR-0038-source-count-completion.md):

- **Rule:** without required facts, a full-text source counts toward the target only if its
  selected passages, title and host contain at least half of the objective's distinct index
  terms. These are the stemmed terms adaptive sizing already uses.
- **Otherwise:** the status is PARTIAL, with a limitation, and the evidence is unchanged.
- **Unchanged:** the contract, statuses, fact coverage, ranking, extraction, sizing,
  dependencies and defaults. Nothing is case-specific, and no label was changed.

**Frozen implementation head:** `2892502`. The later commit `55d0d30` changes docs only.

**Status: merged.** The owner authorized the merge and accepted REG-049 with its lexical
relevance limitations (final acceptance directive). It was merged at its reviewed head `55d0d30`
as `main` `3b68b1b` (§12).

## 4. Regression and aggregate validation results

**Tests:** 17 targeted tests in `tests/regression/test_source_count_completion_reg049.py`, covering
§6 items 1–9.

- Before the engine change, 3 failed: the calibration case, many irrelevant sources, and the
  canonical/compact status.
- The 14 preservation tests passed both before and after.

**CI on `2892502`:**

- ci 48305011128 passed every job, including the Linux, macOS and Windows units, the integration
  and security jobs, MCP compliance, the container and the real-kernel delegated cgroup.
- [benchmarks 48305008831](https://github.com/dlroqa/Super/actions/runs/48305008831) passed all
  four jobs.

Comparison: before = PR #44 head, benchmarks 48292261852; after = `2892502`.

| eval850 | Before | After |
|---|---|---|
| VALID_PASS / VALID_TARGET_MISS (784 scored) | 771 / 13 | 772 / 12 |
| Incorrect COMPLETE | 2 | 1 |
| Fact recall / execution failures | 0.973 / 0 | 0.973 / 0 |
| Appropriate abstention | 115/116 | 116/116 |
| Contradiction retained / primary in packet | 1.0 / 0.994 | unchanged |
| Calibration: VALID_PASS / incorrect COMPLETE | 190 / 1 | 191 / 0 |
| **Validation, single aggregate comparison** | 581 / 8, 1 incorrect COMPLETE, recall 0.975 | unchanged |
| Validation status counts (COMPLETE / PARTIAL / BUDGET_EXHAUSTED / INSUFFICIENT_EVIDENCE) | 352 / 189 / 15 / 15 | identical |
| Packet bytes p50, canonical / compact | 3467 / 1860.5 | unchanged |

The validation comparison ran once, on the frozen head. The `run-benchmarks` label was removed
afterwards, and nothing was tuned on the result.

**Other benchmarks, all unchanged:**

- realworld_v1: recall 0.621 / 0.672, 0 incorrect COMPLETE;
- realworld_v2 (aggregate): recall 0.714, 2 incorrect COMPLETE per mode;
- discovery gates;
- fixture_v1 statuses.

**Citations:** grounding resolved in every case.

**Overhead:** CPU and latency medians did not change measurably (suite service CPU 105.3 s →
103.3 s, within noise).

The historical REG-046 baseline is preserved as recorded: 771 / 13, recall 0.973, 2 incorrect
COMPLETE, 0 execution failures.

## 5. Effects on exploratory research and incorrect incomplete outcomes

- Apart from `e850-nonr-015`, no case lost COMPLETE in:
  - calibration;
  - validation (aggregate status counts);
  - realworld v1 or v2;
  - fixture_v1.
- No increase in incomplete outcomes was measured.
- A synthetic exploratory objective with relevant sources stays COMPLETE.
- When relevant evidence is below the source target, the result is PARTIAL and the evidence is
  still delivered.
- **Limitation:** only 12 calibration cases lack required facts, 6 of them duplicate-query cases.
  The effect on exploratory research is therefore weakly measured.

## 6. Final integrated revision and CI

- At the time of the first version of this report, `main` was `72621d8` (PRs #21–#45); ci
  48304927905 and documentation 48304927925 passed.
- **Final integrated `main`:** see §12. It contains PR #46 (`3b68b1b`) and this report's PR
  (#47).

## 7. Requirement classifications (on `main`)

**Mandatory: 131.** Final, after the release run of §12:

| Classification | Requirements |
|---|---|
| VERIFIED | 127 (126, plus REQ-GOV-001 from the release run of §12) |
| CONDITIONALLY_SATISFIED | REQ-SEC-005 |
| IN_PROGRESS | REQ-BUD-004, REQ-GOV-008 |
| BLOCKED | REQ-GOV-007 (licence) |

REQ-TST-006 stays VERIFIED: the integrated evidence is benchmarks 48305008831 on the frozen
head that `main` contains.

**Optional: 8, unchanged.** REQ-EVD-007 is IN_PROGRESS; the other seven are NOT_STARTED.

REQ-BUD-007 stays VERIFIED; PR #46, now merged, adds its REG-049 evidence. Requirement wording is
unchanged.

## 8. Remaining limitations

**Evidence quality:**

- REG-049 is lexical:
  - neighbouring-subject pages that share most of the objective's words still count;
  - there is no intent classification, so a non-research objective whose words appear on
    several pages can still be COMPLETE.
- Incorrect COMPLETE cases not inspected (§7):
  - one in generated validation;
  - two in realworld_v2.
- REG-011 is unresolved.

**Resource control:**

- REQ-BUD-004 stays IN_PROGRESS. No universal hard resource guarantee is claimed.
- With ADR-0037, the whole-request CPU ledger stays within the allowance. The proposed 50 ms
  whole-request overshoot target was **not met** once supervision and IPC CPU are counted:
  about +290 ms locally and +99 ms in CI.
- REG-047 is corrected.
- REG-048, the intermittent start-up OOM attribution in ADR-0035, is open and deferred.

**Defaults are unchanged:**

- `process` parser isolation;
- `stage_workers: off`;
- delegated worker cgroups off.

## 9. Release validation

- `.github/workflows/release.yml` is still validation-only: `contents: read`, and no upload,
  tag, publish, login or secret.
- The agent's dispatch attempts, on 2026-12-09 and again on 2026-12-10, returned **HTTP 403**
  ("Resource not accessible by integration").
- **The owner then ran it:**
  [release 48540038921](https://github.com/dlroqa/Super/actions/runs/48540038921)
  - event `workflow_dispatch`, branch `main`, commit `3b68b1b97daf68baa1dcd4334561a426015b23e8`;
  - the `build-artifacts` job and every step passed: two independent builds, reproducibility,
    metadata, checksums, and a hash-locked clean install with smoke test;
  - nothing was uploaded, tagged or published.
- REQ-GOV-001 needs every listed workflow to have a recorded passing run. `release` was the
  only one missing, so it is now **VERIFIED**.

## 10. Confirmations

- **Inference:** zero paid inference requests. No Fireworks request and no Claude model-driven
  benchmark.
- **Fireworks ledger, unchanged:**
  - cumulative debit USD 0.143312600;
  - remaining operational allowance 0.656687400 (not treated as permission);
  - safety reserve 0.20;
  - ceiling 1.00.
- **Accounts:** no account, billing, quota, credential or paid-service change.
- **Not done:** no licence, tag, publication, image push or deployment.
- **Cgroups:** no delegation was enabled on the owner's infrastructure.
- **Merges:** #44, #45, #46 and this report's PR (#47), each authorized by the owner.
- **Validation discipline:**
  - no validation or realworld_v2 case was inspected individually;
  - no label was changed;
  - one aggregate validation comparison was run.
- **GitHub Actions First:** comprehensive verification ran in Actions. Locally, only these ran:
  - the targeted REG-049 tests;
  - the existing COMPLETE-asserting test files, as a preflight;
  - the 195-case calibration partition before and after, as the development diagnostic §7
    permits.

## 11. Engineering closure status

Implementation has **stopped** (closure §14, step 7). v0.5-RC is accepted as an **internal
engineering milestone**:

- at the final `main` that merges this report's PR (§12);
- for controlled, trusted deployments;
- with appropriate configuration and the documented limitations.

It is not public production readiness, not v1.0, and not a universal hard resource guarantee.

Both remaining owner decisions are resolved: PR #46 was merged and the release workflow ran
(§12). **v0.5-RC engineering development is formally closed.**

No further corrective phase, CPU or memory work, validation investigation, inference or v0.6
work will be started. Any future development needs a new explicit owner directive.

## 12. Final acceptance and integration (2026-12-10)

Under the [final acceptance and closure authorization](V05_RC_FINAL_ACCEPTANCE_DIRECTIVE.md),
saved verbatim. The owner's follow-up message recorded the release run and asked to reconcile
REQ-GOV-001.

**PR #46 (REG-049):**

- Reviewed head `55d0d30a14d11e7123c3b7c943bf0712a3180ecc` confirmed before the merge.
- On that head, ci 48308273532 and documentation 48308273073 passed. Benchmarks are label-gated
  and did not run on that head.
- On the frozen implementation head `2892502`, all four jobs of benchmarks 48305008831 passed.
- `2892502..55d0d30` changes documentation and traceability only.
- Merged with `--match-head-commit` as **`3b68b1b`**.
- On `3b68b1b`, ci 48539900414 (every job) and documentation 48539900476 passed.

**PR #47 (this report):**

- Reviewed head `ab76c2c` was synchronized with `3b68b1b` by a merge commit.
- The only conflict was in KNOWN_LIMITATIONS. It was resolved by keeping `main`'s REG-049 entry,
  marked as merged.
- It was then updated with this section. The PR #47 conversation records its head checks and the
  post-merge `main` checks.

**Release-evidence validity:**

- The release run validated `3b68b1b`.
- PR #47 changes only Markdown, `traceability.yaml`, the generated requirement tables, CLAUDE.md
  and AGENTS.md. It changes nothing under `src/`, `tests/`, `benchmarks/`, `scripts/`,
  `.github/`, `pyproject.toml`, `uv.lock` or the Dockerfile.
- No later executable change invalidates the release-validation evidence.

**Final accepted baseline:**

- **eval850 (784 scored):** 772 VALID_PASS, 12 VALID_TARGET_MISS, 1 incorrect COMPLETE (in
  validation, not inspected), fact recall 0.973, 0 execution failures.
- **Single frozen validation comparison:** preserved as recorded in §4; it was not repeated.
- **Unchanged:**
  - REG-048 and REG-011 stay deferred and unresolved;
  - the remaining incorrect COMPLETE outcomes were not investigated or tuned;
  - all opt-in configurations and defaults;
  - the eight optional classifications.

**Readiness register:** REQ-GOV-001 was removed from the outstanding register
(`v1_readiness.yaml`), and `V1_READINESS.md` was regenerated.

- The gate's mechanical "technical readiness" line now shows no open critical or verification
  item.
- REQ-BUD-004 and REQ-GOV-008 stay IN_PROGRESS as owner-decision items, and administrative
  readiness is BLOCKED.
- This is not a readiness, v1.0 or production designation.

**Requirements:** 127 VERIFIED, 1 CONDITIONALLY_SATISFIED (SEC-005), 2 IN_PROGRESS (BUD-004,
GOV-008), 1 BLOCKED (GOV-007): 131 mandatory.

**Engineering closure:**

- v0.5-RC is an internal engineering milestone for controlled, trusted deployments with the
  documented limitations.
- It is not public production readiness and not v1.0 certification.
- Development is closed. Any further development needs a new owner directive.

## 13. Controlled macOS retry and final merge (2026-12-10)

Under the [controlled macOS retry authorization](V05_RC_MACOS_RETRY_DIRECTIVE.md), saved
verbatim, the owner granted a one-time exception to the retry restrictions.

**Original failure, kept as evidence:**

- On PR #47 head `1af7d9951d7444e7ac79412b8f874c206a217214`, ci 48541489716 attempt 1 failed in
  `unit (macos-15, py3.13)`, [job 149134478102](https://github.com/dlroqa/Super/actions/runs/48541489716/job/149134478102).
- The job reported 1 failed and 852 passed.
- The failing test was
  `tests/security/test_hybrid_stages.py::test_cancellation_kills_reaps_and_releases_the_reservation[starting]`.
  Its assertion at line 176, `stage_pool.stats["cancelled"] == 1`, got 0.
- The earlier assertions in the same test passed: the CPU reservation was released
  (`cpu_reserved_ms == 0`) and no worker was left alive (`live_pids == []`).
- Every other job and documentation 48541489739 passed.

**Retry:**

- The owner started attempt 2 manually on the unchanged head.
- [Job 149146921657](https://github.com/dlroqa/Super/actions/runs/48541489716/job/149146921657)
  passed: 853 passed, 0 failed. All 15 ci jobs passed.
- There was no empty commit, no test change and no implementation change. The evidence is also
  posted on the PR #47 conversation.

**Disposition:** this is an intermittent failure of the cancellation statistics counter only. A
timing-sensitive cause is plausible but not conclusively established. It is recorded as deferred
technical debt in KNOWN_LIMITATIONS and was not investigated or changed.

**Merge and verification:**

- PR #47 was merged with `--match-head-commit 1af7d99` as **`748683d`**, the final `main`.
- On `748683d`, ci 48545549777 (all 15 jobs) and documentation 48545549806 passed.
- PR #47 changed documentation only, so release run 48540038921 on `3b68b1b` remains valid
  evidence for REQ-GOV-001.

**Final mandatory classifications (131), unchanged:**

| Classification | Count | Requirements |
| --- | --- | --- |
| VERIFIED | 127 | includes REQ-GOV-001 (release run 48540038921) |
| CONDITIONALLY_SATISFIED | 1 | REQ-SEC-005 |
| IN_PROGRESS | 2 | REQ-BUD-004, REQ-GOV-008 |
| BLOCKED | 1 | REQ-GOV-007 |

The eight optional classifications are unchanged.

**Readiness interpretation:** the generated technical-readiness READY result in V1_READINESS.md
is a mechanical register check. It is not v1.0 certification, not public production readiness
and not a release authorization.

**High-priority technical debt for the next separately authorized phase:**

- Completion-policy reliability, including the remaining incorrect COMPLETE outcomes:
  - 1 in eval850 validation;
  - 2 in realworld_v2.
- These cases are kept as they are; they were not inspected or tuned.
- The intermittent macOS cancellation-counter failure described above.

**Closure:** v0.5-RC engineering development is formally closed at `main` `748683d`. Any further
development needs a new owner directive.

## Post-report correction (2026-12-10, v0.6 Phase 6A)

§4 ("fixture_v1 statuses" unchanged) and §5 ("Apart from `e850-nonr-015`, no case lost COMPLETE
in … fixture_v1") are **incorrect**. The text above is kept as written.

- The CI artifacts of benchmarks 48292261852 (before REG-049) and 48305008831 (after) show two
  fixture_v1 research objectives without required facts moving from COMPLETE to PARTIAL:
  - `dup-queries` ("Quillon 4.2 memory");
  - `injection` ("Quillon 4.2 tips exclude folders").
- The same two objectives changed in the representation benchmark.
- Only their status and limitation changed; evidence and recall did not.
- The structural validity gate did not flag it.
- Found by the leaf-by-leaf comparison of
  [V06_BASELINE_REPORT.md](V06_BASELINE_REPORT.md) §6. It is input to v0.6 Phase 6D. The
  v0.5-RC baseline itself is unchanged and reproduces exactly.
