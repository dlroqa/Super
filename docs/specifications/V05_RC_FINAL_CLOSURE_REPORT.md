# v0.5-RC final closure report

Directive: [V05_RC_FINAL_CLOSURE_DIRECTIVE.md](V05_RC_FINAL_CLOSURE_DIRECTIVE.md), including its
GitHub Actions First amendment to §9. Date: 2026-12-09.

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

## 3. Correction (candidate, not merged)

[PR #46](https://github.com/dlroqa/Super/pull/46), REG-049,
[ADR-0038](https://github.com/dlroqa/Super/blob/fix/source-count-completion-reg049/docs/decisions/ADR-0038-source-count-completion.md):

- **Rule:** without required facts, a full-text source counts toward the target only if its
  selected passages, title and host contain at least half of the objective's distinct index
  terms. These are the stemmed terms adaptive sizing already uses.
- **Otherwise:** the status is PARTIAL, with a limitation, and the evidence is unchanged.
- **Unchanged:** the contract, statuses, fact coverage, ranking, extraction, sizing,
  dependencies and defaults. Nothing is case-specific, and no label was changed.

**Frozen implementation head:** `2892502`. The later commit `55d0d30` changes docs only.

**Status: open, awaiting explicit owner authorization to merge** (§10). It is not part of
`main`.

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

- **Integrated `main`:** `72621d8` (PRs #21–#45). ci 48304927905 and documentation
  48304927925 passed.
- **Candidates, not integrated:**
  - PR #46, the REG-049 correction;
  - this report's PR.

## 7. Requirement classifications (on `main`)

**Mandatory: 131.**

| Classification | Requirements |
|---|---|
| VERIFIED | 126 |
| CONDITIONALLY_SATISFIED | REQ-SEC-005 |
| IMPLEMENTED | REQ-GOV-001, pending release validation |
| IN_PROGRESS | REQ-BUD-004, REQ-GOV-008 |
| BLOCKED | REQ-GOV-007 (licence) |

**Optional: 8, unchanged.** REQ-EVD-007 is IN_PROGRESS; the other seven are NOT_STARTED.

REQ-BUD-007 stays VERIFIED; PR #46 adds its REG-049 evidence. Requirement wording is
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
- The dispatch attempt returned **HTTP 403** ("Resource not accessible by integration").

**Owner action:**

- commit: `main` `72621d8` (or the `main` commit current when it is run);
- workflow: <https://github.com/dlroqa/Super/actions/workflows/release.yml>;
- steps: Actions, **release**, **Run workflow**, branch `main`, no inputs.

REQ-GOV-001 stays IMPLEMENTED until that run passes and is recorded. This pending action does
not authorize further development.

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
- **Merges:** only #44 and #45 were merged. PR #46 and this report's PR are open.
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

- at `main` `72621d8`;
- for controlled, trusted deployments;
- with appropriate configuration and the documented limitations.

It is not public production readiness, not v1.0, and not a universal hard resource guarantee.

**Remaining owner decisions only:**

1. Merge authorization for PR #46. If given, it is merged at its reviewed head, `main` is
   verified, and the records are reconciled administratively.
2. The manual release-workflow run.

No further corrective phase, CPU or memory work, validation investigation, inference or v0.6
work will be started. Any future development needs a new explicit owner directive.
