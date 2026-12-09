# v0.5-RC corrective acceptance report

Directive: [V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md](V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md).
Date: 2026-12-08. Sections follow the directive's §19 list. Local figures come from one machine
(Codespace, Linux x86_64, Python 3.14). CI figures name their runs.

## 1. Merges of #32–#33 and the resulting `main`

- **#32:**
  - Merged at its reviewed head `3ae2fe8` with `--match-head-commit`; merge commit `412c8b4`.
  - Its last PR CI had two failures on a docs-only commit whose code equals `0651148`, which
    passed every job:
    - the strict container check (REG-039, intermittent: 2 of about 58 runs; not reproduced in
      6 local runs);
    - the fixture benchmark's link-page CPU check (a fast runner parsed the page inside the
      allowance).
  - Both are recorded as findings and neither is counted as a pass (§3 below).
- **#33:**
  - Retargeted to `main`. Its stale title was corrected to name the 81-session pilot and the
    USD 0.0880126 ledger.
  - Synchronized by a merge commit, `b67474d`: no conflict, no force-push.
  - Verified on `b67474d`: ci 48090587440 and 48090569919, documentation 48090587145,
    benchmarks 48091167989 (fixture, live, discovery and load jobs).
  - Merged: **`main` = `1372e37`**.
- **Post-merge on `main`:** ci 48090523631 and documentation 48090523410 on `412c8b4`; ci
  48120091817 and documentation 48120091803 on `1372e37`. All passed.
- **Pre-merge inspection:**
  - The Fireworks key occurs nowhere in the history of #32–#33.
  - The base64 header in the corpus is RFC 9110's `hello:world` example.
  - The e-mail addresses are RFC author lines inside IETF documents, reproduced under the
    recorded Trust Legal Provisions.
  - `accounts/fireworks` is the public model path.
- **Force-push deviation:** preserved and formalized as DEV-010. No force-push was made in this
  phase.

## 2. PR #34: process isolation as the default

Synchronized with `main` by merge, kept open for owner review. Changes:

- `isolation.mode: process` is the default. `off` is the explicit trusted-input mode.
- **REG-038** (found while completing the change, fixed):
  - Under `process`, a spent request CPU budget did not stop queued extractions:
    `should_start` was asked before queueing for a worker. A 100 ms budget was charged 1,239 ms
    with nothing skipped. It is now asked once the worker slot is held: 316 ms charged, 6
    skipped.
  - Regression tests fail without the fix.
- **Tests:**
  - Tests that substitute the in-process parser select `off` explicitly, which keeps `off`'s
    coverage.
  - A process-mode counterpart was added for request CPU accounting.
  - PDF and Office are refused under explicit `off` and accepted under the default.
- **Read-only containers:**
  - `compose.yaml` and the CI smoke mount `/tmp` as `rw,noexec,nosuid,size=16m`.
  - The smoke also checks that without the tmpfs the request answers and discloses
    `start_failed` (REG-037), and that explicit `off` works read-only. All three cases pass
    locally in the built image.
- **Diagnostics:**
  - The strict container check logs its stages and the container exit code (REG-039).
  - The default-extraction benchmark reports a parse finishing inside the allowance as NOT
    EXERCISED, never as ok. Each isolated mode must still show a real CPU-limit kill.
- **Docs:** migration notes, a per-profile guarantee table (README), and an ADR-0030 addendum.
- **Local:** 806 tests passed, 18 skipped.
- **CI on `61b789a`:** every job passed (section 18), including:
  - unit tests on Linux, macOS and Windows;
  - the container smoke (three read-only cases);
  - the strict container check, with its new stage log (OOM outcome `killed`, exit code 0);
  - the full benchmark suite under the new default, where both isolated modes killed both
    hostile pages at the CPU limit.

## 3. Default isolation: migration and compatibility

- Two workers start on first use, at about 0.32–0.55 s each.
- Document cache keys include the mode, so caches start cold once.
- Read-only deployments need the bounded tmpfs. Without it, pages are skipped with a disclosure.
- `DRE_ISOLATION=off` restores the old behaviour. No option was removed.
- Windows gets wall-clock kills only. macOS and Windows have no memory limit.
- `process` is documented as **not** equivalent to `strict`.

## 4. REQ-BUD-004: guarantees and gaps (stays IN_PROGRESS)

| Control | `off` | `process` (default) | `strict` (Linux) |
|---|---|---|---|
| Per-document CPU | none (thread keeps running) | hard kill on Linux (supervisor) and macOS (`RLIMIT_CPU`); Windows wall clock | hard, reserved atomically |
| Per-worker memory | none | hard on Linux (`RLIMIT_AS`) | hard |
| Whole-request CPU | cooperative | cooperative; queued work refused once spent (REG-038); running work finishes within its allowance | as `process` |
| Service memory | none | none | requires a cgroup v2 ceiling; workers are the OOM killer's first choice |
| After cancel or return | the parse continues | worker killed, no CPU continues | same |

- The pathological HTML workload was reproduced (benchmarks run 48087878585, and #34's
  benchmark run). In `process`, a hostile page was stopped at 2.03 s with 0 CPU after return.
  Service RSS was 66 MB against 317 MB of worker RSS, and the two are reported separately,
  never compared as one.
- **Gaps:**
  - no hard whole-request CPU ceiling;
  - no memory limit on macOS or Windows;
  - service memory is enforced only by `strict`;
  - REG-039, the intermittent strict container failure, is unattributed.
- **Redesign needed for closure** (not undertaken under the freeze): run the in-process stages
  under an enforced limit (a supervised per-request worker or a per-request cgroup), plus a
  Windows job object and a macOS RSS supervisor.

## 5. Real-world per-objective failure attribution

`benchmarks/attribute_realworld.py` (now also a CI step) names, for each expected value, the
first stage that loses it. Per-objective matrices:
[before](../../benchmarks/reports/corrective/attribution_before/attribution.md),
[after](../../benchmarks/reports/corrective/attribution_after/attribution.md).

| Stage (31 values per mode) | before quick / std | after quick / std | Classification |
|---|---|---|---|
| recovered | 12 / 14 | 19 / 21 | – |
| evidence selection | 12 / 11 | 11 / 10 | legitimate packet budget and ranking; not changed |
| analysis truncation | 3 / 3 | 0 / 0 | engine defect, REG-042 |
| segmentation | 2 / 2 | 0 / 0 | engine defect, REG-040 |
| resource exhaustion | 1 / 1 | 0 / 0 | budget, plus a defect in what was kept (REG-043) |
| download (fetch budget, quick) | 1 / 0 | 1 / 0 | legitimate budget |
| association (incorrect COMPLETE) | 4 / 4 | 0 / 0 | engine defects, REG-041 and REG-044 |

No miss was attributed to an ambiguous label in `realworld_v1`. The established ambiguous case
is `discovery_v1` c04, which is retained unchanged.

## 6. Recall and false COMPLETE, before and after

True `main` (`1372e37`) against the corrective branch, same machine and evaluator
([records](../../benchmarks/reports/corrective/)):

| | before | after |
|---|---:|---:|
| realworld_v1 recall, quick / standard | 0.379 / 0.431 | **0.621 / 0.672** |
| held-out only, quick / standard | 0.444 / 0.528 | 0.556 / 0.639 |
| calibration only | 0.273 / 0.273 | 0.727 / 0.727 |
| incorrect COMPLETE per mode | 4 (q17, q24, q25, q27) | **0** |
| appropriate abstention | 3/3 | 3/3 |
| primary in packet, quick / standard | 0.931 / 1.0 | 0.966 / 1.0 |
| citations resolve | yes | yes |
| discovery_v1, 384 runs | – | every case identical; 3 incorrect COMPLETE, all c04 (ambiguous, retained) |

- The +15-point target was met on the whole set (+24.2 and +24.1 points), but **not on the
  held-out partition** (+11.1 points each).
- The held-out labels were printed during attribution. No correction was chosen from them, but
  the partition is no longer untouched. q28, inspected once REG-043 exposed it, is a declared
  regression case.
- **Zero known reproducible, unambiguous false COMPLETEs** in `realworld_v1` and
  `discovery_v1`. The only residual case is c04, the documented ambiguous label.
- A first "before" run was wrong and was discarded. Isolated workers start with `python -I`, so
  a git-worktree checkout of `main` still used this branch's worker. It was rerun with `main`
  checked out.

## 7. Long-document and PDF processing

- **REG-042:**
  - The 200,000-character cap is unchanged.
  - Half of it is the document's start; half goes to passages containing the request's rarest
    terms (at most 32 terms).
  - Order, hashes and locators are preserved, and the document is still disclosed as partial.
  - RFC 9110's 413, 418 and 422 definitions (offsets of about 360,000) are now analysed.
- **REG-043 (the 58-page EIA PDF, about 5.5 s of CPU against a 2 s allowance):**
  - The worker returns the pages read by 75 % of the allowance (about 31 of 58 locally), marked
    truncated and disclosed. Before, it was killed with nothing.
  - The hard kill, the allowance, the request budget, the deadline and the strict profile are
    unchanged.
  - Trade-off: the page reached depends on CPU speed.
- `cpu_s_per_document` and the research query and fetch budgets are unchanged.

## 8. CPU, memory and latency

| | before | after |
|---|---:|---:|
| REG-030 worst-case in-process CPU (bound 12 s) | 7.2 s | 7.8 s |
| realworld standard backend p50 | 1,712 ms | 1,999 ms |
| realworld standard CPU p50 | 1,990 ms | 2,427 ms |
| packet bytes p50, quick / standard | 2,432 / 4,241 | 2,423 / 4,304 |
| fixture benchmark statuses | – | identical; result tokens within ±3 |

Most of the CPU and latency increase comes from the PDF now being read, and charged, rather than
killed.

## 9–10. Snapshot acquisition, DEV-007 and DEV-008

- **`realworld_v2`:**
  - 16 objectives were written and committed (`7f86161`) before any acquisition or engine run.
  - 33 live search result lists were recorded (150 English-Wikipedia results, CC BY-SA 4.0, with
    timestamps; NOTICE.md), with a record/replay harness. These are actual search results, not
    simulated search.
- **Blocked:**
  - All 106 page fetches were refused by Wikimedia's robot policy (HTTP 403). The policy asks
    for a User-Agent with contact information, which needs the owner's approval. It was not
    circumvented.
  - No page-level replay is scored, so the untouched validation partition is unrealized.
- **DEV-007:** partially reconciled. Real documents yes; real search result lists yes; their
  pages no. Owner action required.
- **DEV-008:** unchanged in scope. PDF and XLSX are real; DOCX and PPTX use generated fixtures.
  REG-043 improves the real PDF.

## 11–12. REQ-TST-006 and the 850-case evaluation

- **Owner interpretation:** recorded in traceability next to the unchanged requirement text.
  Baselines A and B are mandatory, Baseline C is conditional, the 850 cases are mandatory, and
  CPU and memory are mandatory.
- **Discrepancy:** MASTER calls the 850-case suite "proposed … expand incrementally". It is
  documented, not rewritten.
- **Baseline C:** not implemented and not evaluated. No auxiliary model exists.
- **Inventory** (`benchmarks/inventory_cases.py`, a CI step):
  - 66 unique end-to-end scored cases: fixture_v1 10, discovery_v1 24, realworld_v1 32.
  - 84 component ranking cases, counted separately.
  - realworld_v2: 16 written, not scored.
  - Not counted as cases: discovery's 384 condition × mode runs, repetitions, tests, parity
    documents and load calls.
  - No end-to-end concurrency case exists.
  - **Gap: 784 cases.** TST-006 stays IN_PROGRESS.
- Model-driven evaluation is identified separately: the Fireworks pilot used 20 objectives and
  the host pilot 9, both drawn from the sets above.

## 13–16. Fireworks: billing, sessions, spending

- **Reconciliation** (read-only billing API, no inference):
  - The ledger matches the provider exactly for the 247 GLM 5.3 Flash requests: 321,208 prompt
    tokens, 186,268 cached, 73,613 completion, USD 0.06263554.
  - The ledger's conservative settlement, USD 0.0880126, overstates spend by USD 0.02537706.
  - The `gpt-oss-120b` 404 request has no billing line.
- **Unattributed account usage** not in the ledger:
  - Inkling 2 Mini on 2026-12-08 (USD 0.00288611);
  - GLM on 2026-11-24 (USD 0.00192245);
  - GLM Flex and Inkling on 2026-12-04 to 12-07 (USD 0.05048922).

  The billing API does not attribute it to a key. **Owner action:** confirm it is outside this
  project, or decide how it counts.
- **Provider-enforced cap:** the `monthly-spend-usd` quota is 9,999,999 USD, so there is in
  effect none. **Owner action:** set one (for example `firectl quota update monthly-spend-usd
  --value 1`).
- **§14 claims corrected:** the input reservation is a checked conservative bound (it held on
  all 248 responses, at most 0.26 × the bound), not a guarantee.
  - GLM's tokenizer, provider-added context, reasoning-token inclusion in `max_tokens` and
    failed-request billing are undocumented.
- **Sessions executed under this directive: 0.** Paid requests: 0.
  - The nine-session design was fixed in advance (q03, q27, q24; A, Bc-old, Bc-new) and not
    executed.
  - Blocked by the two owner actions, by the unreviewed corrections (PR #35), and by a harness
    change needed for `realworld_v1` that has not been CI-verified.
- **Cumulative:**
  - settled USD 0.0880126 (ledger), USD 0.06263554 provider-billed for the harness;
  - outstanding reservations USD 0;
  - operational remainder USD 0.7119874;
  - the USD 1.00 ceiling is unchanged, and the ledger was not reset.
- **Paired inference results:** none were obtained.

## 17. Release workflow

- `release.yml` was re-verified as validation-only:
  - permission `contents: read`, and no secret;
  - no upload, publish, push, tag, release or deploy step, guarded by `check_docs`
    `release_workflow_errors`.
- Triggers: tag push (nobody is authorized to create tags) and manual dispatch.
- `gh workflow run release.yml --ref main` returned **HTTP 403** again.
- **Owner action:** GitHub > Actions > release > Run workflow, branch `main` (validated commit
  `1372e37`), no inputs.
- GOV-001 stays IMPLEMENTED. GOV-007 and the publishing parts of GOV-008 stay blocked.

## 18. CI references

| Ref | Runs | Result |
|---|---|---|
| #32 `3ae2fe8` (PR CI) | ci 48087878557, benchmarks 48087878585 | failed (REG-039; link-page CPU check, §1) |
| #32 `0651148` | ci 48086888645, benchmarks 48086888982 | passed |
| #33 `b67474d` | ci 48090587440 / 48090569919, documentation 48090587145, benchmarks 48091167989 | passed |
| `main` `412c8b4`, `1372e37` | ci 48090523631, 48120091817; documentation 48090523410, 48120091803 | passed |
| #34 `61b789a` | ci 48136941085 / 48136924414, documentation 48136941094 / 48136924356, benchmarks 48136941216 | passed |
| #35 `dacc0b1` | ci 48138231067 / 48138212168, documentation 48138231055 / 48138212291 | passed |
| #35 `dacc0b1` | benchmarks 48138230947 | **failed** in one diagnostic step (see below); every other step passed |

- **#35's benchmark failure:**
  - The default-extraction diagnostic's link page parsed in 1.91 s, inside the 2 s allowance,
    so "stopped by the CPU limit" was not exercised. This is the same environmental failure as
    on #32.
  - Both pathological pages were killed at 2.05 s with 0 CPU after return.
  - The check's correction (NOT EXERCISED, plus a required real kill per mode) is in #34, which
    passed. It is not duplicated into #35, and the failure is not counted as a pass.
- **The same run reproduced the local figures exactly:**
  - realworld_v1 recall 0.621 / 0.672, with 0 incorrect COMPLETEs;
  - the attribution counts;
  - the 66 / 784 inventory.

## 19. Requirement classifications (mandatory: 131; optional: 8)

Unchanged by this phase. Mandatory: 125 VERIFIED, 1 CONDITIONALLY_SATISFIED (SEC-005),
1 IMPLEMENTED (GOV-001), 3 IN_PROGRESS (GOV-008, BUD-004, TST-006), 1 BLOCKED (GOV-007).

- No status was promoted.
- BUD-007's notes record REG-041 and REG-044. Its VERIFIED status rests on its earlier CI plus
  this PR's CI.

## 20. Remaining defects, deviations and blockers

- **Defects:**
  - REG-039 (intermittent strict container kill, unattributed);
  - REG-011 (unresolved; clock-pinned tests and diagnostics kept; no new evidence);
  - the evidence-selection losses (11/31, not treated as a defect).
- **Deviations:** DEV-005 (publishing), DEV-007 (search pages), DEV-008 (DOCX/PPTX), DEV-010
  (earlier force-pushes).
- **Blockers needing the owner:**
  - the Wikimedia User-Agent contact;
  - the release workflow run;
  - the unattributed Fireworks usage and the provider cap;
  - licence (GOV-007);
  - review of #34 and #35.

## 21. New corrective PRs awaiting review

- **#34:** default `process` isolation, REG-038, read-only containers.
- **#35:** REG-040–REG-044, attribution, snapshot harness and records, TST-006 inventory,
  Fireworks reconciliation, this report.

Neither is merged. The merge authorization covered #32–#33 only.

## 22. Recommendation

- Keep **v0.5-RC as an internal engineering milestone** for trusted deployments that use
  `strict` for untrusted content, as before.
- If the owner approves:
  - **#34** makes the default resource-bounded for parsing;
  - **#35** removes every known unambiguous false COMPLETE and raises real-world recall by about
    24 points on `realworld_v1` (11 points held-out).
- **Not ready to claim:**
  - REQ-BUD-004 (no whole-request CPU ceiling);
  - TST-006 (66 of 850 cases);
  - validated real-world generalization (no untouched partition);
  - any inference cost saving.
- **Not a v1.0 designation.**

## 23. Confirmations

- **Paid inference:** no paid inference request was made under this directive, and the ledger
  was not reset. Billing data was only read.
- **Claude:** no Claude model-driven benchmarking.
- **Licence:** none was added or chosen. The CC BY-SA notice covers stored Wikipedia snippets
  only.
- **Publishing:** no tag, release, package, image or artifact publication.
- **Exposure:** no deployment or public exposure. SearXNG ran locally on 127.0.0.1 and was
  removed.
- **Paid services:** none.
- **Pushes:** no force-push.
