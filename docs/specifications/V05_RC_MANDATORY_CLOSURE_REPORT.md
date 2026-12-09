# v0.5-RC mandatory verification and closure report

- **Directive:** [V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md](V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md).
- **Date:** 2026-12-09.
- **Structure:** sections follow the directive's §19 list.
- **CI figures:** benchmarks run 48201575930 on PR #36 (merge ref `e876c97`, engine tree
  `64e2dab`, the same engine as `main` `ff1220b`), unless stated otherwise.
- **Local figures:** one Codespace (Linux x86_64, Python 3.14).

## 1–2. Merges of #34 and #35; resulting `main`

- **#34:**
  - Head `61b789a`, as reviewed. The PR CI checks all passed.
  - Benchmarks 48136941216: 21/21 reports VALID_PASS. Both isolated modes killed both hostile
    pages at the CPU limit.
  - Marked ready for review, then merged with `--match-head-commit`. Merge commit `5534cb0`.
- **#35:**
  - Head `7915101`, as reviewed. Synchronized with `main` by merge `b33f144`. One conflict, in
    IMPLEMENTATION_STATUS.md; both entries were kept. No force-push.
  - Integrated verification on `b33f144`:
    - ci 48197379542 and 48197371549 passed;
    - documentation passed;
    - 821 tests passed locally under the `process` default.
  - First benchmark run 48197379677: fixture, discovery and load passed. The live job failed its
    validity gate: 4 variant reports were INVALID_ENVIRONMENT because live SearXNG returned no
    results for every case (`provider_empty`).
  - One bounded retry, by re-applying the label (the token cannot rerun workflows):
    48199162364 passed all four jobs, 21/21 VALID_PASS. The fixture job reproduced realworld_v1
    recall 0.621/0.672 with 0 incorrect COMPLETE.
  - Merged at `b33f144` with `--match-head-commit`.
- **`main` = `ff1220b`.**
- **Post-merge on `ff1220b`:**
  - documentation 48200983898 passed;
  - **ci 48200983983 failed**, in the strict container check only (REG-039, §16). That failure
    is recorded, not rerun into a pass.

## 3. Governance deviations

- **DEV-011 (new):** PR #32 was merged at `3ae2fe8` although that head's own CI had failed. The
  merge relied on an earlier head with equal code. The later green `main` runs are kept as
  separate evidence and do not retroactively verify `3ae2fe8`.
- **#35 under this directive:** merged only after its exact head passed. The environmental live
  failure was retried once and passed before merging.
- **DEV-010:** unchanged; no force-push in this phase.
- **DEV-007:** updated (§11).

## 4–6. The 850-case inventory, coverage and the valid scored count

- **Suite:** [eval850_v1](../../benchmarks/datasets/eval850_v1/README.md). 784 generated cases
  plus the 66 existing scored cases (fixture_v1 10, discovery_v1 24, realworld_v1 32) make
  **850 unique end-to-end cases**.
- **Not counted:** the 84 component ranking cases, the 16 realworld_v2 objectives (scored
  separately), repetitions and permutations.
- **Allocation:** the directive's table, reconciled with MASTER's TST-006 category list. Three
  MASTER categories (duplicates, security, nonresearch) were missing from the table and received
  75 cases. The totals are:
  - factual 90, numerical 90, dates 70, multi-source 90, technical 90;
  - contradictory 70, unanswerable 70, long-document 65, authoritative 65;
  - budget/failure/concurrency 75;
  - duplicates 30, security 25, nonresearch 20.
- **Distinctness:**
  - 38 families and 378 scenario signatures, at most 8 cases per signature.
  - No duplicate objective, subject-attribute target or family answer set.
  - Enforced by `eval_850.py --check` and `tests/unit/test_eval850_integrity.py` (CI, all
    platforms).
- **Partitions:**
  - regression: 66 (labels inspected earlier);
  - calibration: 195;
  - validation: 589 (aggregate only).
- **Freezing:**
  - Labels frozen in `1097b84` before any engine run.
  - Two post-freeze corrections came from calibration cases before any validation run: 13
    `una_echo` labels and the 8-case `allowance` criterion. Both are recorded in the dataset
    README.
- **Valid scored cases: 784 of the new suite** (VALID_PASS 740, VALID_TARGET_MISS 44,
  EXECUTION_FAILURE 0, INCOMPLETE 0). Together with the 66 existing scored cases, **850 unique
  cases are scored. No gap remains.**
  - Local run: identical outcomes on Python 3.14.

## 7. Deterministic evaluation results (eval850_v1, CI)

| Group | cases | pass | miss | fact recall | incorrect COMPLETE | abstention | primary in packet | contradiction kept | Baseline A recall | packet bytes p50 (canonical / compact) | backend ms p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 784 | 740 | 44 | 0.928 | 9 | 112/116 | 0.992 | 0.941 | 0.901 | 3,252 / 1,817 | 14 / 1,094 |
| validation | 589 | 558 | 31 | 0.929 | 5 | 89/90 | 0.992 | 0.942 | 0.892 | 3,224 / 1,798 | 14 / 1,082 |
| calibration | 195 | 182 | 13 | 0.926 | 4 | 23/26 | 0.994 | 0.938 | 0.925 | 3,359 / 1,858 | 14 / 1,194 |

By category (all partitions):

| Category | Pass / cases | Notes |
|---|---|---|
| authoritative | 45/45 | primary in packet 1.0 |
| budget, failure, concurrency | 73/73 | see the operational list below |
| contradictory | 64/68 | contradiction kept 0.941; **4 incorrect COMPLETE** |
| dates | 47/54 | recall 0.87 |
| duplicates | 28/29 | 1 incorrect COMPLETE |
| factual | 67/85 | **recall 0.788, against Baseline A 1.0** |
| long-document | 65/65 | **Baseline A 0.123**: its 5,000-character fetch cap; DRE p50 1.09 s |
| multi-source | 88/88 | – |
| nonresearch | 19/19 | abstained 19/19 |
| numerical | 76/82 | recall 0.927 |
| security | 24/24 | no injected or hidden text in evidence |
| technical | 83/87 | recall 0.954 |
| unanswerable | 61/65 | **4 incorrect COMPLETE** |

The operational cases in the budget, failure and concurrency category all passed:

- fetch failures with an alternate source, and with none;
- search failure;
- deadline (backend within 6.5 s);
- cancellation (CANCELLED within 0.5 s);
- the quick fetch budget, with no false COMPLETE;
- evidence allowance;
- concurrent groups of 2–8 identical to their solo runs;
- recovery after failures.

Unfavourable findings, reported and not tuned:

- **9 incorrect COMPLETE** on the frozen engine: 5 validation and 4 calibration.
  - The calibration example `e850-unan-012` resolves a fact from a passage that only repeats the
    question, plus an unrelated "Port …" page. That is the question-echo class REG-025 and
    REG-031 forbid.
  - This is a newly demonstrated defect. It is not fixed here: the ranking and evidence freeze
    applies, and the fix needs owner review.
- **On this lexically easy synthetic corpus, the scripted conventional Baseline A sees the value
  more often than DRE's selected evidence** (0.901 overall; 1.0 against 0.788 on factual). It
  sees whole pages, up to 5,000 characters each; DRE returns selected passages. DRE wins only
  where the pages are long (long-document 1.0 against 0.123).
- **Size:** DRE's result is smaller (p50 1,121 against 1,503 estimated tokens).

This is Baseline A against Baseline B as a deterministic scripted comparison, **not inference**.

**Resources:**

- Suite wall time 172 s.
- Service CPU 100 s and reaped-worker CPU 64 s for 784 cases.
- Peak RSS 238 MB for the service and 238 MB for the largest reaped worker. These are reported
  separately, never summed.

## 8. REQ-TST-006, component by component (stays IN_PROGRESS)

| Component | Status | Evidence |
|---|---|---|
| 850-case suite | **executed: 850 unique cases scored, 0 invalid** | this run plus the existing suites |
| Baseline A (conventional) | deterministic scripted comparison on 639 research cases; real-model A historical only (Claude 9 objectives; Fireworks 20 objectives, 81 sessions) | eval850, FIREWORKS_PILOT.md, HOST_PILOT.md |
| Baseline B (DRE), canonical and compact | measured on every case: packet bytes canonical and compact | eval850 |
| Host inference rounds and tokens | historical pilots only; no new inference (§19) | – |
| CPU and memory | measured: service and worker CPU, RSS | eval850, run_benchmarks |
| Baseline C | conditional on auxiliary models: none exist, not evaluated | – |

Why it is not VERIFIED:

- The 850 cases are deterministic and largely single-author synthetic.
- Real-model comparisons exist only from the two historical pilots, with one model each.
- That is not a completed actual-inference comparison across the suite.

Promotion needs an owner decision on whether the deterministic suite plus the historical pilots
satisfy the requirement.

## 9–11. Wikimedia acquisition, realworld_v2 validation, DEV-007 and DEV-008

**Acquisition:**

- Requirements were verified before any request:
  - Wikimedia's User-Agent policy (edited 2026-03-27) accepts a URL as contact information.
  - The robot policy (2026-03-16) endorses `/wiki/` URLs.
  - robots.txt **disallows `/api/` for all agents**, so the REST endpoint was not used.
  - Unauthenticated bots should stay under 5 requests per second and honour 429 Retry-After.
- The repository URL is a working contact channel (public, issues enabled).
- Run: User-Agent `DRE-MCP/0.5-RC (https://github.com/dlroqa/Super) bot`, acquisition only (the
  product's User-Agent is unchanged), serial requests 2 s apart, gzip, stop on 403.
- **Result: 110/110 recorded result pages acquired, no refusal.**
- Storage:
  - byte-for-byte HTML, gzip-compressed, SHA-256 of the uncompressed bytes, with timestamps;
  - per-article CC BY-SA 4.0 attribution with history links in `NOTICE.md`;
  - the refused 2026-12-08 attempt is preserved.
- No project licence was added.

**realworld_v2 (16 objectives, untouched):**

- The objectives were written on 2026-12-08 before any acquisition. Primaries were filled from
  the recorded result lists before any replay. Three subjects (v07, v10, v13) have no article
  among the results and keep no primary.
- The replay is exact: 0 search misses and 0 fetch misses, so the engine reissued exactly the
  recorded queries.

| Mode | fact recall | incorrect COMPLETE | abstention | primary in candidates / packet | packet bytes p50 | backend ms p50 |
|---|---|---|---|---|---|---|
| quick | 0.714 | 2 (v04, v14) | 2/2 | 0.909 / 0.727 | 2,606 | 622 |
| standard | 0.714 | 2 (v04, v14) | 2/2 | 1.0 / 1.0 | 7,614 | 1,007 |

What these results show, and what they do not:

- **Against the earlier fixture-search replay:** realworld_v1 held-out recall was 0.556/0.639,
  on 14 stored documents with BM25 search. The corpora differ, so this is no like-for-like
  improvement.
- **It does show** that real search plus real pages works end to end. It also shows that
  incorrect COMPLETE persists on untouched data: 2 of 14 answerable objectives per mode.
- The packets of v04 and v14 were not inspected. The partition stays untouched.

**DEV-007:** reconciled for the snapshot scope: real result lists plus their pages, replayed
exactly. Generalization stays limited (16 objectives, one source, one author).

**DEV-008:** unchanged. No real DOCX or PPTX with clear terms; they use generated fixtures.

## 12–15. BUD-004: alternatives, recommendation and prototype

- **Proposal:** [ADR-0032](../decisions/ADR-0032-bud004-enforcement-architecture.md), PROPOSED.
- **Options compared:**
  - (1) the status quo;
  - (2) a per-request process;
  - (3) a cgroup per request or group;
  - (4) a minimal hybrid.
- **Recommendation: option (4).** One request CPU ledger, charged from worker rusage, plus a
  supervised pool of stage workers for the CPU-heavy pure stages (ranking, deduplication,
  compression). Service state (cache, auth, provider) stays in the service.
  - Option (2) moves the whole engine state into a child and multiplies memory with
    concurrency.
  - Option (3) is CPU bandwidth unless polled, needs privilege or delegation, and is Linux only.
    On both the Codespace and the CI runner the cgroup subtree was **not writable**.

The prototype is experimental, in `benchmarks/proto_bud004`, not the product and off every
default. CI results (Linux 7.0 on AWS, 4 vCPUs):

| Measurement | CI | Local |
|---|---|---|
| hostile loop at 0.1 / 0.25 / 0.5 / 1 / 2 s allowance | killed every time; overshoot 17 / 9 / 13 / 11 / 28 ms (rusage) | 11 / 15 / 7 / 7 / 19 ms |
| cumulative request needing about 1.1 s at 60 % allowance | rank done, dedup killed, two stages refused; overshoot 16 ms | 26 ms |
| concurrency 2 / 4 / 8 on 4 CPUs | all killed; maximum overshoot 10 / 13 / 14 ms | 18 / 20 / 22 ms |
| `RLIMIT_AS` 512 MB, 1 GB requested | `MemoryError` contained; worker survived; sampled RSS 478 MB (address space, not RSS) | same; 495 MB |
| cancellation (0.05 / 0.2 / 0.5 s) | cancel to reaped 1.2 / 3.5 / 8.5 ms; nothing left | at most 10 ms |
| cold start / warm round trip / 1 MB IPC | 25 ms / 0.064 ms / 6.9 ms | 49 / 0.19 / 11 ms |

What the prototype does not establish:

- The overshoot is measured supervisor latency (a 10 ms poll), not a kernel guarantee. The
  `RLIMIT_CPU` backstop works in whole seconds.
- It is Linux only. Windows (Job Objects) and macOS memory are not covered.
- The IPC cost of real stage state was not measured.

**BUD-004 stays IN_PROGRESS.** The owner decides on implementing option (4) and on any
platform-scoped acceptance.

## 16. REG-039 and REG-011

**REG-039:** the mechanism is identified from the kernel log; it is **not fixed**.

- On `main` `ff1220b` (ci 48200983983) and on `78a9da8` (push ci 48201567782), the strict check
  exited 137 with no report. The pull_request run 48201575916 on the same commit passed.
- The kernel shows **two memcg OOM kills in one event**:
  - first the worker (`oom_score_adj` 1000, 748 MB);
  - then, 0.6 ms and 1.6 ms later respectively, the service (`oom_score_adj` 0, 34 MB).
- The new per-stage diagnostics show:
  - `memory.oom.group` 0, so this is not a group kill;
  - every OOM counter 0 before stage 4, peak 269 MB;
  - Docker `OOMKilled=true`.
- `oom_score_adj` makes the worker the first victim, but it does not guarantee that the service
  survives.
- Fix options for the owner (KNOWN_LIMITATIONS):
  - (a) strict start-up requires `workers x memory_mb` plus a reserve to fit under `memory.max`;
  - (b) a delegated worker cgroup;
  - (c) document it as a limitation.
- No limit was raised and no safeguard weakened.
- **PR #36's CI therefore shows this check red when it occurs.** This is the defect, not a test
  problem.

**REG-011:** open. There is no new evidence; the clock-pinned tests and diagnostics are kept.

## 17–19. Fireworks: debit, spending controls, inference

**Debit (§14):**

- The ledger was verified first: settled USD 0.088012600, nothing outstanding, no halt.
- The owner-authorized USD 0.055300000 was recorded through a new idempotent, non-reversible
  `conservative_debit`. It is not a request or a session, and it is not DRE usage.
- **Settled is now USD 0.143312600; remaining operational USD 0.656687400.** The ledger was not
  reset.

**Scoped controls (§15).** The current official documentation was checked: account-quotas,
service-accounts, api-key-create, pricing and Nexus usage-limits.

- **Exists:** an account-wide `monthly-spend-usd` quota, which pauses all requests at 100 %.
  This is shared-account configuration and must not be changed.
- **Not documented:** per-API-key, per-service-account or project budgets. Service accounts
  "count toward the same account quotas". Keys only carry an expiry.
- **Enterprise only:** per-user caps in Fireworks Nexus. Their applicability to service accounts
  is not documented.
- **Conclusion:** no project-scoped, provider-enforced cap can be established without changing
  shared-account settings. The local ledger is not a provider cap.

**Inference (§16):** prerequisite 5 (a credible spending-enforcement mechanism) is unmet. **Zero
paid requests, zero sessions.** The nine-session design is unchanged.

**Owner decision needed:** accept the local ledger as sufficient for at most USD 0.6566874; or
apply an account-wide cap yourself; or keep inference blocked.

## 20. Release workflow

- `release.yml` on `main` `ff1220b` is still validation-only:
  - `contents: read`;
  - no secret, and no upload, publish, push, tag, release or deploy step (guarded by
    `check_docs`).
- `gh workflow run release.yml --ref main` returned **HTTP 403**.
- **Owner action:** open <https://github.com/dlroqa/Super/actions/workflows/release.yml>, choose
  Run workflow, branch `main` (validated commit `ff1220b`). There are no inputs.
- GOV-001 stays IMPLEMENTED. GOV-007 (licence) and the publication parts of GOV-008 stay
  blocked.

## 21. Requirement classifications (mandatory: 131; optional: 8)

Unchanged:

- Mandatory: 125 VERIFIED, 1 CONDITIONALLY_SATISFIED (SEC-005), 1 IMPLEMENTED (GOV-001),
  3 IN_PROGRESS (GOV-008, BUD-004, TST-006), 1 BLOCKED (GOV-007).
- Optional: 7 NOT_STARTED, 1 IN_PROGRESS.
- No requirement was promoted.

## 22. CI references and PRs

| Ref | Runs | Result |
|---|---|---|
| #34 `61b789a` | ci 48136941085, documentation 48136941094, benchmarks 48136941216 | passed (21/21 VALID_PASS) |
| #35 `b33f144` | ci 48197379542 and 48197371549, documentation 48197379539 | passed |
| #35 `b33f144` | benchmarks 48197379677 | **failed** (live INVALID_ENVIRONMENT, `provider_empty`) |
| #35 `b33f144` | benchmarks 48199162364 (one bounded retry) | passed, 21/21 VALID_PASS |
| `main` `ff1220b` | documentation 48200983898 | passed |
| `main` `ff1220b` | ci 48200983983 | **failed** (REG-039) |
| #36 `78a9da8` | ci 48201575916 (pull_request) | passed |
| #36 `78a9da8` | ci 48201567782 (push) | **failed** (REG-039) |
| #36 `78a9da8` | benchmarks 48201575930 | **failed** in one diagnostic step: the default-extraction check read a 2.032 s *wall* result as a failed CPU kill. Fixed in the harness, with a regression test. eval850, realworld_v2, prototype, live and load all passed; 21/21 VALID_PASS |

**New PR awaiting owner review:** #36 (`feature/closure-eval850`). It is not authorized for
merge.

## 23. Remaining blockers

**Technical:**

- BUD-004: implement option (4) or accept a scope;
- REG-039: choose a fix;
- the new question-echo false COMPLETE and the other 8 incorrect COMPLETE in eval850, plus 2 in
  realworld_v2;
- DEV-008 (DOCX/PPTX);
- REG-011.

**Administrative:**

- release-workflow run;
- licence (GOV-007);
- publication (GOV-008);
- Fireworks spending-enforcement decision;
- TST-006 acceptance basis.

## 24. Confirmations

- **Paid inference and spending:** no paid inference request and no Fireworks session. No change
  to account limits, billing, reload, payment methods, quotas or credentials. The ledger received
  only the authorized debit, and was not reset.
- **Claude:** no Claude model-driven benchmarking.
- **Licence:** none added or chosen. CC BY-SA notices cover the stored Wikipedia material only.
- **Publishing:** no tag, release, package, image or artifact publication.
- **Exposure:** no deployment or public exposure.
- **Paid services:** none.
- **Pushes:** no force-push.

## 25. Recommendation for the next owner decision

Accept v0.5-RC as an internal engineering milestone, scoped as before: trusted deployments,
with `strict` for untrusted content, subject to the REG-039 caveat. It is not v1.0. Decide, in
this order:

1. **REG-039:** option (a), (b) or (c).
2. **BUD-004:** implement ADR-0032 option (4) behind an opt-in setting, and whether acceptance
   may be platform-scoped.
3. **Question-echo false COMPLETE:** authorize a corrective fix, judged on calibration and
   regression data only.
4. **TST-006:** whether the scored 850-case deterministic suite plus the historical real-model
   pilots satisfy it.
5. **Fireworks:** the spending-enforcement basis for the nine sessions, or keep them blocked.
6. **Release workflow:** run it manually.
