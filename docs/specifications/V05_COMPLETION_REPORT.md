# v0.5 completion report (V05 §41–§42)

<!-- markdownlint-disable MD029 -- item numbers follow V05 §42 -->

Date: 2026-12-08.

- **Integrated code:** `feature/v05-security-review` (PR #31), which merges both open PR stacks.
- **Status of the PRs:** all v0.5 PRs (#21–#31) are open for owner review. None was merged by
  automation.
- **Ground rule:** "Verified" always cites a GitHub Actions run. Unfavourable results are stated
  as they are.

## 1–5. Merge of the authorized v0.4 stack

1. **PR #17 discrepancy.** Benchmarks 47667560204 ran on `fcf10d6`, not on the reviewed head
   `160a897`, and concluded **failure**: 5 live-discovery reports were INVALID_ENVIRONMENT. Run
   47668605412 on `160a897` passed every job. The difference between the two commits is
   documentation only. The same pattern was found and recorded for PR #19 (47672317438 failed;
   replacements 47671878499 and 47678471423). The earlier statement that "every PR was fully
   valid" was inaccurate, and the record now says so (IMPLEMENTATION_STATUS, 2026-12-07).
2. **PR #13 CI.** ci 47661048883 / 47661044485 and documentation 47661048697 / 47661044489
   passed.
3. **Sequential merges.** #13 `cc5d970`, #14 `3078c00`, #15 `39feae1`, #16 `40c0c60`, #17
   `5558286`, #18 `a178e6a`, #19 `a427bc9`, #20 `517e2db`. All were merge commits made with
   `--match-head-commit`. After each merge the main tree equalled the validated PR head's tree.
4. **Resulting main:** `517e2db`.
5. **Post-merge:** ci 47910138424 and documentation 47910138364 passed.

## 6–9. Requirements

6. **Outstanding mandatory requirements at the start (11):** REQ-GOV-001, GOV-003, GOV-007,
   GOV-008, GOV-011, IF-010, BUD-004, SEC-005, SEC-009, SEC-012, TST-006.
7. **Closed during the phase (6), each on recorded CI:**

   | Requirement | PR | CI run(s) |
   |---|---|---|
   | REQ-GOV-003, REQ-GOV-011 | #21 | ci 47911915448 |
   | REQ-BUD-004 | #23 | ci 47948712543, benchmarks 47948712501 |
   | REQ-IF-010 | #24 | ci 47920701806 |
   | REQ-SEC-009 | #25 | ci 47944302846 |
   | REQ-SEC-012 | #27 | ci 47949402335 |

8. **Remaining (5), none critical:**

   | Requirement | Status | Blocker |
   |---|---|---|
   | REQ-GOV-001 | IMPLEMENTED | The release workflow has never run. This token cannot `workflow_dispatch` (403), and a run needs owner authorization |
   | REQ-GOV-007 | BLOCKED | License selection (owner) |
   | REQ-GOV-008 | IN_PROGRESS | Mechanics are verified; publishing needs a license and release authorization (owner) |
   | REQ-SEC-005 | NOT_STARTED | Browser sandbox. Owner interpretation: conditional on enabling browser rendering, which does not exist |
   | REQ-TST-006 | IN_PROGRESS | Model-driven inference is suspended (V05 §8) |

9. **New optional requirements:** none. There were 8 optional requirements at the start and
   there are 8 now.

## 10–12. Retrieval and coverage

10. **Real-world retrieval evaluation.** The methodology is in
    [REAL_WORLD_SNAPSHOTS.md](../benchmarks/REAL_WORLD_SNAPSHOTS.md):
    - schema and reuse classes;
    - partitions and leakage control;
    - hash-checked replay, with drift classified as INVALID_ENVIRONMENT;
    - separate candidate-level and packet-level metrics.

    **The corpus is not acquired.** Which third-party sources may be stored in this public
    repository is an owner decision.
11. **Quick-mode authoritative discovery (REG-033, PR #30).**
    - Investigation on the discovery corpus: fetch-slot allocation is not the bottleneck. Every
      primary that became a candidate was fetched.
    - Defect: an off-subject `/docs/` page counted as "an authoritative candidate in sight", so
      the discovery slot was not held and that page took it.
    - Fix: a document cue counts only on a page that names the subject.
    - Held-out quick primary inclusion for S3 and S1+S3 went from **+0 to +9.1 pp**, with the same
      budgets and no other case changed. Benchmarks 47984230727: all 21 reports VALID_PASS.
    - Still below the 15 pp gate. Discovery stays off by default, and no public hint field was
      added.
12. **Incorrect COMPLETE (REG-031, PR #28).** Over the 384 discovery cases it fell from **69 to
    3**. Recall, answerability, primary inclusion, contradictions and citations are unchanged.
    The confirming run is benchmarks 47981995697: discovery VALID_PASS and identical per case,
    but that workflow concluded failure because its live reports were INVALID_ENVIRONMENT. The
    #30 run (47984230727), which includes REG-031, passed every job.
    - The remaining 3 cases (c04) have an under-specified required fact.
    - 16 h02 COMPLETEs became BUDGET_EXHAUSTED. They had been resolved only through a question
      echo. This is a lexical-coverage limitation.

## 13–19. Resource control and parser security

13. **Strict Linux architecture (ADR-0026).** Strict mode requires all of these, or refuses to
    start (exit 2):
    - a CPU supervisor (20 ms poll) plus `RLIMIT_CPU`;
    - atomic per-document CPU reservations;
    - an operator-provided cgroup v2 `memory.max`, with workers chosen first by the OOM killer
      (`oom_score_adj` 1000);
    - the seccomp sandbox.
14. **CPU enforcement and measured overshoot.**
    - Workers: a supervisor kill within about one poll (10 ms locally; bound 150 ms). The hard
      kill came at 1020 ms wall for a 1 s allowance (isolation benchmark).
    - In-process stages: bounded structurally (REG-030: 355 s → 4.6–4.9 s locally, 2.8 s on CI,
      deep worst case). This is a measurement, not a kernel guarantee.
    - Default `off` mode: the budget is cooperative. A 2M-character HTML page can cost about
      9.2 s of CPU (finding 3 of the security review).
15. **Memory enforcement.** `RLIMIT_AS` per worker. In strict, the cgroup v2 ceiling is required.
    The OOM killer kills a worker (`killed`), the service survives, and the pool serves the next
    request. This was checked in one container configuration only (768 MB, no swap; ci
    `container` job).
16. **Portable-mode platform limits.**
    - macOS: `RLIMIT_CPU` kills late on shared runners, and there is no memory limit and no
      syscall filter.
    - Windows: wall-clock kill and I/O caps only.
    - Linux architectures other than x86_64 and aarch64: no filter.
    - `strict` is refused everywhere except Linux.
17. **Sandbox mechanisms (ADR-0025).**
    - `no_new_privs` and a seccomp-BPF deny-list: sockets, exec/fork, file opens, path-based
      filesystem changes, and signals to other processes.
    - `RLIMIT_NOFILE` after warm-up, a sanitized environment and JSON-only IPC.
18. **Sandbox boundary tests.** `tests/security/test_parser_sandbox.py` checks that each of
    these is denied:
    - reads of home secrets and of repository files;
    - socket creation;
    - child processes and signals, even as root;
    - path-based filesystem changes.

    It also checks that strict discards a worker missing a protection. The tests ran on Ubuntu
    with Python 3.11–3.13 in every ci run, and are skipped on macOS and Windows as documented.
19. **Fuzz and malformed documents (REG-032, PR #29).**
    - About 3,000 seeded cases per CI run across HTML, PDF and OOXML, plus isolated workers.
    - Three OOXML exceptions escaped as raw errors and are fixed.
    - Format matrix and threat coverage: [DOCUMENT_FORMATS.md](../architecture/DOCUMENT_FORMATS.md).
    - ci 47983169738 passed on Linux, macOS and Windows.

## 20–26. Access, shared controls and operations

20. **OAuth/OIDC (ADR-0027, PR #24).** A resource server only:
    - exact issuers, asymmetric algorithms tied to key type, and required `exp`/`aud`/`sub`;
    - bounded HTTPS JWKS with rate-limited rotation;
    - RFC 9728 metadata.

    Tested with local signing keys only (ci 47920701806). No real identity provider was
    exercised, and there is no introspection or revocation.
21. **Tenant authorization.**
    - Tenant IDs come from the credential (`oidc.<alias>.<hash(sub)>`), never from the request.
    - Static IDs cannot claim the OIDC namespace.
    - Per-tenant cache, archive, limits and audit (`test_oauth.py`, `test_access_control.py`).
    - One research scope; no RBAC.
22. **Shared controls (ADR-0028, PR #25).** Optional Valkey/Redis:
    - an atomic Lua admission script using server time;
    - leases with a TTL;
    - DRE's own bounded RESP client (hardened by REG-034);
    - TLS through `rediss://`.
23. **Multi-process verification.** In the `shared-limits` job, against a real Valkey service:
    - 4 processes consumed a quota of exactly 25;
    - REST instances shared one quota;
    - 3 instances and 8 clients with 120 held requests never exceeded the global cap of 4, and
      left 0 leases.

    CI: 47944302846, and 47985756518 on the integrated code.
24. **Outage behaviour.**
    - `fail_closed` (the default) denies with `retry_after` 5.
    - `local_fallback` applies bounded per-process limits.
    - Recovery is audited.
    - Since REG-034, malformed backend replies also take the outage path (`test_resp_protocol.py`).
25. **Audit and telemetry.**
    - Opt-in HMAC chain with bounded retention. Verification works after old files expire,
      starting from a chained segment record (PR #27, ci 47949402335).
    - Tail truncation needs an external anchor, and a local chain does not stop a privileged
      user from rewriting it.
    - Telemetry is low-cardinality, with OpenTelemetry optional and redaction on by default.
26. **Load and reliability.**
    - REST load test: 11/11 checks, 160 calls, 0 errors (benchmarks 47656700932, v0.3). The
      load-test report was VALID_PASS in every v0.5 benchmark run.
    - Multi-instance shared-limit load test as in item 23.
    - Bounded workloads, not capacity estimates.

## 27–30. Packaging, release, security and benchmarks

27. **Footprint (local, not CI).**
    - Core: 45 packages, 96 MB.
    - `[pdf]`: 46 packages, 101 MB.
    - Import takes about 0.55 s and peaks at 77 MB RSS.
    - A missing extra gives an explicit `unsupported_kind`. No language model or GPU is needed.
    - Auth, shared limits, strict mode and telemetry add no packages (README, Installation
      profiles).
28. **Release mechanics (PR #26).** The release-mechanics CI job (47944325172, and 47985756518
    on the integrated code) checks:
    - two `SOURCE_DATE_EPOCH` builds are byte-identical;
    - metadata matches pyproject, and no license is declared;
    - no forbidden paths are packaged;
    - a CycloneDX 1.5 SBOM, cross-checked with `uv export`;
    - SHA256SUMS and a hash-locked clean install.

    **Nothing is uploaded or published.**
29. **Security findings in v0.5.**

    | Finding | Description | Status |
    |---|---|---|
    | REG-030 | In-process CPU of 355 s | fixed |
    | CLI traceback on strict refusal | The CLI printed a traceback when strict mode was refused | fixed |
    | Sandbox gap | Path-based filesystem changes were not stopped by `RLIMIT_NOFILE` (ADR-0025) | fixed by seccomp |
    | REG-032 | OOXML exceptions escaped as raw errors | fixed |
    | REG-034 | The RESP reader trusted the backend | fixed |
    | CPU-heavy HTML in `off` mode | | accepted, documented |
    | JWKS fetch outside the SSRF policy | | accepted |

    Review: [SECURITY_REVIEW_V05.md](../architecture/SECURITY_REVIEW_V05.md). **No independent
    penetration test.**
30. **Benchmark validity.**
    - Every fixture report was VALID_PASS in every v0.5 run.
    - These workflow runs concluded **failure** only because live reports were
      INVALID_ENVIRONMENT: PR #28 47981995697 (provider returned no results), and the earlier
      PR #17 and PR #19 runs above.
    - All 21 reports were VALID_PASS in PR #23 47948712501 and PR #30 47984230727.
    - The integrated run 47985756526 concluded **failure**: 4 live-benchmark reports were
      INVALID_ENVIRONMENT (provider empty, 8/8 cases). All 17 other reports were VALID_PASS,
      and discovery is identical per case to #30.

## 31–34. Counts, runs, PRs and remaining issues

31. **Counts.**
    - 131 mandatory: **126 VERIFIED**, 1 IMPLEMENTED, 2 IN_PROGRESS, 1 NOT_STARTED, 1 BLOCKED.
      At the start: 120 VERIFIED.
    - 8 optional: 7 NOT_STARTED, 1 IN_PROGRESS.
32. **GitHub Actions references (v0.5).**
    - PR #21: ci 47911915448.
    - PR #23: ci 47948712543, benchmarks 47948712501.
    - PR #24: ci 47920701806.
    - PR #25: ci 47944302846.
    - PR #26: ci 47944325172.
    - PR #27: ci 47949402335.
    - PR #28: ci 47981993226, benchmarks 47981995697.
    - PR #29: ci 47983169738.
    - PR #30: ci 47984227834, benchmarks 47984230727.
    - Integrated (PR #31, `0064785`): ci 47985756518 and 47985747613 (all 14 jobs passed),
      documentation 47985756516, benchmarks 47985756526 (failure, from live
      INVALID_ENVIRONMENT only).
33. **Branches and PRs (all open, owner review):**

    | PR | Branch | Subject |
    |---|---|---|
    | #21 | `feature/v05-requirement-closure` | records, readiness gate |
    | #22 | `feature/v05-parser-sandbox` | parser sandbox |
    | #23 | `feature/v05-strict-linux-isolation` | strict Linux profile |
    | #24 | `feature/v05-auth-oidc` | OAuth/OIDC |
    | #25 | `feature/v05-shared-controls` | shared limits |
    | #26 | `feature/v05-release-mechanics` | release mechanics |
    | #27 | `feature/v05-audit-retention` | audit retention |
    | #28 | `feature/v05-complete-classification` | REG-031 |
    | #29 | `feature/v05-parser-fuzz` | parser fuzzing, REG-032 |
    | #30 | `feature/v05-quick-authority` | REG-033 |
    | #31 | `feature/v05-security-review` | integrated security review, REG-034 |

34. **Remaining defects, deviations, limitations and blockers.**
    - The REG-011 flake (CI run 47943126450) is unexplained. The test now runs 12 seeds and
      reports differing paths.
    - Worker cold start varies across CI runs (423.6, 494.5, 663.5 and 736 ms) with no matching
      local difference. Runner variance is likely but not proven.
    - Coverage is lexical: h02 and c04 above.
    - CPU-heavy HTML in `off` mode.
    - Single-process tenancy.
    - Platform gaps (item 16).
    - Real-world corpus not acquired.
    - Inference measurements blocked.
    - Licence and release blocked.
    - All of these are recorded in KNOWN_LIMITATIONS. Deviations DEV-007 to DEV-009 (corpus,
      real-world documents, integrated PR) are in DEVIATIONS.

## 35–37. Confirmations

- **35.** **Zero** additional model-driven benchmark sessions were executed. No nested Claude Code
    inference sessions were run, and the prepared v0.4 inference pilot was not run.
- **36.** **No** paid API usage, paid services, credentials, purchases or subscriptions were added.
    The only new service container is the public, digest-pinned `valkey/valkey` image in CI.
- **37.** **No** license was selected. Nothing was published (packages, images, releases or tags) and
    nothing was deployed. No PR was merged by automation after #13–#20.

## 38. v1.0 readiness conclusions

| Category | Conclusion |
|---|---|
| A. Functional | **Ready on the evidence available.** The research tool, the MCP (stdio, Streamable HTTP), REST, the CLI and the SDK interfaces pass the compliance, host-interop and integration jobs. Retrieval quality is evaluated only on synthetic corpora and small live runs. |
| B. Security | **Implemented and verified as engineering controls; not externally validated.** The security profiles claimed in the records pass their tests in CI. No independent penetration test has been done, so this does not support public or multi-tenant exposure. |
| C. Resource control | **Ready for Linux strict; partial elsewhere.** Strict Linux enforces CPU and memory with kernel mechanisms and fails closed. In-process stages are bounded by measurement. The default `off` mode is cooperative. macOS and Windows are weaker by design. |
| D. Operational | **Ready for controlled deployments.** Authentication (static tokens and OIDC), shared controls, audit chain and retention, telemetry, caching, recovery, installation and clean installs are verified in CI. Capacity is not established beyond bounded single-runner tests. |
| E. Performance | **The deterministic targets that are measured are met.** Fixture benchmarks are VALID_PASS (latency, CPU, size and isolation overhead). There are no real-world performance claims. |
| F. Inference efficiency | **Not ready, and blocked.** Only the earlier local pilots exist. Further model-driven measurement is not authorized (REQ-TST-006). |
| G. Administrative | **Blocked.** No license (REQ-GOV-007), and release and publication are not authorized (REQ-GOV-001, REQ-GOV-008). |

Overall: **not v1.0-ready.** No critical technical requirement remains open in the register,
but categories F and G are blocked, REQ-SEC-005 needs an owner interpretation, and no
independent security test exists. The version stays pre-1.0.

## 39. Finite remaining actions for technical completion

1. Owner review and merge of PRs #21–#31, in stack order. #31 already contains the integration.
2. Owner decision on REQ-SEC-005: conditional on browser rendering, or required for v1.0.
3. Owner authorization of a non-publishing release-workflow run, or acceptance of the
   release-mechanics job as evidence (REQ-GOV-001).
4. Owner decision on billing, then authorization of the bounded inference pilot (REQ-TST-006).
5. Owner decision on real-world snapshot sources and retention. Then acquire and evaluate
   (V05 §11).
6. License selection (REQ-GOV-007), then release authorization (REQ-GOV-008).
7. Independent penetration test before any exposure beyond trusted networks.

## 40. Release-candidate recommendation

**Recommended: an engineering release-candidate milestone (v0.5-rc) for owner review**, scoped
to trusted, controlled deployments with Linux `strict` isolation where untrusted documents are
processed. The technical register has no open critical item, and the integrated code passes
every CI job.

**Not recommended:** a v1.0 designation, public exposure, or a published release. Those wait on
the owner decisions in item 39 and an independent security test.
