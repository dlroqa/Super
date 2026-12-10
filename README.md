# DRE-MCP — Deterministic Research Engine

DRE-MCP is a provider-neutral, **deterministic web research coprocessor** for LLM hosts. The host model
decides *whether* to research and states the objective; DRE plans queries, searches, fetches, ranks,
deduplicates, compresses and returns a compact, source-grounded **evidence packet** with provenance,
coverage and explicit limitations — through **one MCP tool** (`dre_web_research`), REST, a Python SDK
and a CLI. No generative model runs inside the pipeline.

## Development status

**Pre-release (0.1.0.dev0). Nothing is released or published.**

- v0.1 MVP (Phases 0–4): merged into `main` on 2026-12-06 (PR #1, `e7cc54c`).
- v0.2 (adaptive sizing, primary-source signal, access-control fixes): merged on 2026-12-06
  (PRs #2–#5, `e977c54`). This is the v0.3 comparison baseline.
- v0.3 ([directive](docs/specifications/V03_DIRECTIVE.md)): benchmark validity, compact evidence,
  evaluation quality, cooperative CPU budget, load testing, telemetry and the v0.3 security review.
  Merged on 2026-12-06 (PRs #6–#12, `77d785b`). This is the v0.4 baseline.
- v0.4 ([directive](docs/specifications/V04_DIRECTIVE.md)): source-discovery experiments (the
  public source-hint gate was not met), process-isolated extraction, opt-in PDF and Office
  extraction, coverage fixes, ranking calibration (defaults retained) and the v0.4 security review.
  Merged on 2026-12-07 (PRs #13–#20, `517e2db`); post-merge CI
  [47910138424](https://github.com/dlroqa/Super/actions/runs/47910138424) passed. This is the v0.5
  baseline.
- v0.5 ([directive](docs/specifications/V05_DIRECTIVE.md)): engineering convergence toward v1.0
  technical readiness, with a feature freeze on nonessential functionality. In development on
  focused `feature/v05-*` branches. The outstanding mandatory requirements and the readiness verdict
  are in the [v1.0 readiness register](docs/specifications/V1_READINESS.md): administratively
  **blocked** (no license, no release, publication or deployment authorization). Since REQ-GOV-001
  was verified (2026-12-10), the gate's mechanical technical-readiness line shows no open
  *critical* or verification item. REQ-BUD-004 and REQ-GOV-008 stay IN_PROGRESS as owner-decision
  items. This is **not** a v1.0 or production-readiness designation.
- v0.5 merged on 2026-12-08 through the integrated PR #31 (`18a6389`; PRs #21–#30 were
  incorporated through it). The `main` tree is identical to the validated head `c181d97`.
  Post-merge [ci 48064210182](https://github.com/dlroqa/Super/actions/runs/48064210182) and
  [documentation 48064209817](https://github.com/dlroqa/Super/actions/runs/48064209817) passed.
  This is the accepted v0.5 engineering baseline.
- **v0.5-RC acceptance** ([directive](docs/specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md)):
  feature freeze. Only requirement closure, defect fixes and verification are in scope. Open
  acceptance PRs are listed in [IMPLEMENTATION_STATUS](docs/specifications/IMPLEMENTATION_STATUS.md).
  - REQ-BUD-004 was **reopened** (IN_PROGRESS): the old default `off` limits neither running CPU
    nor memory ([ADR-0030](docs/decisions/ADR-0030-resource-control-acceptance-review.md)). Draft
    PR #34 (owner-authorized, awaiting final review) makes `process` the default. That does
    **not** close REQ-BUD-004 (no whole-request CPU ceiling; no hard memory limit on macOS or
    Windows).
  - REQ-SEC-005 is handled as conditional on browser rendering, behind a fail-closed admission
    gate ([ADR-0029](docs/decisions/ADR-0029-browser-admission-gate.md)). DRE has **no browser**.
  - **Acceptance report:** [V05_RC_ACCEPTANCE_REPORT.md](docs/specifications/V05_RC_ACCEPTANCE_REPORT.md).
    It recommends accepting v0.5-RC as an internal engineering milestone, scoped to trusted
    deployments using `strict` for untrusted content. It is not a v1.0 designation.
    - Mandatory requirements: 125 VERIFIED, 1 CONDITIONALLY_SATISFIED, 1 IMPLEMENTED,
      3 IN_PROGRESS, 1 BLOCKED (131 in total).
    - Release workflow: never run, because the agent token cannot dispatch it. The owner must
      start it.
- **v0.5-RC corrective acceptance** ([directive](docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md)):
  PRs #32 and #33 merged (`main` = `1372e37`). PR #34 (default `process` isolation) and the
  corrective evidence PR wait for owner review.
  - Real-world evidence corrections REG-040–REG-044
    ([ADR-0031](docs/decisions/ADR-0031-real-world-evidence-corrections.md)): realworld_v1 recall
    0.379 → 0.621 (quick) and 0.431 → 0.672 (standard), incorrect COMPLETE 4 → 0 per mode.
    Reproduced in CI (benchmarks 48138230947).
  - **Corrective report:** [V05_RC_CORRECTIVE_ACCEPTANCE_REPORT.md](docs/specifications/V05_RC_CORRECTIVE_ACCEPTANCE_REPORT.md).
    Owner actions are pending for: the release run, Wikipedia page acquisition, unattributed
    Fireworks usage and a provider spend cap. No paid request was made in this phase.
- **v0.5-RC mandatory closure** ([directive](docs/specifications/V05_RC_MANDATORY_CLOSURE_DIRECTIVE.md)):
  PRs #34 (default `process` isolation) and #35 (real-world evidence corrections) are merged:
  `main` = `ff1220b`. The closure PR #36 was merged later at its reviewed head `9a113b7`
  (`main` = `8362014`).
  - **850-case deterministic suite** ([eval850_v1](benchmarks/datasets/eval850_v1/README.md)):
    784 generated fictional-corpus cases plus the 66 existing scored cases. They cover 13
    categories, with calibration, validation and regression partitions. No model inference is
    involved. REQ-TST-006 stays IN_PROGRESS.
  - **Untouched real-world validation** (`realworld_v2`): 16 objectives, replayed from recorded
    Wikipedia search results and pages. Fact recall 0.714 in both modes; 2 incorrect COMPLETE
    per mode.
  - **REQ-BUD-004** stays IN_PROGRESS. The architecture proposal
    ([ADR-0032](docs/decisions/ADR-0032-bud004-enforcement-architecture.md)) has an experimental
    prototype, which is not part of the product.
  - **REG-039 mechanism found:** a cgroup OOM in `strict` can kill the service right after the
    worker (KNOWN_LIMITATIONS). Fix options await the owner.
  - **Report:** [V05_RC_MANDATORY_CLOSURE_REPORT.md](docs/specifications/V05_RC_MANDATORY_CLOSURE_REPORT.md).
    No paid inference was run: Fireworks offers no project-scoped spending cap on the shared
    account.
- **v0.5-RC defect resolution** ([directive](docs/specifications/V05_RC_DEFECT_RESOLUTION_DIRECTIVE.md),
  [report](docs/specifications/V05_RC_DEFECT_RESOLUTION_REPORT.md)), consolidated under the
  [final consolidation directive](docs/specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md):
  PRs #37 and #38 are merged, giving `main` = `5375ec5`.
  - REG-039 is contained in `strict` by start-up memory admission and atomic worker
    reservations ([ADR-0033](docs/decisions/ADR-0033-strict-memory-envelope.md)). This is
    admission, not kernel isolation of the service.
  - REG-045 (#37): a passage that only repeats the question no longer resolves a fact.
  - Hybrid stage workers (#38, [ADR-0034](docs/decisions/ADR-0034-hybrid-stage-workers.md)) are
    **experimental and opt-in** (`stage_workers: off` by default).
  - Integrated eval850 ([benchmarks 48220892469](https://github.com/dlroqa/Super/actions/runs/48220892469),
    784 generated cases): 744 VALID_PASS, 40 VALID_TARGET_MISS, 5 incorrect COMPLETE, fact
    recall 0.928, 0 execution failures.
  - REQ-TST-006 is VERIFIED: the evaluation is complete, but not every target is met.
    REQ-BUD-004 stays IN_PROGRESS.
- **v0.5-RC final consolidation** ([directive](docs/specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md),
  [report](docs/specifications/V05_RC_FINAL_CONSOLIDATION_REPORT.md)): PRs #37–#39 were merged,
  giving `main` = `601f651`, the accepted internal v0.5-RC engineering milestone at the time.
- **v0.5-RC final closure** ([directive](docs/specifications/V05_RC_FINAL_CLOSURE_DIRECTIVE.md),
  [acceptance](docs/specifications/V05_RC_FINAL_ACCEPTANCE_DIRECTIVE.md),
  [report](docs/specifications/V05_RC_FINAL_CLOSURE_REPORT.md)): PRs #44, #45, #46 and #47 were
  merged. The final consolidated `main` (the PR #47 merge) is the accepted internal v0.5-RC
  engineering milestone, for controlled, trusted deployments with the documented limitations.
  It is not public production readiness or v1.0. Engineering development is closed.
  - The final `main` is `748683d`. ci 48545549777 and documentation 48545549806 passed on it.
    PR #47 was merged at its exact head `1af7d99` after one owner-authorized retry of an
    intermittent macOS cancellation-counter failure. That failure is deferred technical debt
    ([report §13](docs/specifications/V05_RC_FINAL_CLOSURE_REPORT.md)).
  - The REG-049 completion-policy correction
    ([PR #46](https://github.com/dlroqa/Super/pull/46), ADR-0038) is on `main` (`3b68b1b`): source
    quantity alone no longer makes a request COMPLETE. Its matching is lexical (see
    KNOWN_LIMITATIONS).
  - Final accepted eval850 baseline (frozen head `2892502`,
    [benchmarks 48305008831](https://github.com/dlroqa/Super/actions/runs/48305008831), 784
    scored): 772 VALID_PASS, 12 VALID_TARGET_MISS, 1 incorrect COMPLETE (in validation, not
    inspected), fact recall 0.973, 0 execution failures. The REG-046 baseline (771 / 13, 2
    incorrect COMPLETE) stays recorded as history.
  - Release validation: the owner dispatched the validation-only release workflow on `main`
    `3b68b1b` ([release 48540038921](https://github.com/dlroqa/Super/actions/runs/48540038921),
    passed; nothing uploaded, tagged or published). REQ-GOV-001 is VERIFIED, so 127 of 131
    mandatory requirements are VERIFIED.
- **v0.5-RC final integration** ([directive](docs/specifications/V05_RC_FINAL_INTEGRATION_DIRECTIVE.md),
  [report](docs/specifications/V05_RC_FINAL_INTEGRATION_REPORT.md)): `main` = `0392672` is the
  accepted internal v0.5-RC engineering milestone. Engineering development has stopped.
  - The CPU-enforcement correction ([PR #44](https://github.com/dlroqa/Super/pull/44),
    [ADR-0037](docs/decisions/ADR-0037-whole-request-cpu-correction.md), opt-in) was merged as
    `08c6d36` under the final closure directive. REQ-BUD-004 stays IN_PROGRESS.
  - Open finding REG-048: an intermittent start-up OOM attribution in ADR-0035; containment
    held.
  the candidates of the consolidation phase are now **on `main`** (merged in order, 2026-12-09):
  - #40 (REG-046): calibration `e850-cont-058`;
  - #41 ([ADR-0035](docs/decisions/ADR-0035-delegated-worker-cgroup.md)): delegated worker
    cgroup, opt-in, default `off`;
  - #42 ([ADR-0036](docs/decisions/ADR-0036-hybrid-document-preparation.md)): document
    preparation in the stage worker, opt-in (`stage_workers: off` by default);
  - #43: the consolidation report and the attribution-diagnostic fix.
  - Integrated eval850 on the combined code
    ([benchmarks 48285342727](https://github.com/dlroqa/Super/actions/runs/48285342727), 784
    generated cases): 771 VALID_PASS, 13 VALID_TARGET_MISS, 2 incorrect COMPLETE, fact recall
    0.973, 0 execution failures. The real-kernel delegated-cgroup job passed on the combined code
    ([ci 48285327021](https://github.com/dlroqa/Super/actions/runs/48285327021)).
  - The consolidated `main` is an internal engineering milestone, scoped to trusted deployments
    under the documented limitations; not v1.0 or production readiness. REQ-BUD-004 stays
    IN_PROGRESS. The release workflow still needs an owner-started run (HTTP 403 for the agent).
  - REG-046: a definition-list value (`<dt>` term, `<dd>` value) stays with its term in one
    passage. This resolves calibration `e850-cont-058`; see KNOWN_LIMITATIONS for its effect on
    objectives without required facts.
- **Model-driven inference:**
  - Claude Code benchmarking stays suspended (V05 §8). The latest Claude comparison is still the
    v0.3 pilot.
  - The owner authorized one narrow exception
    ([directive](docs/specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md)): a Fireworks.ai
    GPT-OSS benchmark capped at USD 1.00 in total, run from the development Codespace only and
    never in CI. Fireworks is an optional benchmark provider, **not** a DRE dependency.
    It ran on 2026-12-08 with GLM 5.3 Flash (GPT-OSS 120B is not on serverless). The total ledger
    spend was USD 0.088. DRE matched conventional research on correctness, with fewer tool calls
    and less input, but showed **no cost saving**, because its sessions produced more output
    ([FIREWORKS_PILOT.md](docs/benchmarks/FIREWORKS_PILOT.md)).
- **v0.6 operational evaluation and research reliability** ([directive](docs/specifications/V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md);
  phases 6A–6F, each behind an owner gate). Only 6A and 6B are authorized so far, and no engine
  change is made in them.
  - **6A, baseline preservation (done):** [V06_BASELINE_REPORT.md](docs/specifications/V06_BASELINE_REPORT.md).
    - Frozen baseline `b820fc0`.
    - Its benchmarks were re-run in GitHub Actions
      ([benchmarks 48553733858](https://github.com/dlroqa/Super/actions/runs/48553733858)) and
      reproduce the v0.5-RC results with no semantic difference.
    - One historical-record error was found and corrected with a note: REG-049 also turned two
      fixture_v1 research objectives PARTIAL.
  - **6B, benchmark protocol (proposed, awaiting owner approval):**
    [V06_BENCHMARK_PROTOCOL.md](docs/specifications/V06_BENCHMARK_PROTOCOL.md). It proposes a
    new 300-objective corpus, comparison arms A / A-opt / B / Bc (C not run), thresholds, a power
    analysis and an inference request.
  - No inference has run, and none is authorized.

Fixture behaviour and, through the label-gated `live-integration` workflow, live SearXNG/web operation
and the Compose deployment are CI-verified. Nothing in this README is production-ready, and remote
HTTP authentication is a foundational single bearer token, not production security.
A capability is marked VERIFIED only after the applicable GitHub Actions
job passes and the run is recorded in the
[traceability matrix](docs/specifications/TRACEABILITY_MATRIX.md).

<!-- STATUS-TABLE:START -->
| Capability | Status | Evidence / notes |
|---|---|---|
| Core engine (state machine, budgets, query planning, ranking, extraction, dedup, coverage, compression) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448) on `882a92d`: unit + integration, incl. audit regressions REG-004–REG-013 |
| Deterministic fixture backend | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448) |
| SearXNG provider and live web retrieval | VERIFIED | [live-integration run](https://github.com/dlroqa/Super/actions/runs/47550525641) on `882a92d`: private SearXNG container, live search, fetch, grounded evidence |
| SSRF-guarded fetching, size limits, untrusted-content handling | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): `security` (tests, pip-audit, bandit); live refusal of metadata/loopback/trailing-dot/IPv4-mapped targets in [live run](https://github.com/dlroqa/Super/actions/runs/47550525641) |
| L1 + SQLite cache, single-flight, conditional requests, content-aware freshness | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448); cold/warm/max-age behaviour against live pages in [live run](https://github.com/dlroqa/Super/actions/runs/47550525641) |
| Deadline enforcement, provider outage reporting and recovery | VERIFIED | [live run](https://github.com/dlroqa/Super/actions/runs/47550525641): quick-profile deadlines, SearXNG stopped/started, circuit breaker |
| MCP stdio / Streamable HTTP (`dre-mcp`) incl. protocol-level cancellation | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): `mcp-compliance` with the official SDK client; live HTTP call + cancellation in [live run](https://github.com/dlroqa/Super/actions/runs/47550525641) |
| REST `POST /api/v1/research` | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): `integration` |
| CLI `dre research` and Python SDK | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): `integration`, `build`; README examples in [docs run](https://github.com/dlroqa/Super/actions/runs/47549879981) |
| Linux / macOS / Windows (Python 3.13); Linux Python 3.11–3.12 | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): unit matrix (unit/security/regression suites) |
| Docker image | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47550525448): `container` (build, non-root, fixture research, insecure-bind refusal) |
| `compose.yaml` stack (dre + SearXNG, bearer token) | VERIFIED | [live run](https://github.com/dlroqa/Super/actions/runs/47550525641): `compose-live` (unauthenticated requests rejected; MCP research through the stack) |
| Fixture and live backend benchmarks | VERIFIED | [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47566012958): reports as artifacts; see Benchmarks |
| Benchmark validity gate (VALID_PASS / VALID_TARGET_MISS / INVALID_ENVIRONMENT / INCOMPLETE / EXECUTION_FAILURE) | VERIFIED | [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47651806208) on `0fa7359`: probe 20 results, all 8 reports VALID_PASS; REG-019 in [ci run](https://github.com/dlroqa/Super/actions/runs/47651804804); void run 47600079635 classifies as INVALID_ENVIRONMENT (ADR-0014) |
| Compact evidence representation `dre-compact/1` (opt-in; MCP, REST, CLI, SDK) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47652922118) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47652925411) on `9af91ad` (ADR-0015). Model effect: small local pilot only, EXPERIMENTAL for model use ([HOST_PILOT_V03.md](docs/benchmarks/HOST_PILOT_V03.md)) |
| Browser fallback (Crawl4AI), semantic ranking/dedup, LLMLingua-2 | PLANNED | Phase 5, optional; deferred by the v0.5-RC feature freeze. **No browser exists** |
| Fail-closed browser admission gate (REQ-SEC-005 CONDITIONALLY_SATISFIED; refuses rendering without strict isolation, a declared sandbox and a refusing subrequest validator; no adapter installed) | VERIFIED | [ADR-0029](docs/decisions/ADR-0029-browser-admission-gate.md); [ci run](https://github.com/dlroqa/Super/actions/runs/48071714518) on `492c7b0`: `security`, `unit` (Linux, macOS, Windows). The refusal is verified. **This is not a browser sandbox: no browser exists** |
| MCP interoperability with an independent client (MCP Inspector CLI, stdio + HTTP) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47566869497): `host-interop` |
| v0.2 (merged, `e977c54`): adaptive evidence sizing, primary-source signal, access-control review fixes, REG-015–REG-018 | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47600513509) on `8469cf6`; live and benchmarks in [run](https://github.com/dlroqa/Super/actions/runs/47600433340) and [run](https://github.com/dlroqa/Super/actions/runs/47600433361) on `a7a0e0b` |
| Model-driven host: Claude Code CLI over stdio | IMPLEMENTED | Local owner-authorized pilot only, not CI ([HOST_PILOT.md](docs/benchmarks/HOST_PILOT.md)); other hosts PENDING |
| Per-client tokens, rate limits, quotas, audit log (process-local; not OAuth) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47567391892): `security` (REST and MCP HTTP end to end); Compose with shared token in [live run](https://github.com/dlroqa/Super/actions/runs/47567403669) |
| Per-request CPU budget (cooperative), extraction wait bound | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47655545915) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47655546033) on `1706d05` (ADR-0017). Not a hard CPU limit; no memory limit |
| Extraction thread cap for timed-out (abandoned) parses (REG-035) | VERIFIED | The earlier claim was wrong: abandoned threads gave their slot back and kept running ([ADR-0030](docs/decisions/ADR-0030-resource-control-acceptance-review.md)). Fixed; regression test in [ci run](https://github.com/dlroqa/Super/actions/runs/48071714518) on `492c7b0`; default-mode diagnostic in [benchmarks run](https://github.com/dlroqa/Super/actions/runs/48071714809) |
| REST load and reliability test (fixture backend, loopback; REG-021 graceful shutdown) | VERIFIED | [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47656700932) on `a509617`: `load-test` 11/11 checks VALID_PASS; [ci run](https://github.com/dlroqa/Super/actions/runs/47656700966). Bounded workload, not a capacity estimate |
| Operational metrics (in-process, low-cardinality) and optional OpenTelemetry bridge | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47657659568) (OTel SDK in-memory reader) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47657659594) on `f108fd8`: overhead +0.07 ms p50 per warm request (ADR-0018). No exporter is bundled |
| Source-discovery benchmark S0–S3 (labelled calibration/held-out corpus; oracle, wrong and malicious hints) | VERIFIED | ADR-0020; [benchmarks run 47663559754](https://github.com/dlroqa/Super/actions/runs/47663559754) on `f442645`: fixture `source_discovery` and live S0, S1, S2, S3, S1+S3 all VALID_PASS (measurement, not a gate pass for public hints) |
| Ranking-weight calibration (labelled `ranking_v1` set, calibration vs held-out, engine-level confirmation; defaults retained) | VERIFIED | [ADR-0024](docs/decisions/ADR-0024-ranking-calibration.md); [benchmarks run 47671878499](https://github.com/dlroqa/Super/actions/runs/47671878499) on `c23c48b`: `ranking` VALID_PASS, defaults retained. Synthetic set; REG-026 fixed |
| Experimental source hints (engine argument only, not in the tool contract) and authoritative discovery (off by default) | EXPERIMENTAL | ADR-0020: V04 §9 gate **not met**; public contract unchanged |
| Process-isolated HTML extraction (`defaults.isolation.mode`; the default since ADR-0030, PR #34; `off` is explicit), hard CPU limit (Linux; macOS unreliable on CI, wall-clock kill holds) and hard memory limit (Linux) | VERIFIED | [ADR-0021](docs/decisions/ADR-0021-process-isolated-extraction.md); [ci run](https://github.com/dlroqa/Super/actions/runs/47664979570) (enforcement tests on Linux, macOS, Windows) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47664979600) on `73763a8`: `isolation` VALID_PASS, 0/75 parity mismatches, CPU limit kill on Linux. Windows has wall-clock kills only. Default-change evidence: PR #34 CI |
| PDF extraction (opt-in, isolated workers only; page attribution `#page=N`; type/signature routing) | VERIFIED | [ADR-0022](docs/decisions/ADR-0022-pdf-extraction.md); [ci run](https://github.com/dlroqa/Super/actions/runs/47666363725) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47666364267) on `3cc432f`: `documents` VALID_PASS, fact recall and page attribution 1.0 on 24 generated reports, 9/9 hostile PDFs contained. Generated fixtures only; no OCR; real-world layouts not measured |
| DOCX, XLSX and PPTX extraction (opt-in per format, isolated workers; ZIP/XML containment; `#section=N`, `#sheet=Name`, `#slide=N`; formulas never evaluated) | VERIFIED | [ADR-0023](docs/decisions/ADR-0023-office-extraction.md); [ci run](https://github.com/dlroqa/Super/actions/runs/47667560140) and [benchmarks run](https://github.com/dlroqa/Super/actions/runs/47667560204) on `fcf10d6` (`documents` VALID_PASS). Generated fixtures only. Legacy binary and macro-enabled formats refused |
| Optional OAuth 2.1/OIDC resource server: trusted issuers, JWKS, audience, scope, tenant mapping ([ADR-0027](docs/decisions/ADR-0027-oauth-resource-server.md)) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47920701806) on `3558c8e` (`security`, `unit` on Linux, macOS, Windows). Local signing keys; no external IdP tested |
| Optional shared limits on Valkey/Redis: rate, concurrency, daily quota and global cap across instances and restarts; leases; fail-closed or bounded local fallback ([ADR-0028](docs/decisions/ADR-0028-shared-resource-controls.md)) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47944302846) on `224a642`: `shared-limits` (Valkey 8.1.12 service container; multi-process, multi-instance, restart, lease expiry, outage). One runner; not a multi-host capacity test |
| Release mechanics without publishing: reproducible wheel/sdist, metadata and content checks, CycloneDX SBOM, SHA-256 checksums, hash-locked clean install (`scripts/release_check.py`) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47944325172) on `4ac663f`: `release-mechanics` (two builds byte-identical, 47 SBOM components matching `uv export`, hash-locked install). Nothing uploaded; publishing not implemented (REQ-GOV-008) |
| Release publishing | BLOCKED | Needs owner-approved LICENSE and authorization |
<!-- STATUS-TABLE:END -->

## Objectives

- One ordinary tool call per research need; zero internal primary-LLM calls.
- Reduce the host's input tokens, latency, tool calls and reasoning rounds without losing evidence
  quality or security. Targets (not achieved claims) are listed in
  [ACCEPTANCE_CRITERIA.md](docs/specifications/ACCEPTANCE_CRITERIA.md).

## Architectural principles

- Research execution is independent of the host LLM; no generative model in the baseline (INV-001/003).
- Transport-independent core; MCP/REST/CLI are thin adapters (INV-004/014).
- Interchangeable providers; hard, atomic resource budgets; bounded, cancellable loops (INV-005/006/015).
- Web content is untrusted data; read-only research; SSRF protection from the first network call
  (INV-007/020).
- Every passage traces to a source; compression preserves critical facts (INV-008/009).
- Explicit failures and partial results; GitHub Actions is the authoritative validation (INV-011/018).

## System diagram

Implemented components are solid; dashed components are planned/optional. More diagrams:
[SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md).

```mermaid
flowchart LR
  classDef impl fill:#e6f4ea,stroke:#1e7d32,color:#000
  classDef planned fill:#fff,stroke:#888,stroke-dasharray:5 5,color:#555
  subgraph EXT["External intelligence plane"]
    HOST["Host LLM / MCP client<br/>decides, interprets, answers"]
  end
  subgraph ADAPT["Thin transport adapters (dre.transports, dre.cli)"]
    MCPS["MCP stdio"]:::impl
    MCPH["MCP streamable-http"]:::impl
    REST["REST POST /api/v1/research"]:::impl
    CLI["CLI: dre research"]:::impl
    SDK["Python SDK"]:::impl
  end
  subgraph CORE["Deterministic control plane (core, no LLM)"]
    ENG["ResearchEngine<br/>state machine"]:::impl
    BUD["Budget controller"]:::impl
    QP["Query planner"]:::impl
    RANK["Fusion + ranking"]:::impl
    EVD["Extraction, dedup,<br/>coverage, compression"]:::impl
  end
  subgraph DATA["Pluggable retrieval / data plane"]
    SX["SearXNG provider"]:::impl
    FX["Fixture provider"]:::impl
    OPT["Brave / Firecrawl / custom"]:::planned
    HTTP["SSRF-guarded HTTP fetcher"]:::impl
    BR["Crawl4AI browser fallback"]:::planned
    C1["L1 memory cache"]:::impl
    C2["SQLite cache"]:::impl
    L2["Redis/Valkey L2"]:::planned
  end
  HOST --> MCPS & MCPH
  MCPS & MCPH & REST & CLI & SDK --> ENG
  ENG --> BUD & QP & RANK & EVD
  ENG --> SX & FX & HTTP
  ENG --> C1 --> C2
  ENG -.-> OPT & BR & L2
```

## Traditional vs DRE workflow

| Step | Traditional host-controlled loop | DRE |
|---|---|---|
| Query planning | Host LLM writes queries, one tool call each | Host states objective once; DRE normalizes, deduplicates, expands within budget |
| Search + fetch | Several tool calls, raw pages enter context | Parallel, bounded, cached; raw pages never enter context |
| Selection | Host reads and filters in context | BM25 + fusion + primary-source preference + diversity + coverage, deterministic |
| Context cost | Grows with every page | Whole result capped at `max_evidence_tokens` |
| Provenance | Ad hoc | Every passage has a source id, URL, content hash |

A first **pilot** with a real model (Claude Code, 9 objectives, one session per condition) is in
[Model-driven host pilot](#model-driven-host-pilot-claude-code-a-vs-b). It is too small to be
conclusive, and it does not show a cost saving. A deterministic *simulation* of a host loop
(no model inference) is in [Simulated host comparison](#simulated-host-comparison-baseline-a-vs-b).

## Capabilities and interfaces

Supported and tested in CI: MCP stdio, MCP Streamable HTTP, REST, CLI, Python SDK. MCP clients tested in CI
are the Python SDK client and the MCP Inspector CLI. Model-driven desktop and IDE hosts are not verified
(PENDING; manual procedure in [MCP_HOSTS.md](docs/integration/MCP_HOSTS.md)).
Planned capabilities are tracked in the [traceability matrix](docs/specifications/TRACEABILITY_MATRIX.md).

### Tool `dre_web_research` input

<!-- GENERATED:TOOL-INPUT:START -->
| Field | Type | Required | Default | Constraints |
|---|---|---|---|---|
| `objective` | string | yes | - | min len 1; max len 8192 |
| `queries` | array of string or null | no | `null` | item max len 512; max items 6 |
| `mode` | `auto` \| `quick` \| `standard` \| `deep` | no | `"auto"` | - |
| `freshness` | `any` \| `day` \| `week` \| `month` \| `year` | no | `"any"` | - |
| `required_facts` | array of string or null | no | `null` | item max len 256; max items 20 |
| `max_evidence_tokens` | integer or null | no | `null` | min 256; max 8000 |
| `language` | string or null | no | `null` | pattern `^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$` |
| `region` | string or null | no | `null` | pattern `^[A-Za-z]{2}$` |

Unknown fields are rejected. Generated from `dre.contracts.ResearchRequest` by `scripts/check_docs.py --write`.
<!-- GENERATED:TOOL-INPUT:END -->

The result is a versioned evidence packet: `schema_version`, `request_id`, `status`
(`COMPLETE` | `PARTIAL` | `INSUFFICIENT_EVIDENCE` | `BUDGET_EXHAUSTED` | `CANCELLED` | `FAILED`), `objective`,
`retrieved_at`, `evidence[]` (`id`, `source_id`, `passage`, `relevance_score`, `compressed`,
`snippet_only`), `sources[]` (`id`, `url`, `title`, `published_at`, `retrieved_at`, `content_hash`; each cited PDF page or Office part is its own source: `url#page=N`, `#section=N`, `#sheet=Name`, `#slide=N`),
`coverage` (`resolved_facts`, `unresolved_facts`), `limitations[]` and `metrics` (`queries_executed`,
`pages_fetched`, `cache_hits`, `evidence_tokens`, `elapsed_ms`). Full JSON schemas: `dre schema`.

### Evidence representations: canonical (default) and compact (opt-in)

Status: VERIFIED in CI (ADR-0015). It stays opt-in and EXPERIMENTAL for model use: a 6-objective
local pilot is not conclusive. The canonical packet above is the default on every transport and is unchanged. An operator
can select `dre-compact/1`, a deterministic projection of the same canonical packet. It copies
passages, URLs, titles, dates, flags, unresolved facts and material limitations verbatim, keeps the
same `e*`/`s*` ids, and leaves out structure: content hashes, scores, metrics, repeated timestamps
and three operational notes.

| Transport | Select compact |
|---|---|
| MCP (stdio, Streamable HTTP) | `dre-mcp --representation compact` or `DRE_REPRESENTATION=compact` |
| REST | `POST /api/v1/research?representation=compact` (response header `x-dre-representation`) |
| CLI | `dre research ... --representation compact` |
| Python SDK | `dre.contracts.compact.render(packet, "compact")` (the engine returns the canonical packet) |

Each result carries one representation only. A projection that fails verification against its
canonical packet is replaced by the canonical packet. Compact mode does not fetch or keep more
evidence: the engine budgets the canonical packet, and the compact form is never larger than it. For
audit, an operator can keep canonical copies of compact results in a bounded per-client local
archive (`DRE_CANONICAL_ARCHIVE_DIR`; off by default; never served over a network).

<!-- ci-example -->
```bash
uv run dre research "When was Quillon 4.2 released?" --backend fixture \
  --fixture-dir tests/fixtures/corpus --no-cache --representation compact
```

## System requirements

- Python 3.11, 3.12 or 3.13 (CI: Linux on all three; macOS and Windows on 3.13). CPU only.
- For live research: a SearXNG instance with JSON output enabled (Docker is simplest).

## Installation

From a checkout (the package is not published; see License):

```bash
uv sync            # or: pip install .
uv sync --extra pdf  # optional: PDF extraction (ADR-0022; needs process isolation)
```

Docker: `docker build -t dre-mcp .` (see [Deployment](docs/integration/DEPLOYMENT.md)).

**Installation profiles (V05 §29).** There is one optional extra.

| Profile | Extra | Added packages | Notes |
|---|---|---|---|
| Core: research, MCP stdio and HTTP, REST, HTML | none | — | includes PyJWT, which the MCP SDK already requires |
| Documents: PDF | `pdf` | `pypdf` (pure Python) | DOCX, XLSX and PPTX use the standard library and need no extra |
| Strict Linux isolation and parser sandbox | none | — | standard library (`resource`, seccomp through `prctl`); Linux only |
| OAuth/OIDC resource server | none | — | PyJWT with `cryptography`, already in core |
| Shared limits (Valkey/Redis) | none | — | DRE's own RESP client; the server is the operator's |
| Telemetry export | none | — | the OpenTelemetry API ships with the MCP SDK; the SDK and exporter are the operator's |

Clean installs, measured locally with `pip install .` into a new venv on Linux, Python 3.14,
2026-12-08. This is not CI evidence.

- Core: 45 packages and 96 MB in site-packages. Adding `[pdf]` makes it 46 packages and 101 MB.
- Importing the engine, MCP server and REST app takes about 0.55 s (`-X importtime`, 3 runs) and
  peaks at 77 MB RSS. The figures are the same with or without `pypdf`.
- Enabling PDF without the extra gives the explicit worker outcome `unsupported_kind` for each
  PDF, never a crash.
- No language model and no GPU are required.

## Quick start

These examples use the bundled deterministic fixture corpus (fictional products on `.example` domains)
and are executed by the `documentation` workflow.

<!-- ci-example -->
```bash
uv run dre research "When was Quillon 4.2 released?" --fact "Quillon 4.2 release date" \
  --backend fixture --fixture-dir tests/fixtures/corpus --no-cache --format text
```

### Python SDK

<!-- ci-example -->
```python
import anyio

from dre import ResearchRequest, create_engine


async def main() -> None:
    async with create_engine(backend="fixture", fixture_dir="tests/fixtures/corpus") as engine:
        packet = await engine.research(ResearchRequest(objective="How much does Brindle 2.0 cost?"))
    print(packet.status.value, [e.passage for e in packet.evidence[:1]])


anyio.run(main)
```

### MCP (official SDK client over stdio)

<!-- ci-example -->
```python
import sys

import anyio
from mcp import Client, StdioServerParameters


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "dre.transports.mcp_server", "--transport", "stdio",
              "--backend", "fixture", "--fixture-dir", "tests/fixtures/corpus", "--no-cache"],
    )
    async with Client(server) as client:
        print([t.name for t in (await client.list_tools()).tools])
        result = await client.call_tool("dre_web_research", {"objective": "Quillon 4.2 memory use"})
        print(result.structured_content["status"])


anyio.run(main)
```

Host configuration examples and context guidance: [MCP_HOSTS.md](docs/integration/MCP_HOSTS.md).

### REST

<!-- ci-example -->
```bash
uv run dre serve --backend fixture --fixture-dir tests/fixtures/corpus --no-cache --port 8780 &
for i in $(seq 1 40); do curl -fs http://127.0.0.1:8780/healthz >/dev/null && break; sleep 0.5; done
curl -fs -X POST http://127.0.0.1:8780/api/v1/research \
  -H 'content-type: application/json' \
  -d '{"objective": "What is the maximum file size in Quillon 4.2?", "mode": "quick"}'
kill %1
```

### Live research (SearXNG)

Requires a running SearXNG instance ([SEARXNG.md](docs/integration/SEARXNG.md)). Live operation is
verified by the label-gated `live-integration` workflow
([run 47550525641](https://github.com/dlroqa/Super/actions/runs/47550525641) on `882a92d`: live 7/7,
provider recovery, Compose 2/2). Routine CI uses recorded fixtures only.

```bash
export DRE_SEARXNG_URL=http://127.0.0.1:8888
uv run dre research "What is the Model Context Protocol?"
uv run dre-mcp --transport stdio
```

## Provider configuration

`config/providers.yaml`: `default: searxng`; `searxng.base_url` (override `DRE_SEARXNG_URL`), categories,
safesearch, rate limit and circuit breaker. The SearXNG URL is the only SSRF exception (exact host:port,
provider client only). `fixture` is the deterministic offline backend. Adding a provider means
implementing `dre.providers.base.SearchProvider`.

## Profiles and budgets

`mode: auto` picks a profile deterministically (required facts, explicit queries, objective cues).
Defaults (`config/budgets.yaml`, provisional):

| Limit | Quick | Standard | Deep |
|---|---:|---:|---:|
| Queries | 1 | 3 | 6 |
| Candidates | 10 | 30 | 60 |
| Page fetches | 3 | 8 | 20 |
| Target sources | 2–3 | 4–6 | 8–12 |
| Evidence tokens | 1000 | 3000 | 8000 |
| Rounds | 1 | 2 | 3 |
| Deadline (s) | 5 | 15 | 45 |

`max_evidence_tokens` (your remaining context) can only lower the profile limit; administrator ceilings
always apply. The **entire serialized result** is kept within the allowance (conservative estimate:
UTF-8 bytes / 3). The allowance is a ceiling, not a target. **Adaptive sizing**
([ADR-0012](docs/decisions/ADR-0012-adaptive-evidence-sizing.md)) leaves out weakly relevant passages.
A passage below 0.3 of the top score enters the packet only if it does one of these:

- adds a required fact, a query term or a source still needed for the profile's source target;
- conflicts with kept evidence (contradictions are always kept).

Omissions are counted in `limitations`. Sources on the subject's own domain (python.org for
"Python") are preferred: they get full authority, a reserved fetch slot and an early passage
position. Contradicting secondary claims are kept
([ADR-0013](docs/decisions/ADR-0013-primary-source-preference.md)). Use a deeper `mode` for more evidence. Operators can turn
sizing off with `defaults.adaptive_sizing.enabled: false` in `config/defaults.yaml`. Concurrency: 4 searches, 6 fetches, 2 per domain; timeouts: search 4 s, fetch 5 s;
1 retry (charged to the budget).

**CPU budget** ([ADR-0017](docs/decisions/ADR-0017-cpu-time-budget.md)): `cpu_ms` per profile
(quick 2000, standard 5000, deep 12000 ms). It counts measured per-thread CPU time for extraction and
processing. Once spent, no new fetch or extraction starts, and `limitations` reports `cpu_ms`. The
limit is **cooperative, not hard**: extractions already running finish. Each extraction is waited
for at most `defaults.scheduling.extraction_timeout_s` (5 s), and at most
`max_concurrent_extractions` (4) extraction threads run at once. Before REG-035, a timed-out parse
gave its slot back while its thread kept running; it now keeps the slot until the thread ends.

**Default mode and which mode to use** ([ADR-0030](docs/decisions/ADR-0030-resource-control-acceptance-review.md)).
`process` is the default (owner-authorized, corrective directive §3). In `off`, now an explicit
trusted-input compatibility mode, a hostile HTML page cannot be stopped and there is no memory limit.

- Measured locally on a 2,000,000-character page of small elements: the request stopped waiting
  at 5 s, but the parse ended at 9.7 s, and about 1.2 GB peak RSS was used.
- `process` and `strict` killed the same page at 2.07 s, with no CPU used after the request.
- Use **`process`** for untrusted web content, and **`strict`** (Linux) for untrusted content
  at volume or for several tenants.
- **Migration:** `DRE_ISOLATION=off` or `defaults.isolation.mode: off` restores the previous
  behaviour. No option was removed. What changes with the `process` default:
  - 2 workers start on first extraction (about 0.4 s each), and each document pays an IPC copy.
  - Document cache keys include the mode, so an existing cache starts cold once.
  - Read-only containers need a small writable `/tmp` (`--tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777`;
    `compose.yaml` has it). Without one, workers cannot start and each page is skipped with the
    limitation `Isolated extraction unavailable (start_failed)` (REG-037); the request still answers.
  - PDF and Office formats can be enabled without changing the isolation mode.

| Profile | Use | Per-document CPU | Per-worker memory | Request CPU budget | Service memory | After cancel or return |
|---|---|---|---|---|---|---|
| `off` | trusted input only (explicit) | none: cooperative wait bound (5 s), the thread keeps running | none | cooperative: no new work after it is spent | none | the parse continues until it ends; its slot stays held (REG-035) |
| `process` (default) | general research | hard kill on Linux (supervisor + `RLIMIT_CPU`) and macOS (`RLIMIT_CPU`, unreliable on CI); Windows wall-clock kill only | hard on Linux (`RLIMIT_AS`); none on macOS or Windows | cooperative; queued documents are refused once it is spent (REG-038); running ones finish within their allowance | none (service RSS only bounded by design) | the worker is killed; no CPU continues |
| `strict` (Linux) | untrusted content in the trusted-deployment scope | hard, reserved atomically | hard (`RLIMIT_AS`) | as `process`, plus atomic reservation | requires a cgroup v2 ceiling; workers are the OOM killer's first choice | the worker is killed; no CPU continues |

`process` is **not** equivalent to `strict`: it has no system-call filter off Linux, no memory limit
off Linux, and starts without a service memory ceiling. No profile has a hard whole-request CPU
ceiling: in-process stages are bounded by measurement (REG-030), not killed.

**Process-isolated extraction** ([ADR-0021](docs/decisions/ADR-0021-process-isolated-extraction.md), the default since ADR-0030). With
`defaults.isolation.mode: process` (or `DRE_ISOLATION=process`), HTML is parsed in separate worker
processes instead of threads:

- **Workers** start with `python -I -B` and a sanitized environment (`PATH` only), so no tokens or
  proxies. Each has an empty working directory, stderr discarded, and length-prefixed JSON frames
  (no pickle).
- **Lifecycle:** workers are reused and recycled after 50 documents. Restarts are bounded (10 per
  60 s). A worker is killed when its wall bound passes or its caller is cancelled. All workers are
  killed on shutdown.
- **Failures** (CPU, memory, crash, malformed output) are explicit `limitations` and are
  negatively cached. The document cache key includes the mode.

| Control | Linux | macOS | Windows |
|---|---|---|---|
| Hard CPU per document (`cpu_s_per_document`, 2 s, capped by the request's CPU left) | yes, `RLIMIT_CPU` | yes, `RLIMIT_CPU` | no: wall-clock kill only |
| Hard memory per worker (`memory_mb`, 768) | yes, `RLIMIT_AS` | no | no |
| Wall-clock kill, bounded queue, no writes, no fork | yes | yes | wall-clock kill only |
| System-call filter: `no_new_privs` + seccomp deny-list ([ADR-0025](docs/decisions/ADR-0025-parser-sandbox.md); x86_64, aarch64) | yes | no | no |
| CPU supervisor: kill at the document allowance, checked every 20 ms from `/proc` ([ADR-0026](docs/decisions/ADR-0026-strict-linux-profile.md)) | yes | no | no |
| `mode: strict` (refuses to start without hard CPU, hard memory, the system-call filter **and** a cgroup v2 service memory ceiling; reserves document CPU atomically; a worker that does not confirm every protection is discarded) | available | refused | refused |

In `off` and in `process` (the default) the request CPU budget above stays cooperative. In
`process`, a parse that exceeds its allowance is **killed** where the platform enforces the limit.
Worst-case worker memory is `workers × memory_mb` (2 × 768 MiB). Each worker costs about 0.4 s to
start, paid on first use and after each failure.

Two execution profiles (V05 §14): **portable** (`off` or `process`) runs everywhere with the
guarantees in the table for each platform; **strict** (`strict`) is Linux-only and fails closed.
On Linux the system-call filter denies sockets, exec/fork, file opens, path-based filesystem
changes (`unlink`, `rename`, `chmod`, `mkdir`, ...) and signals to other processes, without
root, namespaces or containers. It is a boundary around a compromised parser, not a VM: it does
not hide whether a path exists (`stat` is allowed), and on macOS and Windows there is **no**
system-call boundary.

Strict CPU and memory ([ADR-0026](docs/decisions/ADR-0026-strict-linux-profile.md)): document
CPU allowances are reserved so that concurrent documents never jointly exceed the request's CPU
left. The supervisor's measured overshoot is 10 ms locally (test bound 150 ms, passing on Linux
CI). Ranking, scoring, dedup, coverage, compression and serialization run in the server process
and are checked only between stages. Each document's analysis is capped at
`defaults.max_analyzed_chars_per_document` (200,000 characters; longer pages are reported as
partially extracted).

The worst case this allows was measured with `benchmarks/eval_inprocess_cpu.py`: deep mode,
20 pages of 2,000,000 characters, 20 facts. It takes about **4.8 s** of service-thread CPU
locally and 2.8 s on a CI runner ([ci run](https://github.com/dlroqa/Super/actions/runs/47948712543)),
below the deep CPU budget of 12 s. Before REG-030 it took 355 s. This is a measured bound, not a
kernel guarantee. The strict profile is also checked end to end in a memory-limited container
(CI `container` job). Memory: `RLIMIT_AS` per worker is an address-space limit, not a service
limit. Strict additionally requires a kernel-enforced service ceiling (cgroup v2 `memory.max`,
for example container `--memory` or systemd `MemoryMax=`, the tightest over every ancestor).

**Strict memory envelope** ([ADR-0033](docs/decisions/ADR-0033-strict-memory-envelope.md),
REG-039). Strict refuses to start (CLI exit 2) unless the following fits under that ceiling:

```text
service_reserve_mb + other consumers + workers x 48 MiB IPC
  + workers x (memory_mb + worker_kernel_overhead_mb) + memory_headroom_mb
```

- The defaults (2 × 768 MiB workers, 384 MiB reserve, 16 MiB overhead, 64 MiB headroom) need
  **2112 MiB**. For a smaller container, lower `workers` or `memory_mb`.
- Each worker's memory is reserved atomically before it is spawned and released only after it
  has been reaped. A spawn that does not fit fails explicitly (`memory_unavailable`); it never
  falls back to in-process parsing.
- This keeps the workers from driving the cgroup to OOM. Worker OOM priority alone did not:
  the kernel killed the service 0.6–1.6 ms after the worker.
- It is **not** a kernel-level isolation of the service: a service that outgrows its declared
  reserve can still be OOM-killed.
- `process` mode performs no such admission.

**Optional delegated worker cgroup** ([ADR-0035](docs/decisions/ADR-0035-delegated-worker-cgroup.md),
experimental, strict only, default `off`). Set `defaults.isolation.worker_cgroup: delegated`,
together with `worker_cgroup_path` and `worker_cgroup_memory_mb`.

- **What it does:** parser and stage workers run in a child cgroup with its own `memory.max`. A
  memory OOM caused by workers is then resolved by the kernel inside that group, while the
  service stays outside it.
- **Operator prerequisites:**
  - a cgroup v2 directory delegated to the service user;
  - the service running in a leaf below that directory;
  - `memory` enabled in the directory's `cgroup.subtree_control`.

  DRE validates these, refuses start-up with the reason when one is missing, and never changes
  host settings.
- **Verified on a real kernel** ([ci 48226266381](https://github.com/dlroqa/Super/actions/runs/48226266381),
  one GitHub-hosted kernel, 22/22 checks):
  - worker memory exhaustion, concurrent exhaustion and the REG-039 workload were contained as
    `memory_limit`, with no OOM kill in the service's cgroup;
  - escape attempts were denied by the seccomp filter;
  - no process was left after cleanup;
  - start-up and request overhead were negligible.
- **Not verified:** systemd `Delegate=yes` and container deployments. The service's own memory
  remains under the ADR-0033 admission.

**Opt-in hybrid stage workers** ([ADR-0034](docs/decisions/ADR-0034-hybrid-stage-workers.md),
experimental, default `off`). With `defaults.isolation.stage_workers: on` (which needs `process`
or `strict`):

- Document bounding and injection screening
  ([ADR-0036](docs/decisions/ADR-0036-hybrid-document-preparation.md)), passage scoring and
  document fingerprints run in supervised stage workers. These use the same functions as the
  default path, so packets are identical: measured 10/10 canonical and compact on fixture_v1.
- Each stage atomically reserves the request's remaining CPU and is killed when it passes it.
  Measured stage overshoot is about 10 ms.
- Strict never falls back to in-process execution; portable mode falls back and says so.
- **Not** a hard whole-request ceiling. With ADR-0036 (local, worst case):
  - when the allowance ends inside a supervised stage, the overshoot is 7–27 ms in CI (before:
    0.36–0.83 s);
  - when it ends after scoring, pairwise dedup and finalization still run in the service (about
    1.1 s of service CPU on the worst case) and overshoot it by up to 0.55 s (CI 48272498737:
    555 ms at 4 s on a runner where the request needed 5.1 s). That figure left finalization
    out (REG-047); counted from the whole-request ledger, the local baseline reaches 996 ms.
- **Candidate, not on `main`** ([ADR-0037](docs/decisions/ADR-0037-whole-request-cpu-correction.md),
  separate PR awaiting owner review): passage dedup and evidence sizing also run in the stage
  worker, a checkpoint stops further rounds once no stage can be granted CPU, and
  `stage_cpu_headroom_ms` (150) stays unclaimed for the bounded work that follows. Local, worst
  of 3 runs: whole-request ledger overshoot ≤ 0 at every tested allowance (baseline: up to
  996 ms); +5 ms when uncharged service CPU is counted; about +290 ms if the supervisor's polling
  and IPC CPU are counted as request CPU. Still not a hard ceiling. Provider spend is an estimate per request (`spend_usd`, default 0). A
provider that does not declare its cost is charged a non-zero estimate, so it is refused by
default.

**PDF extraction** ([ADR-0022](docs/decisions/ADR-0022-pdf-extraction.md), opt-in). Set
`security.documents.formats: [pdf]` (or `DRE_DOCUMENT_FORMATS=pdf`), install the `pdf` extra and
turn on process isolation. A setting that enables PDF without isolation is refused.

- **Routing:** the declared content type and the file signature must agree. A PDF served as
  HTML, or HTML served as PDF, is rejected. Archives, `application/octet-stream` and Office
  types are refused.
- **Extraction:** pypdf reads the text layer page by page in a worker, with caps on decompression
  (`pdf_max_stream_bytes`), pages (`pdf_max_pages`, 200), text (`pdf_max_chars`) and download
  size (`max_document_bytes`, 10 MB). JavaScript, embedded files, actions and links are never
  read, and no external decoder runs.
- **Citation:** each cited page is cited as `url#page=N`, with the document's `content_hash`.
- **Disclosure:** encrypted, image-only (no OCR), malformed and partly extracted PDFs are named
  in `limitations`.

**Office extraction** ([ADR-0023](docs/decisions/ADR-0023-office-extraction.md), opt-in per format). Add `docx`, `xlsx` and/or `pptx`
to `security.documents.formats`. Process isolation is required. Extraction uses the standard
library only.

- **Container checks:** before anything is decompressed, the ZIP is checked for entry count,
  per-entry and total size, compression ratio, path traversal, encrypted entries and macro
  projects. XML with a DTD or entity declaration is refused.
- **Nothing is run or followed:** no macros, external relationships, remote templates, embedded
  objects or field codes. Formulas are never evaluated: a stored result is labelled `cached
  result of =…; not recalculated`.
- **Locators:** each cited part is cited as `url#section=N` (DOCX), `#sheet=Name` (XLSX) or
  `#slide=N` (PPTX). These fragments are a DRE convention.
- **Refused formats:** legacy `.doc`, `.xls` and `.ppt`, and the macro-enabled types, are refused.

## Cache and retrieval policies

L1 memory LRU + persistent SQLite (`~/.cache/dre-mcp/cache.sqlite3` on Linux; override `DRE_CACHE_PATH`;
disable with `--no-cache` or `DRE_CACHE_ENABLED=0`). Search entries are keyed by normalized query,
language, region, freshness, provider configuration, tenant scope and pipeline version, with TTLs by
requested freshness (day 5 min … any 24 h). Public documents are cached separately with a TTL chosen
by **content class**, which is derived from the document itself (URL shape, publication date, text):
prices 60 s, live 2 min, products 15 min, news 30 min, software docs 6 h, publications 24 h,
historical 7 d, static 14 d, default 6 h. Independently, every request has a **maximum acceptable
age**: by requested freshness (`day` 1 h, `week` 1 d, `month` 7 d, `year` 30 d) and 15 min for
volatile objectives (prices, "today", "live", "latest", "current"). An older cached entry is
revalidated with ETag/Last-Modified or refetched, never served. All values are in `config/cache.yaml`.
Failed fetches are cached with failure-specific TTLs: timeouts and network errors 60 s, HTTP
429/5xx 30 s, other 4xx 10 min, unusable content 30 min, SSRF refusals 5 min. Each is capped at 1 h
and by the request's maximum age. Fetches cut short by the request deadline are never cached. A cached
outcome costs the fetch budget its original attempts cost, so a warm repeat replays the cold request
instead of fetching new pages ([ADR-0009](docs/decisions/ADR-0009-warm-cache-replay-and-negative-ttls.md)).
Identical concurrent work is coalesced.

Source selection reserves at most one fetch slot for the objective's own domain (ADR-0013,
`ranking.primary_source_signal`, on). The experimental `ranking.authoritative_discovery` (ADR-0020)
is **off** by default. When on:

- document-type cues (spec, docs, RFC, release notes) and links that fetched pages cite also
  qualify a candidate for that slot, but only when no subject-domain candidate exists;
- the first batch holds that slot back;
- the fetch budget and scores are unchanged.

## Telemetry

- Logs go to stderr, with queries redacted by default (`defaults.telemetry.redact_queries`).
- HTTP transports also write an audit log of per-client calls, with objectives HMAC'd.
- **Metrics** ([ADR-0018](docs/decisions/ADR-0018-telemetry-metrics.md)): an in-process,
  dependency-free registry with 15 instruments.
  - Request, stage, search, fetch, extraction and encoding durations.
  - Cache lookups, provider errors, budget limits reached, in-flight requests, evidence tokens,
    dedup and transport denials.
  - Labels are a closed, low-cardinality set. Request ids, client ids, objectives, queries,
    URLs and evidence never become metric series.
  - SDK: `engine.metrics.snapshot()`. Turn metrics off with
    `defaults.telemetry.metrics_enabled: false`.
- **OpenTelemetry** (optional): `DRE_OTEL=1` or `defaults.telemetry.otel_enabled: true`
  forwards every record to the OpenTelemetry API (scope `dre`). DRE bundles no exporter and
  sends nothing itself: install and configure an OpenTelemetry SDK and exporter, for example
  OTLP to a local collector. Without one, the bridge is a no-op.
- There is no `/metrics` endpoint and there are no traces.
- Overhead, measured by `benchmarks/eval_telemetry_overhead.py` in CI on `f108fd8` ([benchmarks run](https://github.com/dlroqa/Super/actions/runs/47657659594)): +0.07 ms p50 per warm request with metrics on, +0.42 ms with an OpenTelemetry SDK attached, against 7.7 ms.

## Security

- SSRF: only http/https on allowed ports; private, loopback, link-local, metadata, CGNAT, multicast and
  obfuscated IP literals blocked; every resolved address validated at connect time and the validated IP
  dialed (DNS-rebinding safe); redirects re-validated; proxies from the environment ignored.
- Limits: download, decompressed and parser sizes; content-type allow-list; timeouts; budgets.
- Web content is untrusted: it cannot change configuration, budgets or credentials; instruction-like
  passages are dropped (defence in depth only).
- HTTP transports bind to loopback. Remote binding requires credentials: per-client tokens registered
  by SHA-256 hash (`DRE_CLIENTS_FILE`) or one shared `DRE_AUTH_TOKEN`. Host headers are validated.
- Per client: identity, separate cache scope, rate limit, concurrent-call limit and daily quota. A JSON
  audit log (`DRE_AUDIT_LOG`) records authentication failures, denials and research outcomes, without
  tokens or objective text ([DEPLOYMENT.md](docs/integration/DEPLOYMENT.md)).
- Optional OAuth 2.1/OIDC ([ADR-0027](docs/decisions/ADR-0027-oauth-resource-server.md)): with
  `DRE_OAUTH_CONFIG`, the HTTP transports also accept access tokens. Issuers must be listed by the
  operator, and keys come from each issuer's configured JWKS (HTTPS, bounded, no redirects).
  Tokens must use asymmetric algorithms only and carry `exp`, `aud` (this server's URL) and the
  configured scope. The tenant is derived from the validated issuer and a hash of `sub`, and it
  keys cache, archive, limits and audit. The protected-resource metadata (RFC 9728) and the 401
  and 403 challenges follow the MCP authorization specification. stdio does not use it. No
  identity provider is bundled or required.
- Optional shared limits ([ADR-0028](docs/decisions/ADR-0028-shared-resource-controls.md)): with
  `DRE_SHARED_LIMITS_URL` pointing at a self-hosted Valkey or Redis, client rate, concurrency and
  daily quota and the global cap hold across instances and restarts. Admission is one atomic
  server-side script, and leases expire after a crash. If the backend is unavailable, DRE fails
  closed by default; `local_fallback` applies bounded per-process limits instead.
- **This is not production multi-tenant security.** Static tokens do not expire, and there is no
  role-based authorization beyond the one research scope. Limits are in memory per process unless
  shared limits are configured, and TLS must be terminated by a reverse proxy. Do not expose DRE publicly (REQ-SEC-012, [ADR-0010](docs/decisions/ADR-0010-per-client-access-control.md)).
- Audit records carry a keyed objective fingerprint, never the objective. Failed logins are sampled
  per peer, and a cross-client cap limits concurrent calls on REST and MCP HTTP
  ([security review](docs/architecture/SECURITY_REVIEW_2026-12.md), [v0.3 review](docs/architecture/SECURITY_REVIEW_V03.md)).
- Generate client tokens with `dre token` (256 bits; register only the printed SHA-256).
- Retention: the audit log follows `logrotate` on Linux and macOS. Alternatively, built-in
  bounded rotation (`DRE_AUDIT_MAX_BYTES`, `DRE_AUDIT_BACKUPS`) keeps at most that many old
  files, and a chained log still verifies after the oldest expire (`retained_from_seq`).
  Canonical-archive packets expire across every scope and across restarts (REG-022, REG-023).
- Opt-in audit tamper evidence: with `DRE_AUDIT_CHAIN=1` and `DRE_AUDIT_KEY`, records form a keyed
  HMAC chain, and `dre audit-verify` detects modified, removed, inserted or reordered records.
  Truncation of a chain's tail needs an external anchor ([DEPLOYMENT.md](docs/integration/DEPLOYMENT.md)).
- Isolated extraction workers (opt-in) cannot write files, fork, open files or open sockets on
  Linux and macOS. The last two are kernel-enforced through `RLIMIT_NOFILE` (REG-027;
  [benchmarks run 47672323607](https://github.com/dlroqa/Super/actions/runs/47672323607): isolation parity 0/75, 17/17 hostile documents contained).
  On Linux (x86_64, aarch64) workers also run under `no_new_privs` and a seccomp filter
  ([ADR-0025](docs/decisions/ADR-0025-parser-sandbox.md)). The filter also blocks deleting,
  renaming or re-permissioning files by path and signalling other processes, which
  `RLIMIT_NOFILE` did not stop. macOS and Windows have no system-call boundary. None of this
  makes public deployment safe ([v0.4 review](docs/architecture/SECURITY_REVIEW_V04.md)).
- Browser rendering: DRE has none. A fail-closed admission gate
  ([ADR-0029](docs/decisions/ADR-0029-browser-admission-gate.md)) refuses to start a browser
  unless isolation is `strict` and an installed adapter declares process isolation, a
  system-call sandbox and full network mediation, and its subrequest validator refuses loopback,
  private, metadata and non-HTTP destinations. No adapter is installed, so
  `security.browser.rendering: enabled` always fails at startup (exit 2).
- **v0.5 convergence review** ([SECURITY_REVIEW_V05.md](docs/architecture/SECURITY_REVIEW_V05.md),
  V05 §32). It is an engineering review of the integrated v0.5 code across 22 areas, **not an
  independent penetration test**.
  - It fixed REG-034: the shared-limits RESP reader trusted the backend's lengths and reply
    shapes, so a malformed reply could bypass the outage policy.
  - It records the unresolved risks, including CPU-heavy HTML in the default `off` isolation
    mode.
  - DRE must not be exposed publicly.
- Details: [THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md), [SECURITY.md](SECURITY.md).

## Benchmarks

Retrieval-quality corpora: synthetic (`discovery_v1`, ranking), small live runs, real documents
(`realworld_v1`), and real search result lists without pages (`realworld_v2`; page acquisition
blocked by Wikimedia's robot policy, DEV-007). Method:
[REAL_WORLD_SNAPSHOTS.md](docs/benchmarks/REAL_WORLD_SNAPSHOTS.md).

Backend measurements (Baseline B) are below. Host inference was measured only in a small local pilot
(see [Model-driven host pilot](#model-driven-host-pilot-claude-code-a-vs-b)). A simulated
host comparison (Baseline A versus B, no model inference) is described in
[docs/benchmarks](docs/benchmarks/README.md); its token figures are computed, not measured. Method and
metric definitions are in the same place. Results below are from
[benchmarks run 47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958) on `40cb308`, on GitHub-hosted `ubuntu-24.04` (4 CPUs, Python 3.13).
Reports are in the run's artifacts.

**Benchmark validity (ADR-0014).** Benchmark runs from before v0.3 had no validity gate: run
47600079635 passed although SearXNG returned no results. Every report now gets an outcome, and only
VALID_PASS or VALID_TARGET_MISS can be cited or used as verification. Every run this README cites was
reclassified from its archived artifacts: 47566012958, 47566421027 and 47600433361 are VALID_PASS
for every report. Run 47600079635 is INVALID_ENVIRONMENT for its live reports.

| Measured | Fixture suite (10 cases, reproducible) | Live suite (8 objectives, live web, this run only) |
|---|---|---|
| Cold latency p50 / p95 | 24.4 / 230.8 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 3271 / 5243 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Warm latency p50 / p95 | 6.7 / 10.2 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 90.4 / 170.4 ms; no network fetch in 16/16 warm runs ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| CPU per cold request (p50) | 28.8 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 434.2 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Process max RSS | 187.2 MB ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 245.5 MB ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Evidence recall / expected-fact recall | 1.0 ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 1.0 (8/8 known answers present) ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Citation correctness / numeric integrity | 1.0 / 1.0 ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | pipeline integrity failures: 0 ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Token estimate ÷ tiktoken `o200k_base` | 1.064 (estimate is conservative) ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 1.214 ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |
| Evidence text vs fetched document text | 30.5% removed ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 75.3% removed ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)) |

Live warm latency meets the <500 ms warm-backend target in this run (p95 170.4 ms, [run](https://github.com/dlroqa/Super/actions/runs/47566012958)).
Warm p50 was 1719 ms before [ADR-0009](docs/decisions/ADR-0009-warm-cache-replay-and-negative-ttls.md) ([run](https://github.com/dlroqa/Super/actions/runs/47550525481)).
The same job also ran the earlier behaviour as an A/B variant: warm p50 176.2 ms, p95 1085.2 ms ([run](https://github.com/dlroqa/Super/actions/runs/47566012958)).
Live figures vary between runs, because pages and failures differ. No extractive compression was needed at
the default allowances, so the compression ratio is not reported.

A later run ([run 47566421027](https://github.com/dlroqa/Super/actions/runs/47566421027), `a20bf09`) measured live warm p50 223.2 ms and p95 299.4 ms
([run](https://github.com/dlroqa/Super/actions/runs/47566421027)), again with no warm network fetch. Expected-fact recall was 7/8 in that run ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)):
the cold result for "Who created the Model Context Protocol?" omitted the answer. That miss came from
live search and selection variation, not from the cache: all 6 pages were fetched fresh.

### Simulated host comparison (Baseline A vs B)

**This is a simulation. No model was called.** A scripted host loop drives `web_search` and
`web_fetch` against the same objectives, provider, fetcher and limits as one `dre_web_research` call.
Rounds and input tokens are *computed* over the serialized transcript (tiktoken `o200k_base`), with
the whole history re-sent every round and no prompt caching. A real model may behave differently, and
output tokens, answer quality and cost are NOT MEASURED. Method:
[docs/benchmarks](docs/benchmarks/README.md#simulated-baseline-a-vs-b-benchmarksrun_baseline_comparisonpy).

| Computed per objective (p50) | A-seq-5k (one call per round, 5000-char pages) | A-par-full (parallel fetches, full pages) | B (DRE) |
|---|---|---|---|
| Live (8 objectives): rounds / tool calls | 10 / 9 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 3 / 9 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 2 / 1 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) |
| Live: cumulative input tokens (o200k) | 28903 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 10544 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 3285 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) |
| Fixture (9 cases): cumulative input tokens (o200k) | 10375 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 2373 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | 2958 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) |
| Expected answer visible to the host | live 8/8, fixture 9/9 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | live 8/8, fixture 9/9 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) | live 8/8, fixture 9/9 ([run](https://github.com/dlroqa/Super/actions/runs/47566421027)) |

On the small fixture pages, A-par-full is computed to use fewer input tokens than B
([run](https://github.com/dlroqa/Super/actions/runs/47566421027)). The advantage of B grows with page size and with the number of rounds. These figures
are the host-side context, which is a different quantity from the backend evidence reduction in the
table above.

### v0.2 A/B: adaptive sizing and primary-source signal

From [benchmarks run 47600433361](https://github.com/dlroqa/Super/actions/runs/47600433361) on `a7a0e0b`.
Each A/B variant ran in the same job. Live figures describe that run only.

| Measured / computed | Sizing on (ADR-0012) | Sizing off |
|---|---|---|
| Fixture result tokens, sum over 10 cases (estimate) | 11 251 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 16 628 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Held-out pilot requests, result tokens sum | 9 303 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 13 330 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Fixture expected-answer recall / status changes | 1.0 / none ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 1.0 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Simulated host input, fixture p50 (o200k; B vs A-par-full 2373) | 2306 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2946 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Live result tokens p50 (budget-bound, see below) | 2522 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2508 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |

On the live web, sizing rarely binds in the standard profile: answer passages score high, and the
token budget cuts first. Its effect there is not measurable in this run
([run](https://github.com/dlroqa/Super/actions/runs/47600433361)). The primary-source signal (ADR-0013)
put a labelled primary source in the packet for 2 of 6 labelled live objectives, the same as without
the signal ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)). Its effect is not
measurable on this sample.

Other live results in this run, all from [run 47600433361](https://github.com/dlroqa/Super/actions/runs/47600433361):

- expected-fact recall 8/8;
- warm p50 101.9 ms, p95 213.9 ms ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)),
  with 16 of 16 warm runs making no network fetch;
- simulated host input p50: B 3289, A-par-full 12174, A-seq-5k 25655.

### v0.2 A/B variants (adaptive sizing, primary-source signal)

Same benchmarks job, run on `a7a0e0b` ([run 47600433361](https://github.com/dlroqa/Super/actions/runs/47600433361)). Each variant turns one v0.2 change
off, in the same job.

| Measured | v0.2 (both on) | Sizing off | Primary signal off |
|---|---|---|---|
| Fixture: simulated B cumulative input p50 (o200k; A-par-full 2373) | 2306 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2946 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | not run |
| Live: result tokens p50 | 2522 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2508 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2487 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Live: expected-fact recall | 8/8 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 8/8 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 8/8 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |
| Live: primary source in packet (6 labelled) | 2/6 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2/6 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) | 2/6 ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)) |

- **Fixtures:** adaptive sizing makes the simulated DRE transcript smaller than A-par-full.
- **Live:** sizing barely changes the result, because live packets are limited by the token
  budget. Some answer passages scored only 0.30 of the top score, so the floor cannot rise
  without losing answers ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)).
- **Primary signal:** no measurable effect on this live sample.
- **Warm latency:** p50 101.9 ms, p95 213.9 ms; 16 of 16 warm runs made no network fetch ([run](https://github.com/dlroqa/Super/actions/runs/47600433361)).

### v0.4 source discovery and source hints (ADR-0020; fixture, CI)

`benchmarks/eval_source_discovery.py` runs a labelled discovery corpus
(`benchmarks/datasets/discovery_v1`: 24 fictional topics, 12 calibration and 12 held-out) cold, in
`quick` and `standard` mode. The conditions are:

- S0: existing discovery.
- S1: user-supplied domain hints.
- S2o: **oracle** URL hints, a diagnostic upper bound.
- S3: deterministic authoritative discovery.
- S1+S3: both.
- Wrong and malicious hints.

Held-out primary-source inclusion (11 labelled topics per mode; [benchmarks run 47662775943](https://github.com/dlroqa/Super/actions/runs/47662775943) on `06d008c`, `source_discovery` VALID_PASS, identical to the local run):

| Mode | S0 | S1 | S3 | S1+S3 | S2o (oracle) |
|---|---:|---:|---:|---:|---:|
| quick | 0.455 | +0 pp | +0 pp | +0 pp | +45.5 pp |
| standard | 0.455 | +18.2 pp | +9.1 pp | +27.3 pp | +45.5 pp |

What this shows:

- Wrong and malicious hints left inclusion and fact recall exactly at S0 (REG-024 fixed), and no
  malicious hint was fetched.
- The V04 §9 gate for a public `source_hints` field is **not met**: there is no gain in `quick`,
  and the corpus is synthetic and small. The tool contract is unchanged.
- The live benchmark runs the same conditions in `quick` in its own `live-discovery` job (label-gated).
  The first attempt, inside run 47662775943, was INVALID_ENVIRONMENT (SearXNG returned nothing) and
  is not evidence. The re-run, [benchmarks run 47663559754](https://github.com/dlroqa/Super/actions/runs/47663559754) on `f442645`, was VALID_PASS for every
  condition (8 live objectives, 6 with a labelled primary source, `quick`, cold, one run each):

  | Live, `quick` | S0 | S1 | S3 | S1+S3 | S2 (author-written URL hints) |
  |---|---:|---:|---:|---:|---:|
  | Primary source in packet | 1/6 | 2/6 | 1/6 | 3/6 | 5/6 |
  | Primary among candidates | 4/6 | 4/6 | 3/6 | 4/6 | 6/6 |
  | Required-fact recall | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
  | Pages fetched (total) | 15 | 17 | 17 | 19 | 20 |
  | Cold p50 (ms) | 832 | 764 | 941 | 658 | 681 |

  One run per condition on live search, so differences of one objective are within run-to-run
  noise. The live S1 and S2 hints were written by the benchmark author and overlap the labels:
  they show what a host that already knows the source could gain, not that hosts know it.

**Incorrect COMPLETE (REG-031, V05 §12; [benchmarks run 47981995697](https://github.com/dlroqa/Super/actions/runs/47981995697) on `250d35a`, `source_discovery` VALID_PASS, identical to the local run).** Coverage used to accept any
passage that repeated enough of a required fact's words. Question echoes, vague secondary pages
and month-only dates therefore produced COMPLETE packets with no answer. Now:

- a quantity fact needs a numeric value (not a date, a bare year or a number from the fact);
- a `date` fact needs a calendar day;
- the page title and host may name the subject, never the value.

Over the 384 discovery cases, incorrect COMPLETE fell from **69 to 3**. Fact recall,
answerability, primary inclusion, contradiction retention and citation correctness are
unchanged. 16 h02 cases are now BUDGET_EXHAUSTED: the quota page never says "API", and those
cases had matched only a question echo. See [KNOWN_LIMITATIONS](docs/specifications/KNOWN_LIMITATIONS.md).

**Source count is not sufficiency (REG-049, final closure §3–§6, [ADR-0038](docs/decisions/ADR-0038-source-count-completion.md); on `main` since PR #46, `3b68b1b`).** An objective without
required facts used to be COMPLETE as soon as it had the profile's number of full-text sources,
so four API-limit pages sharing the word "number" made "Pick a random number between one and
ten" COMPLETE. Now a source counts only if its selected passages, title and host contain at
least half of the objective's index terms. Otherwise the packet is PARTIAL with a limitation,
and its evidence is unchanged. Requests with required facts are not affected. Lexical only: see
[KNOWN_LIMITATIONS](docs/specifications/KNOWN_LIMITATIONS.md).

**Quick-mode authority (REG-033, V05 §10; [benchmarks run 47984230727](https://github.com/dlroqa/Super/actions/runs/47984230727) on `0dc6707`, all 21 reports VALID_PASS, discovery identical to the local run).**

- With authoritative discovery on, a document cue (such as a `/docs/` path) now counts only on a
  page that names the objective's subject. Before, an off-subject docs page could take quick
  mode's single held-back fetch slot.
- Held-out quick primary inclusion for S3 and S1+S3 rises from +0 to **+9.1 pp**, with the same
  query and fetch budgets and no other case changed.
- On this corpus every primary that becomes a candidate is fetched. The remaining quick-mode gap
  is primaries that search never returns.
- Authoritative discovery remains off by default.

Details and limitations are in
[ADR-0020](docs/decisions/ADR-0020-source-discovery-and-hint-experiment.md).

### Ranking-weight calibration (ADR-0024; fixture, CI)

`benchmarks/eval_ranking.py` runs the engine's own fusion, scoring and source selection on
`ranking_v1`. This is 84 generated cases, 6 for each of the 14 V04 §14 question kinds, split into
42 calibration and 42 held-out cases with disjoint names, URLs and phrasing. Each case holds
labelled search results.

- **Metrics:** candidate-level nDCG@k, and selection-level metrics: primary selected,
  answerable, conflict kept and comparison covered.
- **Failure split:** each miss is counted as a retrieval failure (nothing answering was returned)
  or a ranking failure (something answering was returned but not selected).
- **Calibration:** a grid of 286 weight vectors is scored on calibration only. A rule fixed
  before the first held-out run decides whether the best vector qualifies on held-out.
- **Adoption** also requires that the engine-level benchmarks (fixture_v1, discovery_v1) do not
  regress. Validity kind `ranking`.

Result ([benchmarks run 47671878499](https://github.com/dlroqa/Super/actions/runs/47671878499) on `c23c48b`, `ranking` VALID_PASS, identical to the local run): **the default weights are retained.** Held-out nDCG@k is 0.565 with the defaults and 0.708 with the best calibration vector ([report](https://github.com/dlroqa/Super/actions/runs/47671878499)), but that vector regressed the engine-level benchmarks.

- The calibrated vectors raise candidate-level nDCG on held-out.
- They regress engine-level discovery or fixture metrics, and they drop the freshness weight to 0.
- The failure analysis found REG-026: a "Brand Product" subject did not make the brand's domain
  primary. The fix raises primary selection on both partitions, with no engine-level change.

The figures and the reasons are in [ADR-0024](docs/decisions/ADR-0024-ranking-calibration.md).

### Model-driven host pilot (Claude Code, A vs B)

**Pilot: 9 matched objectives, one session per condition, run locally (not in CI) under owner
authorization with the existing Claude Code subscription login. No API key or paid API was used.**
The model (`claude-sonnet-5-5`) used either conventional `web_search` + `web_fetch` tools over the same
provider and fetcher (A) or `dre_web_research` (B). Token counts are MEASURED by Claude Code. The cost
figure is Claude Code's ESTIMATE, not billing; the billed cost is UNAVAILABLE. Full method, per-objective
results and metric classes: [HOST_PILOT.md](docs/benchmarks/HOST_PILOT.md).

| Pilot result (9 objectives) | A (conventional tools) | B (DRE) |
|---|---|---|
| Correct answers / grounded citations | 9/9 / 9/9 ([report](benchmarks/reports/host_pilot/)) | 9/9 / 9/9 ([report](benchmarks/reports/host_pilot/)) |
| Expected primary source cited | 8/8 ([report](benchmarks/reports/host_pilot/)) | 5/8 ([report](benchmarks/reports/host_pilot/)) |
| Tool calls / inference rounds, median | 2 / 3 ([report](benchmarks/reports/host_pilot/)) | 1 / 2 ([report](benchmarks/reports/host_pilot/)) |
| Total input tokens, sum (MEASURED) | 122 588 ([report](benchmarks/reports/host_pilot/)) | 111 789, 8.8% lower ([report](benchmarks/reports/host_pilot/)) |
| Cache-creation input / output tokens, sum | 38 073 / 4 631 ([report](benchmarks/reports/host_pilot/)) | 46 451 / 5 033 ([report](benchmarks/reports/host_pilot/)) |
| Tool-result size, median (COMPUTED) | 715 ([report](benchmarks/reports/host_pilot/)) | 1 864 ([report](benchmarks/reports/host_pilot/)) |
| Cost estimate, sum (ESTIMATED, not billing) | $0.207 ([report](benchmarks/reports/host_pilot/)) | $0.243 ([report](benchmarks/reports/host_pilot/)) |

DRE reduced tool calls and rounds, but its evidence packet is larger than what the model chose to read
for simple questions, so the cost estimate was higher. On live questions it cited secondary sources.
Adaptive evidence sizing and a primary-source preference are the v0.2 responses.

#### v0.3 pilot: conventional vs DRE full vs DRE compact

Local, owner-authorized. Claude Code 2.1.337 with `claude-sonnet-5-5` on the subscription login
(`apiKeySource: none`). 6 objectives (3 captured, 3 live) × 3 conditions = 18 sessions, one per
condition. **Not statistically conclusive.** Details and raw records:
[HOST_PILOT_V03.md](docs/benchmarks/HOST_PILOT_V03.md).

| Sum over 6 objectives | A conventional | B DRE full | Bc DRE compact |
|---|---:|---:|---:|
| Correct / primary cited | 6/6 / 6/6 | 6/6 / 5/6 | 6/6 / 5/6 |
| Median calls / rounds | 2 / 3 | 1 / 2 | 1 / 2 |
| Cache-creation input (MEASURED) | 24,369 | 30,083 | 24,002 |
| Total input incl. cache reads (COMPUTED) | 76,909 | 71,644 | 67,558 |
| Cost estimate (ESTIMATED, not billing) | $0.135 | $0.158 | $0.133 |

Compact versus full gave the same answers, citations, calls and rounds, with 20% less cache-creation input ([records](benchmarks/reports/host_pilot_v03), [report](docs/benchmarks/HOST_PILOT_V03.md)). Compact versus conventional was at parity on cache creation and estimated
cost, so **no saving over conventional research is shown**. Two sessions with a second DRE
call, caused by secondary-source evidence, outweighed the encoding gain. Primary-source discovery
remains the main gap (REQ-RANK-005).

#### v0.4 pilot (Bc vs Bcs): not run, blocked

**No v0.4 session has been run.** V04 §30 requires that additional charges be ruled out before
inference. The login is a subscription with no API key, but whether extra usage is enabled on
the account cannot be seen from this environment. The harness is prepared:

- condition `Bcs`;
- three matched `discovery_v1` objectives;
- 6 sessions planned out of the 36 authorized.

The blocker and the design are in [HOST_PILOT_V04.md](docs/benchmarks/HOST_PILOT_V04.md).

#### Fireworks.ai pilot (GLM 5.3 Flash; A vs A8 vs B vs Bc): run on 2026-12-08

This is an owner-authorized benchmark on a second provider
([directive](docs/specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md),
[report](docs/benchmarks/FIREWORKS_PILOT.md),
[records](benchmarks/reports/fireworks_pilot/)). It ran from the development Codespace only,
never in CI. **Fireworks is an optional benchmark provider, not a DRE dependency.**

- **Model:** GPT-OSS 120B is not on Fireworks serverless (HTTP 404). The owner chose GLM 5.3
  Flash.
- **Spend:** 81 sessions and 248 requests; ledger settled **USD 0.088** of the USD 1.00 limit
  (operational limit USD 0.80), with nothing outstanding.
- **Design:** 20 matched objectives on captured fixtures, one session each. A8 is the
  conventional condition with an 8-round cap: plain A (4 rounds) hit its cap 6 times.

| 20 objectives each | A (4 rounds) | A8 (8 rounds) | B DRE full | Bc DRE compact |
|---|---:|---:|---:|---:|
| Correct / primary cited | 10 / 8 | 15 / 12 | 15 / 12 | 15 / 12 |
| Median tool calls / requests | 6 / 4 | 6 / 4 | 1 / 2 | 1 / 2 |
| Input tokens (MEASURED) | 81,716 | 96,404 | 80,951 | 62,137 |
| Output tokens, incl. reasoning (MEASURED) | 13,667 | 16,494 | 22,554 | 20,898 |
| Calculated cost, USD (COMPUTED, not billing) | 0.0133 | 0.0154 | 0.0184 | 0.0156 |

Against the fair baseline A8, DRE was at parity on correctness and citations. It needed far fewer
tool calls and requests.
Input tokens: B −16 %, Bc −35 % ([records](benchmarks/reports/fireworks_pilot/summary.md)).
Output and reasoning tokens: +27–37 % ([records](benchmarks/reports/fireworks_pilot/summary.md)).
Calculated cost: B +19.7 %, Bc +1.3 % ([records](benchmarks/reports/fireworks_pilot/summary.md)).
**No cost saving is shown on this model.**

### Structured 850-case suite (`eval850_v1`) and untouched real-world validation (`realworld_v2`)

The figures below are deterministic replay measurements, not model inference. Source: CI
benchmarks [48201575930](https://github.com/dlroqa/Super/actions/runs/48201575930), with the
engine as on `main` `ff1220b`. Details are in the
[closure report](docs/specifications/V05_RC_MANDATORY_CLOSURE_REPORT.md).

- **eval850_v1:**
  - 784 generated fictional-corpus cases plus the 66 existing scored cases: **850 scored, 0
    invalid**. Of the new cases, 740 are VALID_PASS and 44 VALID_TARGET_MISS.
  - Fact recall 0.928. 9 incorrect COMPLETE, including a question-echo case that is still open.
  - Abstention 112/116. Contradictions kept 0.941. Packet p50 3,252 bytes canonical and 1,817
    compact.
  - The scripted conventional Baseline A recalls 0.901: 1.0 on factual cases, where DRE gets
    0.788, but only 0.123 on long documents.
  - Single-author and synthetic: this is not independent validation.
- **realworld_v2:**
  - 16 objectives, replayed exactly from recorded Wikipedia search results and 110 acquired
    pages.
  - Fact recall 0.714 in both quick and standard mode. 2 incorrect COMPLETE per mode, with
    abstention 2/2.

### Real-world documents (`realworld_v1`)

Fourteen real documents with verified reuse terms are replayed deterministically: IETF RFCs,
Python release notes and PEPs, a W3C Recommendation, and an EIA PDF report and XLSX tables
([report](docs/benchmarks/REAL_WORLD_EVAL.md), [dataset](benchmarks/datasets/realworld_v1/README.md)).
Search is the fixture backend over those documents, not live search.

The evaluation showed weaknesses the synthetic corpora hid: long documents truncated by the
analysis cap, incorrect COMPLETEs from value association, and a real PDF above the default CPU
allowance. A per-stage attribution (`benchmarks/attribute_realworld.py`) located them, and
REG-040–REG-044 corrected them ([ADR-0031](docs/decisions/ADR-0031-real-world-evidence-corrections.md)).
Measured locally on one machine, true `main` (`1372e37`) against the corrective branch,
process isolation ([records](benchmarks/reports/corrective/)):

| realworld_v1 | before | after |
|---|---:|---:|
| Fact recall, quick / standard | 0.379 / 0.431 | 0.621 / 0.672 |
| Held-out only, quick / standard | 0.444 / 0.528 | 0.556 / 0.639 |
| Incorrect COMPLETE per mode | 4 | 0 |
| Abstention on unanswerable | 3/3 | 3/3 |
| Standard backend p50 / CPU p50 ([before](benchmarks/reports/corrective/realworld_before_main/report.json), [after](benchmarks/reports/corrective/realworld_after/report.json)) | 1,712 / 1,990 ms | 1,999 / 2,427 ms |

`discovery_v1` (384 runs) is unchanged case by case. The REG-030 worst case rose from 7.2 s to
7.8 s (bound 12 s). The largest remaining loss is evidence selection (11 of 31 values in quick).
The held-out partition was seen during attribution. See KNOWN_LIMITATIONS.

### PDF and Office extraction (ADR-0022, ADR-0023)

`benchmarks/eval_documents.py` extracts 24 generated reports (2–8 pages, one fact planted on a
known page) and 9 hostile PDFs through isolated workers. It also runs the same text as HTML for
comparison. Validity kind `documents` requires all of these:

- every fact found verbatim on its page;
- every hostile document ending in its expected explicit outcome, with the pool still serving
  afterwards.

CI ([benchmarks run 47666364267](https://github.com/dlroqa/Super/actions/runs/47666364267) on `3cc432f`, Linux, 4 CPUs, 3 reps; `documents` VALID_PASS):

| Metric | Value |
|---|---|
| Fact recall, page attribution ([report](https://github.com/dlroqa/Super/actions/runs/47666364267)) | 1.0, 1.0 (24 reports) |
| Hostile PDFs contained, pool healthy after each ([report](https://github.com/dlroqa/Super/actions/runs/47666364267)) | 9/9 |
| PDF p50 / p95 vs same text as HTML p50 ([report](https://github.com/dlroqa/Super/actions/runs/47666364267)) | 2.4 / 3.7 ms vs 1.3 ms |
| Throughput, worker CPU per page ([report](https://github.com/dlroqa/Super/actions/runs/47666364267)) | 1917 pages/s, 0.48 ms |
| 200 MiB decompression bomb ([report](https://github.com/dlroqa/Super/actions/runs/47666364267)) | `parse_error` at the stream cap in 13 ms |

The fixtures are generated, single-column text, so accuracy on real-world layouts is not measured.

The Office part of the same benchmark covers 24 generated DOCX, XLSX and PPTX files (fact in a
known section, sheet or slide) and 8 hostile Office files: a ZIP bomb, billion laughs, XXE, path
traversal, an encrypted entry, a macro project, a DOCX served as XLSX, and active content.

CI ([benchmarks run 47667560204](https://github.com/dlroqa/Super/actions/runs/47667560204) on `fcf10d6`, Linux, 4 CPUs, 3 reps; `documents` VALID_PASS).
That workflow run concluded **failure**: its five live-discovery reports were INVALID_ENVIRONMENT
(the search provider returned no results) and do not count as evidence. The `documents` report is a
fixture gate and was valid. Run
[47668605412](https://github.com/dlroqa/Super/actions/runs/47668605412) on `160a897` (code identical
to `fcf10d6`) passed every job, live-discovery included:

| Metric | Value |
|---|---|
| Office fact recall, locator accuracy ([report](https://github.com/dlroqa/Super/actions/runs/47667560204)) | 1.0, 1.0 (24 files) |
| Hostile documents contained, PDF and Office ([report](https://github.com/dlroqa/Super/actions/runs/47667560204)) | 17/17 |
| Office extraction p50 ([report](https://github.com/dlroqa/Super/actions/runs/47667560204)) | 0.54 ms |

Parser security validation (V05 §20) is recorded in
[DOCUMENT_FORMATS.md](docs/architecture/DOCUMENT_FORMATS.md). It covers the supported-format
matrix, the limits, coverage for each threat, bounded deterministic fuzzing (about 3,000 cases
in each CI unit run; REG-032 fixed three OOXML exceptions that escaped as raw errors) and the
measured CPU-heavy HTML case.

The same run's PDF timings ([report](https://github.com/dlroqa/Super/actions/runs/47667560204)) are
slower than in run 47666364267 for the same code. Both are shared runners, so this is treated as
runner variance. Office fixtures are
minimal generated packages; files produced by real Office applications are not measured.

### Load and reliability test (REST, fixture backend)

`benchmarks/run_load_test.py` starts the real REST server on loopback with the fixture backend
and authenticated test clients. Their tokens are random per run and never written to the report.
It runs 11 checks:

- authentication;
- per-client cache-scope isolation;
- per-client concurrency, rate limit and daily quota;
- global admission cap;
- release of the slot when a client disconnects;
- graceful shutdown with calls in flight;
- memory growth over rounds of cold calls;
- throughput, latency, error rate, CPU and RSS under 8 concurrent workers.

It runs in the label-gated `load-test` job of the `benchmarks` workflow. A missing or failed
check fails the validity gate. It is a bounded workload on one runner, **not a production
capacity estimate**.

CI run on `a509617` (4 CPUs): 11/11 checks passed, 160 calls, 0 errors, 86 rps, p50 49 ms, p95 241 ms ([benchmarks run](https://github.com/dlroqa/Super/actions/runs/47656700932)).

- Memory: +1.7 MB RSS over 160 cold calls.
- Shutdown: 8/8 in-flight calls completed, exit 0.

### Process-isolated extraction (ADR-0021)

`benchmarks/eval_isolation.py` compares the thread path and the isolated path on every HTML
fixture document (75), checking parity, start-up, latency, CPU, RSS, cancellation, replacement
and the hard CPU kill. Validity kind `isolation` gates it in the fixture benchmark job: there must
be no parity mismatch, the hard CPU kill must work where it is claimed, and the overhead is
bounded in `benchmarks/validity_spec.json`.

CI ([benchmarks run 47664979600](https://github.com/dlroqa/Super/actions/runs/47664979600) on `73763a8`, Linux, 4 CPUs, 75 documents x 5 reps, 2 workers; `isolation` VALID_PASS):

| Metric | Thread path | Isolated path |
|---|---:|---|
| Per-document p50 / p95 ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | 1.76 / 2.31 ms | 1.78 / 2.28 ms |
| Parity mismatches ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | | 0 / 75 |
| Cold worker start ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | | 310 ms |
| Worker peak RSS ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | | 63.6 MB |
| Cancel until worker reaped ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | | 4.4 ms |
| Hard CPU kill of a 1 s allowance ([report](https://github.com/dlroqa/Super/actions/runs/47664979600)) | not possible | `cpu_limit` at 1972 ms |

## GitHub Actions

| Workflow | Trigger | Jobs |
|---|---|---|
| `ci` | push, PR | format/lint/types; unit (Linux py3.11–3.13, macOS, Windows); integration; mcp-compliance; host-interop (MCP Inspector CLI); security (pip-audit, bandit, tests); shared-limits (Valkey service); build (wheel/sdist + clean install smoke); release-mechanics (two clean builds byte-identical, metadata, CycloneDX SBOM from `uv.lock`, checksums, hash-locked clean install; no upload); container (build + smoke). No job uploads built distributions |
| `documentation` | push, PR, weekly | markdown lint, offline links, Mermaid render, contract/status consistency, README examples; external links weekly |
| `benchmarks` | manual; PR label `run-benchmarks` (same-repo PRs only) | fixture benchmark, live SearXNG benchmark and REST load test (fixture backend) report artifacts; SearXNG probe and validity gate (ADR-0014): the job fails unless every report is VALID_PASS or VALID_TARGET_MISS |
| `live-integration` | manual; PR label `run-live` (same-repo PRs only) | private SearXNG container: search, grounded evidence, deadlines, cache freshness, serialized size, MCP over HTTP incl. cancellation, provider outage/recovery; `docker compose` stack with bearer auth |
| `release` | tag / manual | the release-mechanics checks plus a hash-locked clean install; read-only token, no upload, no publishing (enforced by `scripts/check_docs.py`). Owner-dispatched once on `main` `3b68b1b`: [run 48540038921](https://github.com/dlroqa/Super/actions/runs/48540038921) passed (REQ-GOV-001 VERIFIED). The agent token cannot dispatch it (HTTP 403) |

## Repository structure

```text
config/                 YAML defaults (budgets, providers, ranking, cache, security)
src/dre/                contracts, config, orchestration, query, budget, providers, retrieval,
                        ranking, evidence, isolation, compression, cache, security, telemetry,
                        transports, cli
tests/                  unit, integration, mcp_compliance, security, regression, load, live, fixtures
benchmarks/             datasets, runner, reports
docs/specifications/    handoff specs, requirements, traceability, plan, status, limitations, deviations
docs/architecture/      system architecture, threat model, Mermaid diagrams
docs/decisions/         ADRs
docs/integration/       MCP hosts, SearXNG, deployment
deploy/searxng/         SearXNG settings
scripts/                documentation and traceability tooling
```

## Roadmap

v0.1 (merged pre-release): CI, live SearXNG run, fixture and live benchmark reports, simulated
Baseline A. v0.2 (merged): model-driven host pilot, recall fixes (REG-015), adaptive evidence sizing,
primary-source signal, access-control review. v0.3 (merged): benchmark validity, compact evidence,
cooperative CPU budget, load test, telemetry, security review. v0.4 (merged): source-discovery
experiments, process-isolated extraction, opt-in PDF and Office extraction, ranking calibration and
security review. v0.5 (in development, feature freeze): close the outstanding mandatory requirements
in the [readiness register](docs/specifications/V1_READINESS.md), namely remote OAuth/OIDC
authorization, shared resource controls, a strict Linux execution profile with a parser sandbox, and
release mechanics verified without publishing. Phase 5 optional capabilities need measured benefit. v1.0: Phase 6
production security/reliability and Phase 7 release with every mandatory requirement verified.
Details: [IMPLEMENTATION_PLAN.md](docs/specifications/IMPLEMENTATION_PLAN.md).

## Known limitations

Summary (full list: [KNOWN_LIMITATIONS.md](docs/specifications/KNOWN_LIMITATIONS.md)): live provider
access and Compose verified only by the label-gated live workflow; no LICENSE yet; heuristic coverage; estimated token counts; static HTML/text
extraction only (no JavaScript; PDF and DOCX/XLSX/PPTX opt-in with isolation; no OCR, no legacy Office); no semantic ranking; foundational auth only — do not expose
publicly; backend benchmarks use a 10-case fixture suite and an 8-objective live suite; host inference was
measured only in a 9-objective local pilot, where the evidence packet was too large for simple
questions and live answers cited secondary sources; the creator-question signal (REG-015), the
rule that absence statements and question echoes do not resolve a fact (REG-025) and the brand
subject rule (REG-026) are English-only heuristics; ranking weights are uncalibrated defaults
(a synthetic calibration did not justify a change, ADR-0024); the request CPU budget is cooperative (a running parse finishes within its own allowance; in
`off` it is not interrupted at all). Default
process isolation adds hard CPU limits on Linux (on macOS they fired late or not at all on CI runners, so the wall-clock kill is the bound there) and hard memory limits on Linux only; the
system-call filter exists on Linux x86_64/aarch64 only, and strict mode is refused elsewhere. In
`strict`, a container OOM can kill the service just after the worker (REG-039, open). The
850-case suite is generated and single-author, and the only untouched real-world set has 16
objectives from one source.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the PR checklist. README updates accompany every relevant
change.

## License and acknowledgments

**No license has been chosen yet** (owner decision pending); until then no rights are granted beyond
viewing. Built on the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[Trafilatura](https://github.com/adbar/trafilatura), [SearXNG](https://github.com/searxng/searxng),
httpx, Pydantic, AnyIO, Starlette and Uvicorn.
