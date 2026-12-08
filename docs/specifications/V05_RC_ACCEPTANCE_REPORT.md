# v0.5-RC engineering acceptance report (V05-RC §40)

<!-- markdownlint-disable MD029 -- item numbers follow V05-RC §40 -->

Date: 2026-12-08. Directives:

- [V05_RC_ACCEPTANCE_DIRECTIVE.md](V05_RC_ACCEPTANCE_DIRECTIVE.md), primary;
- [FIREWORKS_BENCHMARK_DIRECTIVE.md](FIREWORKS_BENCHMARK_DIRECTIVE.md), supplement.

"Verified" always cites a GitHub Actions run. Unfavourable results are stated as they are. This
is an internal engineering milestone, **not a release**.

## 1–2. Reviewed head and benchmark evidence

1. **Reviewed v0.5 integrated head:** PR #31, `c181d97` (`feature/v05-security-review`). It was
   open, non-draft and mergeable at review.
2. **Benchmark reconciliation:**
   - The artifacts of benchmarks 47986724758 on `c181d97` were downloaded and inspected:
     - all 21 reports are VALID_PASS, every sample is valid and no target was missed;
     - fixture 10/10, baseline 36/36, no-sizing 36/36, discovery 384/384, documents 65/65,
       isolation 75/75, ranking 84/84, representation 10/10, telemetry 3/3;
     - the six live-benchmark reports and five live-discovery reports, 8/8 each;
     - load 11/11.
   - The earlier integrated run 47985756526 (`0064785`) stays recorded as a **failure**: 4 live
     reports were INVALID_ENVIRONMENT.
   - Workflow success was not taken as proof of every guarantee. The measurements themselves
     were not independently reproduced, except the ones re-measured in this phase (below).

## 3–8. Merge

3. **Dependency graph:** `main` ← #21; #21 ← #22 ← #23 ← {#28 ← #30, #29}; #21 ← #24 ← #25 ←
   #26 ← #27 ← #31. #31 merges #29 and #30 (`646fb80`) and contains every other head.
4. **Strategy.**
   - A local simulation of sequential numeric merging **conflicted at #24**, in the shared
     records (status, limitations, traceability, readiness). #31 already holds the reviewed
     resolution.
   - So #22–#31 were retargeted to `main`, and **#31 alone was merged**, with a merge commit and
     `--match-head-commit c181d97…`.
   - Base changes do not trigger workflows. Because `main` was an ancestor of `c181d97`, the
     merged tree is exactly the validated tree.
5. **Outcomes:**
   - **#31: directly merged.**
   - **#21–#30: incorporated through #31.** GitHub marked them merged automatically when their
     heads became reachable from `main`. They were not merged individually.
   - No PR was superseded or closed. No branch was deleted and no protection was bypassed.
     Protection settings are not readable with this token (403).
6. **Resulting `main`:** `18a6389`.
7. **Tree check:** `main^{tree}` equals `c181d97^{tree}`. No commit was duplicated.
8. **Post-merge CI on `18a6389`:** ci 48064210182 and documentation 48064209817 passed. This is
   the accepted v0.5 engineering baseline.

## 9–10. Mandatory requirements (131; denominator unchanged; 8 optional)

9. **Start** (recomputed from `traceability.yaml`; matches the v0.5 report): 126 VERIFIED,
   1 IMPLEMENTED (GOV-001), 2 IN_PROGRESS (GOV-008, TST-006), 1 NOT_STARTED (SEC-005),
   1 BLOCKED (GOV-007).
10. **Final:**

    | Class (V05-RC §41) | Count | Requirements |
    |---|---:|---|
    | Verified mandatory implementation | 125 | all others |
    | Verified conditional safeguard (CONDITIONALLY_SATISFIED; never VERIFIED) | 1 | REQ-SEC-005 |
    | Conditionally inapplicable functionality | — | browser rendering (absent; gated) |
    | Implemented, not verified | 1 | REQ-GOV-001 (the release workflow has never run: owner dispatch) |
    | In progress | 3 | REQ-BUD-004 (reopened), REQ-TST-006, REQ-GOV-008 |
    | Owner-blocked | 1 | REQ-GOV-007 (licence) |

    The VERIFIED count fell from 126 to 125 because REQ-BUD-004 was reopened for accuracy.

## 11–12. REQ-SEC-005

11. **Conditional treatment** ([ADR-0029](../decisions/ADR-0029-browser-admission-gate.md)).
    - The requirement is kept unchanged, with the condition "applies when browser rendering is
      implemented and enabled".
    - It carries the new governance status **CONDITIONALLY_SATISFIED**:
      - it needs a condition and recorded passing CI;
      - `--promote` can never make it VERIFIED;
      - it is reported separately in the readiness register.
12. **Verified gate:** `security.browser.rendering` is `disabled` by default. It can be enabled
    only with:
    - `strict` isolation;
    - a registered adapter declaring process isolation, a syscall sandbox and full network
      mediation;
    - a subrequest validator that refuses 14 probe destinations.

    No adapter exists, so enabling it fails at startup (exit 2). Budgets, environment
    variables, request fields and unvalidated settings cannot activate a browser, and static
    extraction is unaffected. 27 tests passed on Linux, macOS and Windows: ci 48071714518 on
    `492c7b0`. **This is not a browser sandbox; no browser exists.**

## 13–16. Resource control

The full analysis is in [ADR-0030](../decisions/ADR-0030-resource-control-acceptance-review.md).

13. **REQ-BUD-004** (spend plus CPU and memory limits; INV-006, hard budgets): **reopened,
    VERIFIED → IN_PROGRESS.**
    - Spend estimation and the cooperative CPU accounting are verified.
    - `strict` (Linux) meets CPU and memory limits for parsing.
    - The default `off` mode limits neither running CPU nor memory.
    - No profile has a hard whole-request CPU ceiling.
    - Closure needs an owner decision (item 35).
14. **Default extraction** (`benchmarks/eval_default_extraction.py`, CI benchmarks 48067896266
    and 48071714809):
    - `off`: a 2M-character page returned at 5.0 s, but the parse ran to 8.4 s and 5.9 s, with
      3.42 s and 0.89 s of CPU after return, and about 1.2 GB of peak service RSS.
    - `process` and `strict`: killed at 2.04–2.06 s, with 0 CPU after return and 66 MB of
      service RSS.
    - **REG-035 found and fixed:** timed-out `off`-mode threads gave back their slot and stacked
      without a cap. Now they hold the slot, so sustained hostile input starves instead.
    - Recommended: `process` for untrusted content, and `strict` for volume or multi-tenant
      use. The default change to `process` is **prepared as draft PR #34** for owner review and
      is not applied.
    - Its CI shows the cost: 5 tests assume `off`, and read-only containers need a tmpfs. That
      run also found REG-037, now fixed.
15. **Strict Linux:**
    - Kill overshoot on the CI runner: +40 to +56 ms over 2 s. Supervisor granularity is a
      20 ms poll plus the `/proc` tick; `RLIMIT_CPU` is 1 s granular.
    - Coverage: fail-closed start, memory containment (container OOM check), cancellation,
      bounded restarts, bounded output, clean shutdown.
    - **New test:** failed workers release every CPU reservation.
    - Supported only on Linux x86_64 and aarch64; refused elsewhere.
    - Limit scopes are kept distinct: per worker (`RLIMIT_AS`, `RLIMIT_CPU`), per document
      (supervisor and reservation), per request (cooperative `cpu_ms`), aggregate service
      (operator cgroup `memory.max`, memory only), wall clock (kill).
16. **Whole request:**
    - The in-process deep worst case is **7.5 s locally** on Python 3.14. `main` measures 7.6 s
      in the same environment, so there is no regression. It is under the 12 s test bound.
    - That is a measured bound, not a kernel guarantee.
    - Gap: no hard whole-request ceiling. Closing it needs supervised execution of ranking,
      coverage and compression, an architectural change that was documented and not started.

## 17–19. Coverage, determinism, start-up

17. **REG-031 remaining cases:**
    - **c04:** 3 incorrect COMPLETEs. The required fact is under-specified (it does not ask
      *who*), and the authors are in another sentence. The original case is **kept**.
    - **REG-036 fixed:** facts that ask who now need a name. The corrected case is tested.
      Effect on the discovery benchmark:
      - incorrect COMPLETE 3 → 3, recall and citations unchanged;
      - 16 held-out h09 COMPLETEs, previously resolved by a nameless passage, became truthful
        PARTIAL or BUDGET_EXHAUSTED.
    - **h02:** a lexical limitation (the page never says "API"). Not tuned, because it is
      held-out.
    - **Preferred outcome not fully met:** c04 remains, by label ambiguity.
18. **REG-011:**
    - Ruled out: completion order and hash randomization (3 objectives × 10 explicit orders × 8
      `PYTHONHASHSEED` values; one packet each).
    - Found, but too rare to explain the failure: clock-dependent freshness (5 packet changes in
      240 simulated hours).
    - Not excluded: a runner stall hitting a wall-clock bound.
    - The test now pins the clock and reports fields, elapsed time and limitations. **It stays
      open; it is not claimed fixed.**
19. **Worker start-up:**
    - Measured in one job: local median 551 ms (stdev 9 ms). Imports take 364 ms (trafilatura
      203, pypdf 122), the warm-up and handshake 172 ms, and strict adds about 1 ms. A warm
      round trip takes 2.2 ms.
    - **In one CI job** (benchmarks 48082471970): median 319.5 ms, stdev 1.3 ms. The earlier
      424–736 ms came from four different CI runs.
    - No defect was found. The cross-run spread (424–736 ms) is consistent with runner variance;
      within one job the variance is small. The overhead stays a documented limitation, with no
      optimization claimed.

## 20–24. Real-world corpus

20. **Acquisition:** 14 documents with verified reuse terms:
    - 7 IETF RFCs (TLP 5.0, verbatim);
    - 2 Python "What's New" pages (PSF v2);
    - 2 PEPs (CC0 or public domain);
    - 1 W3C Recommendation (W3C Document License);
    - EIA report PDF and data XLSX (U.S. government, public domain).

    32 independently written objectives: 12 calibration and 20 held-out, 3 unanswerable.
21. **Provenance:** [sources.json](../../benchmarks/datasets/realworld_v1/sources.json) holds
    the URL, publisher, title, retrieval date, reuse class, licence, terms reference,
    attribution, SHA-256, scope and modifications for every document, plus
    [NOTICE.md](../../benchmarks/datasets/realworld_v1/NOTICE.md).
    - Excluded: BLS (HTTP 403, not circumvented); MDN (trade dress); NIST SP 800-63B
      (authorship); RFC 7231 (older terms); real DOCX and PPTX (none with clear terms).
    - No project licence was added.
22. **Retrieval** (deterministic replay with fixture search, **not live search**;
    [REAL_WORLD_EVAL.md](../benchmarks/REAL_WORLD_EVAL.md)):
    - fact recall 0.379 (quick) and 0.431 (standard);
    - primary among candidates 1.0; in the packet 0.90 (quick) and 1.0 (standard);
    - **4 incorrect COMPLETEs per mode** (calibration), from value association and a CPU-killed
      PDF;
    - unanswerable questions abstained 3/3;
    - the 200k analysis cap truncates RFC 9110.
23. **Documents:**
    - EIA PDF: 58/58 pages, facts 3/3 with `#page=` attribution, but **5.7 s of CPU**, over the
      2 s default allowance.
    - EIA XLSX: 19/28 sheets (1M-character cap, disclosed); facts 2/2 with `#sheet=`
      attribution.
    - Table headers are lost. No OCR is used, and formulas are not evaluated.
24. **DEV-007 and DEV-008: partially reconciled; still open.**
    - Real documents are now in the corpus.
    - Real search-result snapshots are not (search is fixture BM25), and real DOCX and PPTX are
      not either.

## 25–27. Release workflow and GOV-001

25. **Inspection of `release.yml`:**
    - triggers: `v*` tags and `workflow_dispatch`;
    - `contents: read`, and `persist-credentials: false`;
    - one job, with SHA-pinned actions;
    - shell steps: two `git archive` builds, then `release_check.py` `verify` and `sbom`; the
      script has no network or publish code;
    - no reusable workflow, secret, upload, release, tag, publish, container push or
      deployment.

    Added:
    - a hash-locked clean install;
    - **enforced validation-only**: `check_docs.py` fails if the workflow gains any upload,
      publish, tag, push, login, secret or write permission (10 tests).
26. **Execution:** `gh workflow run release.yml --ref main` returned **HTTP 403**. It was not
    bypassed and no trigger was added. **Not executed.**
27. **REQ-GOV-001: IMPLEMENTED.** Owner action: Actions > release > Run workflow, branch `main`,
    no inputs. Then record the run.

## 28. REQ-TST-006, by component

| Component | State |
|---|---|
| Baseline B (DRE): CPU, memory, latency, size | measured and VERIFIED in CI (benchmarks) |
| Baseline A (conventional): simulated | measured in CI as a labelled simulation |
| Baseline A and B with real host inference (rounds, tokens) | **MEASURED locally, not in CI.** Claude Code v0.2 and v0.3 pilots, and the Fireworks GLM 5.3 Flash pilot (81 sessions, 2026-12-08). Paid inference in CI is prohibited, so CI verification of this component is impossible by policy |
| Baseline C (auxiliary models) | not started; depends on optional components deferred by the freeze; not built to force closure |
| 850-case suite | not implemented. MASTER calls it a "proposed suite … expand incrementally". About 600 deterministic cases exist across benchmarks, but not as the specified category suite, and they are not claimed as it |

It stays **IN_PROGRESS**. Two owner decisions are needed: whether Baseline C and the 850-case
suite are required for v1.0, and whether locally measured inference is acceptable evidence.

## 29–31. Security, regression and benchmark validity

29. **Security:** a dated addendum in
    [SECURITY_REVIEW_V05.md](../architecture/SECURITY_REVIEW_V05.md).
    - New: REG-035, the browser gate, and a JWKS trust-boundary test (token `jku`, `x5u` and
      `jwk` ignored; only the configured URI is fetched).
    - REG-034 is preserved, and malformed backend replies take the outage path.
    - Accepted residual risks: the `off` default (trusted input only); no whole-request CPU
      ceiling; single-process tenancy; static tokens; lexical COMPLETE.
    - **No independent penetration test.** It is outstanding before any public or multi-tenant
      exposure.
30. **Regression matrix** (CI jobs on the acceptance commits; item 32):

    | Area | Evidence |
    |---|---|
    | Core research, canonical and compact evidence, provenance, contradictions, coverage | `unit`, `integration`, `regression`; benchmarks fixture/baseline/representation/discovery |
    | MCP stdio and Streamable HTTP, REST, SDK, CLI | `mcp-compliance`, `host-interop`, `integration` |
    | Cache freshness and isolation, cancellation, shutdown | `unit`/`integration` (cache, REG-021, cancellation) |
    | HTML, PDF and Office extraction | `security` (isolation, fuzz), benchmarks `documents`, `realworld` |
    | Portable, process-isolated and strict operation | `unit` on Linux, macOS and Windows; `security`; `container` (strict, OOM); `default_extraction` |
    | Authentication, OAuth/OIDC, shared controls, audit retention, telemetry | `security`, `shared-limits` (Valkey), `unit` |
    | Resource exhaustion | `security`, REG-030/REG-035 tests, `default_extraction` |
    | Clean install, release mechanics | `build`, `release-mechanics` (the release workflow itself: not run) |
    | Fireworks harness spending controls (no inference) | `unit` (50 tests) |

31. **Benchmark validity:**
    - Integrated run 47985756526: failure (4 live reports INVALID_ENVIRONMENT). Kept.
    - 47986724758: 21/21 VALID_PASS.
    - PR #32: 48067896266 had 16 VALID_PASS and 5 INVALID_ENVIRONMENT (live-discovery,
      provider empty), recorded. 48071714809: 21/21 VALID_PASS.
    - The final run is in item 32.
    - Invalid runs never satisfied a gate. Retries were bounded: one push-triggered rerun.

## 32. GitHub Actions references (this phase)

- Pre-merge, PR #31 `c181d97`: ci 47986724727, documentation 47986724693, benchmarks
  47986724758.
- Post-merge, `main` `18a6389`: ci 48064210182, documentation 48064209817.
- PR #32:
  - `136f6da`: ci 48067883503 (bandit failure, fixed), documentation 48067883497
    (markdownlint, fixed), benchmarks 48067896266;
  - `492c7b0`: ci 48071714518 (14/14), documentation 48071714628, benchmarks 48071714809
    (21/21);
  - `e769f9f`: see [the final-commit section](#final-commit-ci).
- PR #33: ci 48073862198 (spending controls before any paid request), 48075897532 (model
  change), 48078799032 (A8).

## 33. Acceptance-phase PRs (all open, owner review; none merged by automation)

| PR | Branch | Content |
|---|---|---|
| #32 | `feature/rc-acceptance` | directives, SEC-005 gate, REG-035/036, BUD-004 review, REG-011, release-workflow guard, real-world corpus, start-up decomposition, records, this report |
| #33 | `feature/rc-fireworks-benchmark` (base #32) | Fireworks harness, ledger, run records, report |
| #34 (draft) | `feature/rc-proposal-default-process` (base #32) | **proposal only:** default isolation `process` |

## 34–35. Remaining defects, limitations and owner decisions

34. **Open defects and limitations:**
    - REG-037 (worker start failures failed requests) was found and **fixed** late in the phase.
    - REG-011 (unexplained).
    - Real-document incorrect COMPLETEs (value association).
    - c04 label ambiguity; h02 and h09 lexical stemming.
    - The analysis cap truncating long documents.
    - Real PDFs over the CPU allowance.
    - The `off` default and the missing whole-request CPU ceiling.
    - DEV-007 and DEV-008 partially open.
    - The release workflow not run.
    - Single-process tenancy; no independent security test.

    All are in KNOWN_LIMITATIONS and DEVIATIONS.
35. **Owner decisions:**
    1. Run `release.yml` on `main` (REQ-GOV-001).
    2. REQ-BUD-004: accept profile-scoped satisfaction (strict on Linux), merge draft PR #34, or
       keep it open.
    3. REQ-TST-006: whether Baseline C and the 850-case suite are required, and whether locally
       measured inference counts.
    4. Licence (REQ-GOV-007), then release authorization (REQ-GOV-008).
    5. Real search-result snapshot storage (DEV-007).
    6. An independent security test before any exposure.
    7. Merge #32 and #33, or not.

## 36–40. Confirmations

36. **Claude:** zero additional Claude model-driven benchmark sessions were run; the v0.4 pilot
    was not run. The Fireworks sessions were run only under the separate Fireworks
    authorization: 81 sessions, from the Codespace, never in CI.
37. **Paid API usage:** none beyond the authorized Fireworks pilot. The ledger settled USD
    0.088012600 (conservative), with 0 outstanding, against the USD 1.00 limit. No credits were
    bought and no billing setting was changed.
38. **No paid independent security services.**
39. **No project licence was selected.** Third-party notices cover the stored documents only.
40. **No publication, tag, release, package, image or deployment.**

## 41. Readiness by category

| Category | Conclusion |
|---|---|
| A. Functional | **Ready within scope.** All interfaces pass CI. Determinism holds on replay with a fixed clock; REG-011 is open and unexplained |
| B. Evidence quality | **Not ready on real documents.** Synthetic corpora pass. Real documents show low recall on long texts (analysis cap) and 4/32 incorrect COMPLETEs per mode from value association |
| C. Resource control | **Ready for `strict` on Linux only.** `process` is partial by platform. The `off` default is not resource-limited (REQ-BUD-004 open). No whole-request ceiling |
| D. Security | **Engineering controls verified; not externally validated.** Residual risks accepted with scope. No public or multi-tenant exposure |
| E. Operational | **Ready for controlled deployments** (as in v0.5): authentication, shared controls, audit, telemetry and clean install verified in CI. The release workflow itself has not run |
| F. Deterministic performance | **Met on fixtures** (VALID_PASS). Real-document CPU can exceed per-document and request budgets |
| G. Inference efficiency | **Measured, not favourable.** Fireworks GLM 5.3 Flash against a fair 8-round baseline: equal correctness (15/20), fewer calls, B −16 % and Bc −35 % input, but calculated cost +19.7 % and +1.3 %. Claude pilots showed the same direction. No saving is claimed |
| H. Administrative | **Blocked:** licence, release authorization, deployment |

## 42. Finite list of remaining actions before v1.0

1. The owner runs `release.yml` (closes GOV-001 if it passes).
2. The REQ-BUD-004 decision (item 35.2).
3. Entity–value association in coverage, to remove the real-document incorrect COMPLETEs. This
   is an architectural change to coverage. It needs owner scoping and is outside this feature
   freeze.
4. A decision on the analysis cap against long-document recall (raise the cap with strict
   supervision, or accept it).
5. The REQ-TST-006 scope decision (item 35.3).
6. Licence, then release authorization.
7. An independent penetration test before any exposure.

## 43. Recommendation

**Accept v0.5-RC as an internal engineering milestone**, scoped to trusted, controlled
deployments that use `strict` isolation on Linux for untrusted content. With that acceptance,
record two explicit open findings:

- REQ-BUD-004 has been reopened (the default mode is not resource-limited);
- evidence quality on real documents is weaker than the synthetic benchmarks showed.

**Not recommended:** a v1.0 designation, a public release or any public exposure. Five
mandatory requirements are open or conditional (GOV-001, GOV-007, GOV-008, BUD-004, TST-006),
real-document evidence quality needs work, and there has been no independent security test.

## Final-commit CI

On `e769f9f` (PR #32):

- **Benchmarks 48082471970: success; all 21 reports VALID_PASS.**
  - `realworld`: identical to the local run (recall 0.379 and 0.431, 4 incorrect COMPLETEs per
    mode), so the replay is deterministic across machines.
  - Worker start-up in one job: median **319.5 ms, stdev 1.3 ms**, first start 328.7 ms;
    imports 196.6 ms, strict +0.7 ms, warm round trip 1.5 ms.
  - Determinism: 8 hash seeds × 10 orders gave **one packet per objective**.
- **Documentation 48082472402: success.**
- **ci 48082472030: failure, in one job: `unit (windows-2025)`.** `test_realworld_dataset`
  caught Windows line-ending conversion of the stored text files: the hash check working as
  designed. Fixed with `.gitattributes` (`-text` for the corpus).
- **On `ac2b3e7`:** ci 48083748792 passed, which confirms the Windows fix; documentation
  48083748711 passed. Benchmarks 48083748701 failed: 4 live-benchmark reports were
  INVALID_ENVIRONMENT (provider empty), while the fixture job passed. It is recorded and not
  rerun.
- **REG-037**, found by CI on draft PR #34: worker start failures, such as a read-only container
  with no tmpfs, failed whole requests. Fixed, with a regression test, after `ac2b3e7`.
- **Final heads, all workflows passed:**
  - **PR #32 `0651148`:** ci 48086888645 (pull_request) and 48086881271 (push), documentation
    48086889042, **benchmarks 48086888982: all 21 reports VALID_PASS**, live included. The
    default-extraction diagnostic passed 20/20 checks, and the real-world results were identical
    again.
  - **PR #33 `b808395`:** ci 48087165411 and 48087148313, documentation 48087165605.
- **Draft PR #34:** ci 48082770556 failed. That is its measured compatibility cost (item 14), not
  a defect of #32.

**Development stops here (V05-RC §42).** What remains is the owner decisions in item 35 and the
finite actions in item 42.
