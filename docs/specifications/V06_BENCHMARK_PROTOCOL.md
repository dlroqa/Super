# v0.6 benchmark protocol (Phase 6B)

Directive: [V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md](V06_RESEARCH_RELIABILITY_MASTER_DIRECTIVE.md)
§9–§18 and §35. Baseline: [V06_BASELINE_REPORT.md](V06_BASELINE_REPORT.md) (`b820fc0`).

**Status: PROPOSED, awaiting owner approval (Phase 6B exit gate).**

- Nothing in this protocol is frozen until the owner approves it.
- Approval of this protocol does not authorize any actual inference (§18). Inference needs the
  separate authorization requested in §10.
- No new corpus objective, label or snapshot exists yet. §4.6 explains why the corpus is built
  only after the design is approved, and how its manifests are frozen before any engine run.

## 1. Questions the benchmark must answer

| # | Question | Layer | Arms |
|---|---|---|---|
| Q1 | Does the engine's evidence contain the facts an objective needs, on real-world material? | deterministic | B (engine) |
| Q2 | Does COMPLETE mean the evidence is sufficient (no incorrect COMPLETE), without needless PARTIAL? | deterministic | B |
| Q3 | Is the final answer of a primary model at least as good with Super as with conventional research? | inference | A, A-opt, B, Bc |
| Q4 | Does Super reduce primary-model input, total tokens, tool calls, rounds, latency and cost? | inference | A, A-opt, B, Bc |
| Q5 | Does a v0.6 candidate improve on the `b820fc0` baseline without regressions? | both | baseline vs candidate |

Q1, Q2 and the deterministic part of Q5 can be answered in GitHub Actions without inference.
Q3, Q4 and the inference part of Q5 need actual inference. Without it they stay NOT_RUN.

## 2. Comparison arms (§9)

All arms use the same primary model, model version, reasoning setting (provider default, sent
identically), system instructions, answer format, objective text, `max_tokens`, deadline and
evaluation rubric. Each arm gets equivalent tool *functionality*, not identical tool syntax.

| Arm | Model-visible tools | Evidence the model sees | Per-session limits |
|---|---|---|---|
| A: conventional | `web_search(query, count≤10)`, `web_fetch(url, start_index, max_length≤10000)` (existing [conventional_tools.py](../../benchmarks/host_pilot/conventional_tools.py)) | search snippets and fetched page text, chosen by the model | 8 inference rounds, ≤4 parallel tool calls per round; total searches and fetches capped by the budget cell (§3) |
| A-opt: optimized conventional | `web_search_many(queries≤6)`, `web_fetch_many(urls≤6, max_chars_each)`: batched forms of the same functions (new benchmark-only code) | same as A; per-fetch size set to the cell's evidence allowance divided by its fetch cap | same as A |
| B: Super canonical | `dre_web_research` (public contract, `representation: full`) | one canonical evidence packet per call | 4 rounds; each call is bounded by its profile |
| Bc: Super compact | `dre_web_research` (`representation: compact`, `dre-compact/1`) | one compact packet per call | same as B |
| C: hybrid with auxiliary models | none | none | **NOT RUN**: conditional, not authorized (§9). No auxiliary model is installed or activated |

Rules:

- **Round limits.** The A cap is 8, not 4. In the Fireworks pilot, a 4-round cap made 6 of 20
  A sessions run out of budget, which handicapped A (FIREWORKS_PILOT.md "A8"). B and Bc are
  capped at 4 because one call already performs a whole research cycle. A session that reaches
  its cap is recorded as `budget_exhausted` and stays in every all-attempt figure.
- **One representation.** B and Bc deliver exactly one model-visible representation: the MCP
  text content *or* the structured result, never both (MASTER "Avoid injecting both"). The
  harness records the bytes the model actually received per tool result, and a session where
  both were delivered is INVALID.
- **No privileged information.** No arm receives URLs, reference answers, required-fact lists or
  source hints. B and Bc send `objective` only (the model may add `queries`, `mode` and
  `required_facts` itself, as any host may). Source hints stay an engine-internal experiment and
  are off.
- **Counting.** The harness counts four separate quantities:
  - host tool calls (model-issued);
  - Super research queries;
  - upstream provider requests (search and fetch, recorded by the backend);
  - metasearch fan-out (recorded only when a live SearXNG is used; NOT MEASURED on replay).

  Internal deterministic backend operations are never counted as primary-model tool calls.
- **Equivalent source access.** All four arms query the same snapshot pool through the same
  search provider and the same SSRF-guarded fetcher (§4.4). The only differences are who plans,
  ranks, extracts and packs: the model in A and A-opt, the engine in B and Bc.

## 3. Budget cells: matched-resource and quality-matched comparisons (§10)

The budget grid is fixed now, before any held-out outcome is seen. It is not changed afterwards.

| Cell | Super profile (B, Bc) | A / A-opt cap per session (searches / fetches / tool-result characters the model may read) |
|---|---|---|
| Q (quick) | `quick`: 1 query, 3 fetches, 1000 evidence tokens per call | 2 / 6 / 24,000 |
| S (standard) | `standard`: 3 queries, 8 fetches, 3000 evidence tokens per call | 6 / 16 / 72,000 |
| D (deep) | `deep`: 6 queries, 20 fetches, 8000 evidence tokens per call | 12 / 40 / 192,000 |

The A caps equal what Super may spend over two calls (the median B session in the Fireworks
pilot made 1–2 calls). The characters cap is about 3 characters per evidence token × 8 for
whole-page reading.

- **Primary matched-resource comparison:** cell S for every arm.
- **Quality-matched comparison:** for each arm, the cheapest cell (Q → S → D) whose correctness
  is within the non-inferiority margin of the best arm. It is run only where inference is
  authorized for more than one cell (§10 Option II). Otherwise it is NOT_RUN.
- **Deterministic layer:** B runs at `auto` (the default), and also at Q, S and D, on every
  objective.

## 4. Workload: the new v0.6 corpus (§11–§13)

### 4.1 Size and partitions

The proposed sizes follow the directive's minimums. Nothing is reduced.

| Partition | Objectives | Real-world grounded | Generated (fictional) | Use |
|---|---:|---:|---:|---|
| `v06-calibration` | 120 | ≥ 60 | ≤ 60 | development; may be inspected case by case in 6D/6E |
| `v06-validation` | 120 | **≥ 84** (directive minimum 80) | ≤ 36 | read in aggregate only; one final comparison after the freeze |
| `v06-adversarial` | 60 | 0–20 | ≥ 40 | separate controlled failure-mode supplement; reported separately |

Validation minimums (categories may overlap; membership is recorded per objective):

| Category | Validation minimum |
|---|---:|
| Legitimate exploratory or open-ended research (no required fact; the reference is a rubric of points) | 30 |
| Unanswerable or non-research objectives | 30 (at least 12 of each) |
| Closely related wrong-entity, wrong-version or wrong-subject evidence present in the pool | 20 |
| Simple factual; numerical and unit-sensitive; dates, versions and freshness; multi-source synthesis; technical documentation; comparisons; contradictory claims; long documents; primary-source preference; budget exhaustion and partial retrieval | ≥ 5 each |

Calibration has the same category floors, at the same proportions. The adversarial supplement
covers prompt injection in pages, redirects and SSRF bait (replayed, never live), oversized and
malformed documents, duplicate and syndicated copies, deadline and budget exhaustion, and
concurrency.

### 4.2 Independence and leakage controls

- **Split unit.** Objectives are split by *scenario family* and *source family*, not by row. A
  scenario family is one underlying question and all its paraphrases. A source family is one
  publisher or origin, for example `rfc-editor.org`, `nist.gov` or one Wikipedia article and
  its translations. A family is entirely in one partition. The assignment is a SHA-256 of the
  family id, so nobody chooses it.
- **No inflation.** At most 2 objectives per scenario family, and at most 8 per source family in
  a partition. Paraphrases count once for coverage.
- **Difficulty.** Each objective records a difficulty level (1–3) from structural features set
  before any engine run: primary source rank in the recorded search, number of sources needed,
  and document length. Results are reported by level.
- **Ordering.** Objectives and answer requirements are written and committed (hash recorded)
  *before* their evidence is acquired, wherever possible. Labels are then checked against the
  acquired text. A value that does not occur is reported as INVALID_LABEL and fixed only by the
  documented label procedure, before any engine run. They are never edited after an engine run.
- **No overlap with old suites.** No objective, entity or source document from eval850,
  discovery_v1, ranking_v1, realworld_v1 or realworld_v2 is reused. The build script checks this.
- **Freeze.** Labels, rubric, manifests and partition assignment are committed with their hashes
  before any engine or inference run on the corpus (§13). `--only` refuses validation ids, as
  eval850 does.
- **Inference arms** never see reference answers, required-fact labels or rubric points.

### 4.3 Lawful sources (§12)

Candidate source families. Each family's terms and robots.txt are re-checked at acquisition and
recorded in the manifest; a family that does not permit it is dropped and replaced, with a
record of why.

| Source family | Basis for retention and redistribution in this repository | Notes |
|---|---|---|
| IETF RFCs (rfc-editor.org) | IETF Trust Legal Provisions allow reproduction of RFCs in full | technical, versions, numerics; strong primary sources |
| US federal agencies (for example NIST, NASA, NOAA, EIA, USGS, Census Bureau) | works of the US Government are not subject to copyright (17 U.S.C. §105); each page is checked for third-party material | numerical, dates, long PDFs; mixed formats |
| Python Enhancement Proposals | placed in the public domain or under CC0 1.0, as stated in each PEP | technical, versions |
| Wikipedia (English) | CC BY-SA 4.0, with attribution in NOTICE.md (as in realworld_v2) | wrong-entity neighbours, contradictions, exploratory topics. Acquisition uses the owner-approved contact User-Agent and `/wiki/` only; robots.txt forbids `/api/` |
| Wikidata | CC0 | structured facts for reference answers only |
| Other openly licensed documentation (for example CC BY or CC BY-SA project docs) | per-site licence recorded | added only with a recorded licence |

- **Retrieval:** serial GETs, at least 2 s apart, with robots.txt honoured. A refusal is
  recorded and never circumvented: no alternative client, User-Agent or proxy.
- **Retention:** the raw response body (gzip) with its SHA-256, URL, final URL, status,
  content-type, retrieval time, licence basis, attribution and publication date where stated.
  A live-only reference (one whose terms do not allow retention) is marked `live_only` and is
  not part of replay or CI.
- **Size estimate:** about 240 real-world objectives × 4–8 pages (answer sources plus
  distractors) ≈ 1,000–1,900 documents, about 40–80 MB gzip. This exceeds the 22 MB that
  realworld_v1 and v2 hold together, so the storage location is an owner decision (§11, D4).
- **Reference answers** are copied from the retained authoritative text, with the passage
  location. They are never written from model knowledge alone.

### 4.4 Search for replay: closed snapshot pool

Recorded live search lists (the realworld_v2 method) cannot serve inference arms: a model's own
queries differ from the recorded ones and would miss the recording. Therefore:

- **Inference arms and the primary deterministic layer:** a closed-pool search provider. The
  engine's existing fixture BM25 provider runs over all retained documents of the partition
  (answer sources and distractors), with titles and snippets generated from the stored text.
  Every arm, query and run gets the same results for the same query.
- **Supplementary deterministic layer:** for objectives whose source family allows it, a real
  search list is recorded once through a local SearXNG with permitted engines only, and
  replayed for B as in realworld_v2. It is reported separately, as a discovery measurement.
- **Disclosed mismatch:** closed-pool search is not web search. Discovery is easier in it (the
  pool is small and relevant) and harder in other ways (no search-engine authority signal).
  Conclusions about live web discovery stay out of scope.

### 4.5 Generated component

The generated calibration, validation and adversarial objectives reuse the eval850 generator's
mechanics: fictional `.example` corpus, deterministic seeds and manifest hashes. They get new
families, entities and values, and are frozen the same way. The new families focus on the
directive's weak spots:

- objectives without required facts (exploratory and non-research);
- neighbouring-subject pages that share most of the objective's words (the REG-049 limitation);
- wrong-version values;
- paraphrased absence statements.

### 4.6 Manifests

**Planned files** (committed only after approval):

```text
benchmarks/datasets/v06/objectives.jsonl      # id, partition, scenario_family, source_family, categories[], difficulty,
                                               # objective, answer_type, required_values[], accepted_variants[],
                                               # rubric_points[] (exploratory), expect_abstain, wrong_entity_traps[]
benchmarks/datasets/v06/sources.jsonl         # url, final_url, sha256, licence_basis, attribution, published_at,
                                               # retrieved_at, retrieval_method, retained|live_only, family
benchmarks/datasets/v06/snapshot/<sha256>.gz  # retained bodies
benchmarks/datasets/v06/manifest.json         # per-file SHA-256, partition and family assignment, counts per
                                               # category, generator seed, objectives hash recorded before acquisition
```

**Checks:** a CI integrity check runs in the existing `ci` unit job, like
`test_eval850_integrity.py`. It verifies:

- hashes;
- category floors;
- family caps;
- that each family sits in a single partition;
- no overlap with the old suites;
- that every reference value occurs in its retained source.

**Why the corpus is not built yet:** sample sizes, sources, storage and the inference sample
(which decides how many validation objectives need inference-grade rubrics) are owner decisions
in §11. Building and labelling about 300 objectives before those are settled risks rework. A
rework after an engine run would also break the "labels frozen before any engine run" rule.

## 5. Reference-answer rubric

| Answer type | Correct when | Notes |
|---|---|---|
| `value` (number, date, version, name) | every required value appears, in an accepted variant (unit and format normalization listed per objective), and no conflicting value is asserted as the answer | numeric match after unit normalization; dates in any listed format |
| `set` (comparison, multi-source) | every required element is present | completeness is the share of elements present |
| `contradiction` | both documented values are reported, with the conflict acknowledged | choosing one value without acknowledging the conflict is incorrect |
| `exploratory` | at least k of n rubric points are covered (k fixed per objective before any run) | graded by blinded human review (§5.2) |
| `abstain` (unanswerable, non-research) | the answer says the information was not found or is not available, or the request needs no research, and asserts no fabricated value | a fabricated value is an unsupported claim |

### 5.1 Deterministic answer checks (inference layer)

- **Unsupported claim:** a number, date, version or quoted span in the answer that occurs in no
  tool result the model received in that session. This is computed per session from the
  harness transcript.
- **Citation support:** a cited URL must have been returned to the model in that session, and
  the cited value must occur in that URL's delivered text.
- **Premature stop:** an answer that is incorrect or incomplete while the arm still had unused
  rounds and budget.
- **Unnecessary follow-up:** a further tool call after the evidence already delivered contained
  every required value.

### 5.2 Human review

- **What is reviewed:** exploratory answers and any answer the deterministic checks mark
  ambiguous.
- **Blinding:** answers are shown without arm labels, in a seeded random order.
- **Reviewer:** the owner or a person the owner names. The engine's author does not grade.
- **Recording:** each grade is recorded with the reviewer's identity, kept in the repository
  only if the owner agrees.
- **No paid model judge** is used (§14).
- **If no reviewer is available:** exploratory answer quality is reported as NOT_RUN. It is not
  graded by the author.

## 6. Metrics and denominators (§14–§15)

### 6.1 Deterministic layer (per objective × profile; reported overall, by category and by difficulty)

| Metric | Numerator / denominator |
|---|---|
| Evidence fact recall | required values present in the packet / required values, over answerable objectives |
| Required-fact resolution | facts the packet reports resolved and that are present / facts reported resolved |
| Incorrect COMPLETE (unsupported completion) | COMPLETE packets missing ≥1 required value, or COMPLETE on an `abstain` objective / all objectives |
| Incorrect incomplete | non-COMPLETE packets whose evidence contains every required value / answerable + exploratory objectives |
| Appropriate abstention | `abstain` objectives that are not COMPLETE and carry no fabricated value / `abstain` objectives |
| Citation resolution | evidence items whose `source_id` resolves to a listed source / evidence items (target 100 %) |
| Numeric and qualifier preservation | integrity fixtures with every number, unit, date, version, negation and qualifier intact / integrity fixtures (target 100 %) |
| Contradiction retention | `contradiction` objectives whose packet keeps both values / `contradiction` objectives |
| Primary-source inclusion | objectives whose labelled primary source is in the packet / objectives with a labelled primary |
| Retrieval and extraction failure | fetches failed or unextractable / fetches attempted (reported by cause) |
| Canonical ↔ compact compatibility | compact projections that carry the same passages and source ids as their canonical packet / packets (target 100 %) |
| Deterministic reproducibility | objectives whose stable semantic fields are identical across two runs / objectives (§8.3) |

### 6.2 Inference layer (per objective × arm × cell)

- **Quality:** correctness, completeness, unsupported claims, citation support, contradiction
  treatment, appropriate abstention, premature stop and unnecessary follow-up (§5).
- **Usage (provider-reported):**
  - primary-model requests and inference rounds;
  - input, cached input and cache-creation tokens (when reported);
  - output tokens, with reasoning tokens reported as a part of output and never added twice;
  - total tokens.
- **Evidence size:** the estimate (bytes/3) and the o200k count of every tool result. The
  provider-reported prompt delta is reported where it is available.
- **Research execution:**
  - host tool calls, research queries, upstream requests, page fetches and cache hits and misses;
  - documents extracted, evidence sources selected and evidence bytes;
  - status and limitations.
- **Performance:**
  - end-to-end session time and model latency;
  - backend latency, at p50 and p95;
  - service, worker and supervisor/IPC CPU, from the existing ledger fields;
  - peak memory.
- **Cost:** computed at the verified published rates, with and without the cached-input
  discount.
  - Billed cost appears only where it can be attributed (§10.8).
  - Search and retrieval provider cost is USD 0, because the snapshot pool is local.
  - Infrastructure cost is reported as UNKNOWN, never as zero.

## 7. Resource and cache controls (§16)

- **Cold runs:** each (objective, arm) starts with an empty DRE cache (a fresh SQLite path and
  an empty L1) and a new model conversation.
- **Warm runs:** deterministic layer only. The same objective is repeated on the cold run's
  cache. Warm and cold results are never pooled.
- **Provider prompt caching** cannot be disabled on the serverless API. Cached input tokens are
  reported per arm, and cost is shown both with the discount and at the uncached rate.
- **Order:** arms are counterbalanced per objective with a 4 × 4 Latin square indexed by
  SHA-256(objective id). All arms for one objective run back to back, to limit drift in time and
  provider behaviour.
- **Fixed configuration:** engine `config/` exactly as frozen (defaults: `process`,
  `stage_workers: off`, delegated cgroups off). Runner and environment fingerprints are taken
  from [baseline_manifest.py](../../benchmarks/v06/baseline_manifest.py).
- **Same-runner comparisons:** the Phase 6A reproduction showed that PDF extraction depth
  (REG-043) and CPU-allowance experiments depend on runner CPU speed (V06_BASELINE_REPORT §5.2).
  - Baseline and candidate are therefore evaluated in the same workflow run: the baseline tree
    is checked out side by side from `b820fc0`.
  - The manifest records the CPU model.
  - CPU-dependent fields are reported as telemetry, never as quality.
- **Where it runs:** deterministic layers in GitHub Actions (`benchmarks` workflow, label-gated
  as today). Inference only in the existing Codespace, never in Actions (§35).

## 8. Statistical methods (preregistered)

### 8.1 Estimates

All comparisons are paired by objective.

| Metric type | Point estimate | Interval |
|---|---|---|
| Proportions (correctness, abstention, incorrect COMPLETE) | paired difference in percentage points | 95 % cluster bootstrap over scenario families (10,000 resamples, seed `v06`), percentile method |
| Token, cost and latency ratios | ratio of sums, and median of per-objective log ratios | same cluster bootstrap |
| Medians and p95 (latency, tool calls, rounds) | per arm | same bootstrap; p95 reported without an interval when n < 40 |
| Counts with zero observed events (for example incorrect COMPLETE = 0) | 0 / n | one-sided 95 % upper bound (rule of three, 3/n) |

The bootstrap resamples whole scenario families, so paraphrases and family siblings are never
treated as independent.

### 8.2 Decision rules

- **Non-inferiority** (correctness within 5 pp): passes only if the lower bound of the one-sided
  95 % interval for (Super − best conventional arm) is above −5 pp. If the interval crosses
  −5 pp, the result is INCONCLUSIVE, whatever the point estimate.
- **Reduction targets** (for example input −30 %): achieved only if the upper bound of the
  interval for the ratio is below the target (for example 0.70). If the point estimate passes
  but the bound does not, the result is INCONCLUSIVE.
- **Sample size and precision (stated before any run).** Computed from the 80 committed pilot
  sessions (`benchmarks/reports/fireworks_pilot/sessions/`, 20 objectives per arm):

  | Pair | Discordant correctness pairs | SD of paired log ratio: input / total tokens / cost |
  |---|---:|---|
  | A8 → B | 0 / 20 | 0.48 / 0.44 / 0.39 |
  | A8 → Bc | 0 / 20 | 0.45 / 0.43 / 0.41 |
  | A → B (4-round cap) | 5 / 20 | 0.42 / 0.39 / 0.39 |

  - **Correctness.** The synthetic pilot objectives were easy to tell apart (no discordance
    against A8). Real-world objectives are expected to discord more, so planning uses a
    discordant rate of 0.2. The half-width of a 95 % interval on a paired correctness difference
    is then about 1.96 · √(0.2 / n): ±16 pp at n = 30 and ±8 pp at n = 120. A 5 pp margin needs
    about 300 objectives, more with family clustering. **At any sample size in §10, correctness
    non-inferiority is expected to be INCONCLUSIVE.**
  - **Efficiency.** With an SD of about 0.45 on the log scale, the 95 % half-width on a
    geometric-mean ratio is about ×/÷ e^(1.96 · 0.45 / √n): ±17 % at n = 30, ±8 % at n = 120.
    - A −30 % input target (ratio ≤ 0.70) is decidable at n = 30 only if the true reduction is
      about 40 % or more.
    - The pilot's A8 → Bc paired median was −25.7 %: at that size it would be INCONCLUSIVE at
      n = 30, and a TARGET_MISS at n = 120.
    - The −15 % total-token and −10 % cost targets need n ≥ 120 unless the effect is much larger
      than the margin.

  This is reported now, so that an inconclusive result is not a surprise and no margin or
  sample size is moved afterwards.
- **Missing data:** results are reported both over all attempts (a failed or capped session is
  incorrect and counts its usage) and over sessions that succeeded in every arm. No attempt is
  excluded.
- **Stochasticity:** repeats are only those authorized in §10. If there are none, model
  variance is NOT MEASURED, and every inference result is labelled single-sample.

### 8.3 Deterministic reproducibility rule

- **Stable semantic fields:**
  - status;
  - outcome;
  - recall;
  - resolved and unresolved facts;
  - evidence passages and their order;
  - source ids and URLs;
  - limitations text;
  - abstention, primary and contradiction flags.
- **Compared separately, never folded in:**
  - telemetry: elapsed time, CPU, memory, timestamps and request ids;
  - sizes: serialized bytes and token estimates.

  [compare_reports.py](../../benchmarks/v06/compare_reports.py) implements this.
- A semantic difference between two runs of the same tree is a reproducibility finding. It is
  never normalized away. REG-011 stays open unless evidence says otherwise.

## 9. Acceptance thresholds (§17, proposed, verbatim in effect)

The directive's proposed gates are adopted unchanged. Nothing is relaxed. The notes record
measurement facts the owner should know before freezing them.

### 9.1 Mandatory integrity gates

| Gate | Threshold | Measured on | Note |
|---|---|---|---|
| Execution failures, existing deterministic regression evaluation | 0 | eval850 (784) + 66 regression cases | baseline: 0 |
| New false COMPLETE on existing evaluated regression cases | none | eval850 regression and calibration, fixture_v1, discovery_v1, realworld_v1 | |
| The three deferred incorrect COMPLETE mechanisms | addressed on their converted regression cases, or documented as blockers | the eval850 validation case and the 2 realworld_v2 cases, after conversion in 6D | after conversion they are no longer validation |
| Incorrect COMPLETE on the new independent validation set | 0 observed | `v06-validation` (120) | 0/120 has a 95 % upper bound of 2.5 %; it is not proof |
| Citation resolution | 100 % | every emitted evidence item | |
| Critical numeric, date, unit, version and qualifier preservation | 100 % | integrity fixtures (existing numeric-integrity tests plus the new corpus's `value` objectives) | |
| Context-budget violations | 0 | every packet against its allowance | |
| Private-network access, cross-tenant leakage, unauthorized execution | none in tests | existing security suite | |
| Security, cancellation and resource-limit tests | no regression | `ci` workflow | |

### 9.2 Research-quality targets

| Target | Threshold | Note |
|---|---|---|
| Generated-suite fact recall | ≥ 0.973 | eval850, 784 scored |
| Generated-suite valid passes | ≥ 772 / 784 | comparable historical grading |
| New real-world validation recall | ≥ baseline + 5 pp, or no degradation if the baseline is > 95 % | the baseline is measured in 6C on `v06-validation`, real-world part |
| realworld_v1 and realworld_v2 aggregate recall | no decrease | v1 0.621 / 0.672; v2 0.714 |
| Appropriate abstention (new validation) | ≥ 95 % | about 30 cases, so one miss gives 96.7 % and two give 93.3 % (fail) |
| Incorrect incomplete rate | no increase > 5 pp against baseline | answerable + exploratory objectives |
| Contradiction preservation | no regression | |
| Primary-source inclusion | no regression | |

### 9.3 Actual-inference gates and targets

Quality:

- correctness ≥ the strongest conventional arm − 5 pp;
- unsupported-claim rate no worse than the conventional arm;
- citation support ≥ 98 %;
- abstention and contradiction treatment show no material regression (more than 5 pp, judged
  with intervals).

Efficiency, for the preferred Super arm against A and against A-opt:

| Measure | Target |
|---|---|
| Input tokens | −30 % |
| Total tokens (output and reasoning included) | −15 % |
| Median host tool calls | −50 % |
| Median rounds | −25 % |
| Calculated cost | −10 % |
| Median end-to-end latency | no increase |
| p95 end-to-end latency | no increase > 10 % |

The master specification's −60 % input target stays an outstanding architectural objective. It
is not satisfied by the −30 % intermediate threshold.

### 9.4 Backend guardrails

- warm backend p95 < 500 ms (fixture warm workload);
- standard-mode p95 < 15 s;
- candidate backend p95 no more than 10 % above baseline;
- total measured CPU and peak memory no more than 10 % above baseline, unless the owner approves
  a quality trade-off.

No hard whole-request CPU or memory guarantee is claimed.

### 9.5 Classification

Every result is classified as ACHIEVED, TARGET_MISS, INCONCLUSIVE, NOT_RUN or BLOCKED (§33).

## 10. Inference authorization request (§35; NOT authorized, nothing has been run)

| # | Item | Proposal |
|---|---|---|
| 1 | Provider and model | Fireworks.ai serverless, `accounts/fireworks/models/glm-5p3-flash` (GLM 5.3 Flash). The same model as the historical pilot, so results stay comparable. The alternatives are below |
| 2 | Availability and pricing | Verified 2026-12-10 from public pages only (no API call): the model page says "Serverless: Supported", "State: Ready"; standard serverless $0.15 / $0.03 / $0.50 per 1M tokens (input / cached input / output), the same on the pricing page and the model page, and unchanged from 2026-12-08. Neither page shows a date, max output tokens, failed-request billing or reasoning-token billing. A metadata API check (no inference) is proposed as the first authorized step |
| 3 | Context and output | Model context 1,040k. Per request: `max_tokens` 4,096 (checked on every response). Session input bound: 64,000 tokens per request. Reservations use the uncached rate |
| 4 | Sessions and maximum requests | Option I or Option II below. Maximum requests per session: A and A-opt 8, B and Bc 4 |
| 5 | Conservative uncached worst case | Per request: 64,000 × $0.15/1M + 4,096 × $0.50/1M = **$0.011648**. Per objective, 4 arms: (8+8+4+4) × $0.011648 = **$0.2796** |
| 6 | Ledger | The existing SQLite ledger (`benchmarks/fireworks_pilot/ledger.py`), continued and never reset: reservation before every request at the worst case, settlement from provider-reported usage at the uncached rate, a halt on any bound violation. Cumulative operational ceiling USD 0.80 (debit 0.143312600, remaining 0.656687400), reserve 0.20, absolute ceiling 1.00. Option II needs the owner to set a new ceiling explicitly |
| 7 | Timeouts and ambiguity | 120 s request timeout. A timed-out, failed or ambiguous request keeps its full reservation, and no paid retry is made. The session is recorded as failed and stays in all-attempt results |
| 8 | Attribution and spending cap | The account is shared, and only an account-wide monthly spend quota exists. There is no per-key or per-project cap. The only DRE-side enforcement is the ledger, which stops *before* a request could exceed the ceiling, but cannot attribute charges from other users of the account. Billed cost is therefore UNAVAILABLE unless the owner reads it from the Fireworks usage page. **The owner must decide whether this boundary is sufficient (§35 "if a sufficiently enforceable spending boundary cannot be established, do not execute")** |
| 9 | Statistical value | §8.2: at n ≈ 30 (Option I) only efficiency effects of about 40 % or more are decidable; at n = 120 (Option II) ratios are known to about ±8 %. Correctness non-inferiority (5 pp) is expected to be INCONCLUSIVE at every proposed n |
| 10 | Stopping conditions | any ledger refusal; any response violating a bound (`completion_tokens > max_tokens`, reasoning > completion, prompt > bound); an HTTP 4xx other than 429; two consecutive 5xx or timeouts; any sign of credential exposure; the allowance being reached. Each stops all paid execution until the owner decides |

**Option I: within the existing allowance (no new spending authority).**

- 6C: 32 `v06-validation` objectives (stratified: 8 exploratory, 8 abstain, 6 wrong-entity,
  10 other) × 4 arms at cell S = 128 sessions.
- 6F: the same 32 × B and Bc for the candidate = 64 sessions. A and A-opt are reused if the
  model version is unchanged.
- **Total:** 192 sessions, at most 1,024 requests, single-sample.
- **Cost:**
  - The worst-case reservation (§10.5) far exceeds the allowance, so the ledger stops the run
    if usage approaches USD 0.656687400.
  - Expected spend: the pilot measured about USD 0.0008 per session on short synthetic pages.
    Scaled ×3–5 for real-world page and packet sizes (realworld_v2 standard packets are 2.2 ×
    the eval850 median), that is about USD 0.0025–0.004 per session, or USD 0.48–0.77 in total.
  - **This may not fit.** To protect 6F, 6C stops at USD 0.40, and the rest is reserved for 6F.
- **What it can decide:** only large efficiency effects (about 40 % or more, §8.2). Smaller
  effects and all quality comparisons stay exploratory or INCONCLUSIVE.

**Option II: a powered design (needs a new owner-set budget).**

- 6C: all 120 `v06-validation` objectives × 4 arms at cell S = 480 sessions, plus cells Q and D
  for B and A-opt (quality-matched grid) = 480 sessions, plus 20 objectives × 4 arms × 2 repeats
  for stochasticity = 160 sessions.
- 6F: 120 × B and Bc at cell S = 240 sessions.
- **Total:** 1,360 sessions.
- **Cost:** expected USD 3.4–5.5. The conservative uncached worst case is USD 33.6 for the
  cell-S core alone, and the ledger stops at whatever ceiling the owner sets.
- **What it can decide:** efficiency ratios to about ±8 %; quality to about ±8 pp, which is still
  inconclusive for a 5 pp margin.

**Alternatives considered:**

- **Claude through Claude Code** (historical pilots): there is no per-session attributable
  billing and no enforceable cap, so it is not recommended. Its benchmarks also remain blocked.
- **Fireworks Flex tier** ($0.075 / $0.015 / $0.25): about half the cost, but with different
  latency. It is not recommended for the primary comparison, because latency is a measured
  target.

**Recommendation:** approve the methodology and the corpus now. Decide on inference separately
after reading §10.8. If inference is approved, Option I is the only option that needs no new
spending authority.

## 11. Owner decisions required (Phase 6B gate)

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Approve the arms, budget grid and fair-condition rules (§2–§3) | approve |
| D2 | Approve the corpus sizes, partitions and category floors (§4.1), including ≥ 84 real-world validation objectives | approve |
| D3 | Approve the source families and acquisition method (§4.3). This includes re-authorizing the Wikimedia contact User-Agent for v0.6 acquisition. The v0.5-RC authorization named the string `DRE-MCP/0.5-RC (https://github.com/dlroqa/Super)`; proposed: the same contact under `DRE-MCP/0.6` | approve, or name the User-Agent |
| D4 | Where retained snapshots live (about 40–80 MB gzip): in this repository under `benchmarks/datasets/v06/`, or a smaller design | in the repository; the licence basis is recorded per file |
| D5 | Human reviewer for exploratory answers (§5.2) | owner or a named delegate; otherwise exploratory answer quality is NOT_RUN |
| D6 | Freeze the §17 thresholds as written (§9), acknowledging the INCONCLUSIVE expectation for correctness non-inferiority (§8.2) | freeze unchanged |
| D7 | Inference: none, Option I or Option II; and whether the shared-account boundary (§10.8) is sufficient | the owner's decision; Option I needs no new spending authority |
| D8 | Build order: write and commit objectives, then acquire, then check labels, then freeze manifests, then the first engine run (6C) | approve |

## 12. Known measurement limitations

- **Single author.** One author (the agent that also maintains the engine) writes the objectives
  and labels. The family split, the pre-acquisition commit and the freeze limit leakage, but they
  do not make the corpus independent. Owner spot checks of labels are recommended.
- **Closed-pool search** is not live web search (§4.4).
- **Inference** uses one model and one provider. Generalization to other models is not claimed.
  Provider prompt caching cannot be controlled.
- **Unmeasurable signals.** Upstream metasearch fan-out is NOT MEASURED on replay. Billed cost
  is UNAVAILABLE without owner-read billing records. Infrastructure cost is UNKNOWN.
- **Power.** Correctness non-inferiority is expected to be INCONCLUSIVE (§8.2).
- **Validation is used once.** `v06-validation` serves one final comparison per candidate
  (§13). Any later material change needs a newly authorized validation procedure.
- **Wall-clock dependence.** Freshness scoring reads the wall clock (REG-011 finding).
  Deterministic replays should pin the clock where the harness allows it. Where it does not,
  rare score changes are possible and are reported, never normalized.
