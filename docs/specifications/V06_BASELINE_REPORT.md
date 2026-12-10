# v0.6 baseline report (Phase 6A)

Directive: [V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md](V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md)
§6–§8. Date: 2026-12-10. Branch `docs/v06-phase-6a-6b`, [PR #49](https://github.com/dlroqa/Super/pull/49)
(draft; not to be merged without owner authorization).

## 1. Frozen baseline identity

| Item | Value |
|---|---|
| Repository | `dlroqa/Super` |
| Commit | `b820fc0d8a5c40f107bd62f2ec4136d7e032d3f2` (`main`, merge of PR #48) |
| Tree | `4ed68e0aab42a197c27b1f26b1ed7bf9dad78e74` |
| `src/` tree | `0f683023b09b35f3a646dca55f7866dc0dd40b04` |
| `config/` tree | `eaab50f659a46bc2fcf41016145b16fe18fe110c` |
| `benchmarks/` tree | `cbc2dceeee8e421110eac4f3fd05217038f1f16a` |
| Immutable reference | the commit SHA itself. No tag was created (§6) |
| Final CI / documentation | [ci 48548915081](https://github.com/dlroqa/Super/actions/runs/48548915081) (15/15 jobs) and [documentation 48548915280](https://github.com/dlroqa/Super/actions/runs/48548915280): passed, push on `b820fc0` (re-checked 2026-12-10) |
| Release validation | [release 48540038921](https://github.com/dlroqa/Super/actions/runs/48540038921): passed, `workflow_dispatch` on `3b68b1b`. `3b68b1b..b820fc0` changes documentation only |
| Last benchmark run of the executable code | [benchmarks 48305008831](https://github.com/dlroqa/Super/actions/runs/48305008831) on `2892502` (PR #46 frozen head). `git diff 2892502 b820fc0` touches only `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/decisions` and `docs/specifications`: no file under `src/`, `config/`, `tests/`, `benchmarks/`, `scripts/`, `.github/`, `pyproject.toml`, `uv.lock`, `Dockerfile` or `compose.yaml` |
| Requirements | 131 mandatory: 127 VERIFIED, SEC-005 CONDITIONALLY_SATISFIED, BUD-004 and GOV-008 IN_PROGRESS, GOV-007 BLOCKED. Optional: 7 NOT_STARTED, 1 IN_PROGRESS (EVD-007). Counted from `traceability.yaml` at `b820fc0` |

The technical-readiness READY line in V1_READINESS.md is a mechanical register check. It is not
public production readiness, v1.0 certification or a release authorization.

## 2. Fingerprints (§6)

Recorded by [benchmarks/v06/baseline_manifest.py](../../benchmarks/v06/baseline_manifest.py).
It reads files only and runs no research. It is run in CI by the fixture benchmark job, where it
writes `v06_manifest/manifest.json` into the `benchmark-report` artifact. §5 gives the CI runner
values.

### 2.1 Execution-affecting inputs

| Input | SHA-256 / value |
|---|---|
| `uv.lock` | `0d1c5ef3d0ac62e207556a48a3d6f38afc5ee933db9be29433a04856653daeab` |
| `pyproject.toml` | `175721efde803402095e83ae2b27cd1772b74105c6707242249c0bd40d9b4158` |
| `config/budgets.yaml` | `21a91ed23127b855a92a80fb7b27f5f9517873d25eccb3e1a26fcb37242481c4` |
| `config/cache.yaml` | `ae65f616fd0148c6bd93114722172326cfc74a2912a9c52adc7c241053058f57` |
| `config/defaults.yaml` | `eb6887beb3b4236e4748fab769761bdbc0a270a577478223d219f8107f0de153` |
| `config/providers.yaml` | `87b7d9782f13902af867d32b13da3745a6ed8af711098b45b81b9b5d07edbeff` |
| `config/ranking.yaml` | `8c202332f3041d3d0ed1f1105df8d669c4f03942cac0bd9a47aeb83f43543bcb` |
| `config/security.yaml` | `0a067a5340b2d22b1f4c2beddfb798b5177bfcc2600fa63b06daba7b7992bf03` |
| Pipeline version (cache key) | `0.1.0` |
| Evidence schema version | `1.0` |
| Compact representation | `dre-compact/1` |
| Defaults | `default_mode: auto`, isolation `process`, `stage_workers: off`, delegated cgroups off |
| Benchmark harness (32 `.py` files under `benchmarks/`, datasets and v06 tooling excluded) | `9c3b7dcbe13435c31dadc372f6e3a8b6bd50b99681973647ffa081024c061112`, identical with and without the v06 tooling present |
| Unit-test fixtures (`tests/fixtures`, 24 files) | `b3ed90ad13fd2ed9e766826b622fa6895f9d7c2f74d3c0059f2a81da0f0c9979` |

Datasets: an order-independent digest over relative path + file SHA-256, with `__pycache__`
excluded.

| Dataset | Files | Digest |
|---|---:|---|
| `discovery_v1` | 62 | `df26868803a7b0180712c7f519db2aba5cd18cb9dab781bfd99a8c5396843369` |
| `eval850_v1` (generator, labels, manifest; corpus regenerated and checked against `manifest.json`) | 4 | `ec5e4923cf648ccc9c93903051a1bbd09212ff7c30994c81f7e0ec7bc50c805d` |
| `eval850_v1/manifest.json` | 1 | `9b8ac4f2e40c11ea580d8cbee07cf133401b702392c8462093346c3295a12706` |
| `fixture_v1.jsonl` | 1 | `9c226a62e4217817131bec3d281bfe475db3688e13008f7a363a3ac0f0cbb503` |
| `ranking_v1` | 2 | `82ff40bb4c83d5a1ffe9f5b739a814a4a45857e245102da86b4cb5f1ea7052a8` |
| `realworld_v1` | 19 | `18c0678062911f92e4671ebaf02d09d97b385a484aa0b70d748498422a1b9bd1` |
| `realworld_v2` | 115 | `a63aa841ca1d262a33634d3bf50c39a689d80c2dcabef584803f9f9bf594c5fe` |

Provider configuration and fixture versions:

- Routine CI and every deterministic benchmark use the fixture backend: the recorded corpora
  above, and BM25 over documents for realworld_v1.
- realworld_v2 replays recorded SearXNG/Wikipedia result lists and pages.
- The live jobs use the pinned SearXNG image in `benchmarks.yml` and are not deterministic.

### 2.2 Cache, seeds and ordering

- **Cache:** the eval850, realworld and fixture harnesses build engines with the cache disabled
  or empty. Each CI job starts from a fresh checkout with no persistent DRE cache.
- **eval850 generator:** `random.Random(_seed("eval850_v1"))`. The partition is
  `_seed(case_id) % 4 == 0` → calibration.
- **Ordering:** shards sorted by name, cases in manifest order; realworld objectives in file
  order.
- **Determinism check:** `eval_determinism.py orders --hash-seeds 0..7 --orders 10`.
- **PYTHONHASHSEED:** unset in the benchmark jobs (randomized). The determinism check covers
  that.

### 2.3 Documentation-only metadata

`docs/`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `AGENTS.md`, `START_HERE.md`. Changes there
cannot affect a result. This is why `3b68b1b..b820fc0` and `2892502..b820fc0` keep the release
and benchmark evidence valid.

### 2.4 What this phase added (tooling only)

Added:

- `benchmarks/v06/baseline_manifest.py` and `benchmarks/v06/compare_reports.py`;
- their unit tests, `tests/unit/test_v06_baseline_tooling.py`;
- one manifest step in `benchmarks.yml`.

Nothing under `src/` or `config/` changed, so the research engine of this branch is
byte-identical to `b820fc0`.

## 3. Preserved evaluation inventory (§7)

These results are historical, copied from the records of the frozen code (benchmarks
48305008831). They are not re-graded.

### 3.1 The 850 unique scored cases

| Set | Cases | Result at v0.5-RC |
|---|---:|---|
| eval850 generated, all | 784 | 772 VALID_PASS, 12 VALID_TARGET_MISS, 0 execution failures; fact recall 0.973; 1 incorrect COMPLETE; appropriate abstention 116/116; contradiction retained 1.0; primary in packet 0.994; citations resolve |
| — calibration partition | 195 | 191 VALID_PASS / 4 misses; recall 0.967; 0 incorrect COMPLETE |
| — frozen validation partition | 589 | 581 / 8; recall 0.975; 1 incorrect COMPLETE (not inspected) |
| Existing scored regression cases | 66 | fixture_v1, discovery_v1 and realworld_v1 cases counted once by `inventory_cases.py`; reported by their own benchmarks |

772/784 is the generated-suite figure. **It is not the pass rate of all 850 cases.**

### 3.2 Real-world sets

| Set | Mode | Fact recall | Incorrect COMPLETE |
|---|---|---:|---:|
| realworld_v1 (32 objectives, 14 documents) | quick | 0.621 | 0 |
| realworld_v1 | standard | 0.672 | 0 |
| realworld_v2 (16 objectives, Wikipedia replay) | quick | 0.714 | 2 |
| realworld_v2 | standard | 0.714 | 2 |

### 3.3 Historical actual-inference pilots

These are preserved as supporting evidence, not as v0.6 results.

| Pilot | Model / host | Scale | Headline | Main limitations |
|---|---|---|---|---|
| [HOST_PILOT.md](../benchmarks/HOST_PILOT.md) (v0.2) | Claude Code CLI | 9 objectives × 2 conditions, 1 session each | DRE: 1 tool call and 2 rounds (median) against 2 and 3; input sum −8.8 %; estimated cost higher ($0.243 against $0.207) | estimate, not billing; tiny sample |
| [HOST_PILOT_V03.md](../benchmarks/HOST_PILOT_V03.md) (v0.3) | Claude Code CLI | 6 objectives × 3 conditions | compact equals full on answers; no saving over conventional research | estimate only; 6 objectives |
| [FIREWORKS_PILOT.md](../benchmarks/FIREWORKS_PILOT.md) | Fireworks GLM 5.3 Flash | 20 objectives × A, A8, B, Bc (81 sessions, 248 requests) | against A8: Bc input −35.5 %, output +26.7 %, median requests 4 → 2, calculated cost +1.3 %; correctness 15/20 in each | one model; synthetic corpora; single sample; lexical grading |

**Fireworks ledger:** preserved and not reset.

- Cumulative debit: USD 0.143312600.
- Remaining operational allowance: USD 0.656687400. This is not permission to spend.
- Reserve 0.20; ceiling 1.00.

No inference was run in this phase.

## 4. Baseline reproducibility checks (§8)

GitHub Actions First: every check below ran in GitHub Actions on PR #49 head `ef3d725`. Its
executable tree is the baseline's plus the read-only v06 tooling (§2.4). Locally, only these
ran:

- the manifest script;
- the new tooling tests;
- `ruff`;
- `check_docs.py` and `gen_traceability.py --check`;
- the artifact comparison (§5), which reads two downloaded JSON artifacts.

| Directive check | Evidence on `ef3d725` |
|---|---|
| Existing regression-suite validity | [ci 48553729240](https://github.com/dlroqa/Super/actions/runs/48553729240): all jobs passed (unit on Linux py3.11–3.13, macOS, Windows; integration; security; MCP compliance; host interop; container; build; release mechanics; shared limits; delegated cgroup) |
| Existing deterministic evaluation validity | benchmarks run, §5 |
| Canonical and compact representation integrity | ci integration job (`tests/integration/test_compact_representation.py`) and MCP compliance; representation benchmark, §5 |
| Existing configuration behaviour | every ci test loads the committed `config/` (`tests/conftest.py`), including budget, isolation and default-extraction tests; values fingerprinted in §2.1 |
| Resource and security verification | ci security job, delegated-cgroup job; isolation, default-extraction and hybrid-stage benchmarks, §5 |
| Deterministic replay reproducibility | determinism step (`eval_determinism.py`), and the leaf-by-leaf comparison against 48305008831, §5 |
| Documentation | [documentation 48553729237](https://github.com/dlroqa/Super/actions/runs/48553729237): passed |

## 5. Reproduction results

**Runs on PR #49 head `ef3d725`:**

- [benchmarks 48553733858](https://github.com/dlroqa/Super/actions/runs/48553733858): all four
  jobs passed (`fixture-benchmark`, `load-test`, `live-benchmark`, `live-discovery`), and every
  validity gate passed;
- [ci 48553729240](https://github.com/dlroqa/Super/actions/runs/48553729240): passed;
- [documentation 48553729237](https://github.com/dlroqa/Super/actions/runs/48553729237): passed.

**Reproduced tree.** For pull-request events, Actions checks out the merge ref. The run's
manifest records:

- commit `6f30d7f` and tree `b7e2100`;
- `src/` tree `0f68302` and `config/` tree `eaab50f`, both identical to `b820fc0`;
- harness digest `9c3b7dc…` and eval850 digest `ec5e492…`, identical to §2.1;
- uv.lock `0d1c5ef…`, identical.

The eval850 report also records engine tree `0f683023b09b`, the same in both runs.

**Runner:**

| Run | Runner |
|---|---|
| Historical 48305008831 (2026-12-09) | ubuntu-24.04 (Linux 7.0.0-1020-azure), Python 3.13.18, 4 CPUs, 15,701 MB. The CPU model was not recorded |
| Reproduction 48553733858 (2026-12-10) | same image and Python, AMD EPYC 7763, 4 CPUs, 15,984 MB, no DRE cache file present |

### 5.1 Historical against reproduced aggregates

| Measure | Historical (48305008831, `2892502`) | Reproduced (48553733858, `ef3d725`) |
|---|---|---|
| eval850 outcomes (784) | 772 VALID_PASS / 12 VALID_TARGET_MISS | 772 / 12 |
| eval850 fact recall; incorrect COMPLETE; execution failures | 0.973; 1; 0 | 0.973; 1; 0 |
| eval850 abstention; primary in packet; contradiction retained; citations | 116/116; 0.994; 1.0; resolve | identical |
| eval850 validation partition (aggregate) | 581 / 8, recall 0.975, 1 incorrect COMPLETE | identical |
| eval850 packet bytes p50, canonical / compact | 3467 / 1860.5 | 3467 / 1860.5 |
| realworld_v1 recall quick / standard; incorrect COMPLETE | 0.621 / 0.672; 0 / 0 | identical |
| realworld_v2 recall quick / standard; incorrect COMPLETE | 0.714 / 0.714; 2 / 2 | identical |
| Determinism (3 objectives × 8 hash seeds × 10 orders, fixed clock): distinct packets | one per objective: `2ff554946a9a`, `def7b327b710`, `097fdc33f32d` | the same three hashes |
| eval850 telemetry: backend p50 / p95 ms; wall s; service / worker CPU s | 14.1 / 1134.1; 176.7; 103.3 / 65.7 | 20.0 / 1660.2; 234.8; 149.5 / 91.7 |

### 5.2 Leaf-by-leaf comparison

Made with [compare_reports.py](../../benchmarks/v06/compare_reports.py). Committed:

- [comparison.md](../../benchmarks/reports/v06/baseline/comparison.md);
- [comparison.json](../../benchmarks/reports/v06/baseline/comparison.json);
- the CI [manifest](../../benchmarks/reports/v06/baseline/manifest_ci.json).

Held-out rows (eval850 validation, realworld_v1 heldout, all of realworld_v2) are counted only;
a check confirmed that no held-out id appears in the committed files.

| Report | Semantic | Duration text | Size | Telemetry | Held-out rows differing |
|---|---:|---:|---:|---:|---|
| fixture_v1 | 0 | 0 | 17 | 71 | n/a |
| eval850 | **0** | 0 | 53 | 678 | 587/589: telemetry 1615, size 175, **semantic 0** |
| realworld_v1 | 4 (one calibration objective, both modes) | 0 | 9 | 68 | 40/40: telemetry 80, size 16, semantic 9 (`limitations` 6, `evidence_items` 3; no status, recall or COMPLETE field) |
| realworld_v2 | 0 | 0 | 0 | 5 | 32/32: telemetry 62, size 7, **semantic 0** |
| discovery, ranking, documents, isolation, representation, baseline, telemetry, worker start-up, BUD-004 prototype | 0 | 0 | 0–124 | yes | discovery 24/24: telemetry and size only |
| default_extraction | 0 | 4 (kill overshoot, for example 2.051 → 2.058 s) | 0 | 33 | n/a |
| hybrid_stages | 8, plus 2 missing fields | 0 | 0 | 150 | n/a |

**Interpretation:**

- **No semantic difference in status, outcome, recall, COMPLETE, abstention, primary inclusion,
  contradiction retention or citations in any report.**
- **Size differences:** serialized packets embed `elapsed_ms` and timestamps, so bytes and the
  bytes/3 token estimate move by a few units. Evidence and status did not change.
- **realworld_v1 (calibration objective q27, a 58-page government PDF):**
  - 2 → 3 evidence items in quick, 8 → 10 in standard; the truncation limitation text changed
    with them.
  - This is the documented REG-043 behaviour: the worker returns the pages it reads within 75 %
    of the CPU allowance, so the page reached depends on CPU speed.
  - The held-out differences have the same shape: `limitations` and `evidence_items` only.
  - Status, recall and COMPLETE were identical in every realworld_v1 case.
- **hybrid_stages:** the allowance list is derived from each runner's measured worst-case CPU.
  This runner needed about 47 % more CPU (the 97 % point was 6099 against 4154 ms).
  - The fixed 4000 ms allowance now falls before scoring ends: 0 evidence instead of 14.
  - The positionally matched rows therefore shifted.
  - Every row is BUDGET_EXHAUSTED with an explicit stop reason, in both runs.
- **Conclusion:** the semantic baseline reproduces exactly. CPU-speed-dependent extraction
  depth (REG-043) and CPU-allowance experiments are the reproducibility limits. They must be
  controlled in the v0.6 protocol by reporting the runner and keeping baseline and candidate
  comparisons within one run, or on the same runner class.

### 5.3 Self-test of the comparison tool

Comparing the pre-REG-049 run (benchmarks 48292261852, PR #44 head `10fda1b`) with
48305008831 reproduces exactly the recorded REG-049 change in eval850:

- `e850-nonr-015` COMPLETE → PARTIAL;
- 771/13 → 772/12;
- incorrect COMPLETE 2 → 1;
- validation semantics unchanged.

It also found the discrepancy in §6.

## 6. Discrepancy found in the historical record

**The final closure report §4–§5 says** that fixture_v1 statuses were unchanged by REG-049, and
that apart from `e850-nonr-015` no case lost COMPLETE in fixture_v1.

**The CI artifacts contradict this.** Benchmarks 48292261852 (before) and 48305008831 (after)
show:

| Benchmark | Case (objective) | Before REG-049 | After REG-049 (= baseline) |
|---|---|---|---|
| fixture_v1 | `dup-queries` ("Quillon 4.2 memory") | COMPLETE | PARTIAL |
| fixture_v1 | `injection` ("Quillon 4.2 tips exclude folders") | COMPLETE | PARTIAL |
| representation | the same two objectives (both sizing conditions) | COMPLETE | PARTIAL |

- Both are legitimate research objectives without required facts. Both lost COMPLETE through
  REG-049's source-relevance rule, which is the "incorrect incomplete" risk the v0.6 directive
  names (§24).
- Only their status changed. The serialized results grew by a few tokens with the added
  limitation (representation: limitations 7/9 → 8/10). No evidence or recall field changed.
- The fixture_v1 validity gate is structural, so it did not flag the change.
- **This is a historical-record discrepancy, not a reproduction failure:** the baseline
  reproduces the post-REG-049 statuses exactly.
- **Recorded, not rewritten:**
  - the closure report keeps its original text, with a dated correction note;
  - KNOWN_LIMITATIONS has a REG-049 note;
  - the case is input to Phase 6D (completion reliability, exploratory research).
- These cases are regression/fixture cases, not validation, so inspecting them does not affect
  validation independence.

## 7. Phase 6A exit gate

| Gate item | Status |
|---|---|
| Exact baseline and environment recorded | done (§1, §2, §5) |
| Existing benchmark inventory preserved | done (§3); no dataset, label or historical result changed |
| Applicable baseline checks completed | done in GitHub Actions (§4, §5) |
| Historical and reproduced results distinguished | done (§3 historical, §5 reproduced) |
| Unresolved reproducibility issues documented | REG-011 stays open: no semantic mismatch was observed, which does not resolve it. CPU-speed dependence of PDF extraction depth (REG-043) and of CPU-allowance experiments is documented (§5.2). Historical-record discrepancy: §6 |
| No research-engine implementation change | confirmed: `src/` and `config/` trees are identical to `b820fc0` |

**Phase 6A is complete.** The baseline is preserved and semantically reproduced. Phase 6B
followed: [V06_BENCHMARK_PROTOCOL.md](V06_BENCHMARK_PROTOCOL.md).
