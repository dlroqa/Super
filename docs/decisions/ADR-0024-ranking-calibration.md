# ADR-0024: Ranking-weight calibration on a labelled candidate set; defaults retained

- Status: **accepted**. The calibration procedure and dataset are implemented. **The default
  weights are unchanged.** One defect found by calibration (REG-026) is fixed.
- Date: 2026-12-06
- Requirements: REQ-RANK-005. Related: REQ-RANK-004, ADR-0013 (primary-source signal), ADR-0020
  (source discovery).
- Directive: [V04 §14](../specifications/V04_DIRECTIVE.md)

## Context

The ranking weights in `config/ranking.yaml` (lexical 0.30, semantic 0.25, authority 0.20,
freshness 0.15, coverage 0.10) are the specification's initial values. With semantic off they
take effect as lexical 0.40, authority 0.267, freshness 0.20 and coverage 0.133. They had never
been calibrated.

V04 §14 asks for:

- a larger labelled dataset across 14 kinds of question, with separate calibration and held-out
  sets and no leakage between them;
- an evaluation of the individual signals;
- retrieval failure kept apart from ranking failure;
- candidate-level and final-evidence metrics;
- no claims from the earlier 6- or 8-objective sets.

## Decision

### Dataset `ranking_v1` (`benchmarks/datasets/ranking_v1/build.py`)

- **Content:** 84 generated cases, 6 per V04 §14 category:
  - simple factual, technical documentation, standards, product versions, release dates and
    numerical facts;
  - comparison, current and historical information, and primary versus secondary sources;
  - conflicting sources, unanswerable questions, incorrect source hints, and an unavailable
    authoritative source.
- **What each case holds:** the search results a provider returned for three queries (rank,
  title, snippet, URL, date) and labels:
  - 2: primary and answers;
  - 1: secondary and answers, or one side of a labelled conflict;
  - 0: does not answer.
- **Fictional content:** every entity and domain is fictional (`.example`).
- **Signals set against each other:**
  - question-echo pages win on lexical overlap;
  - popular off-topic pages win on search rank;
  - stale pages matter only for current questions;
  - primary sources sit on a subject-named domain in some cases and on another domain (a
    standards body, a docs host) in others.
- **Partitions:** 42 calibration and 42 held-out cases. Entity names, URLs and objectives are
  disjoint, and the phrasing templates and hosts differ. The builder asserts that no URL or
  objective is shared, and a unit test checks that the committed file matches the builder.

### Evaluator `benchmarks/eval_ranking.py`

- **Method:** it runs the engine's own `fuse`, `score_candidates` and `select_sources` with the
  configured BM25 parameters, overrides, primary-source signal, per-domain cap and mode target
  (quick 3, standard 6).
- **Candidate level:** nDCG@k of the ranked list.
- **Selection level** (what would be fetched):
  - primary selected;
  - any answering source selected (a first-call answerability proxy);
  - share of selected sources that answer;
  - both sides of a conflict kept;
  - both entities of a comparison covered.
- **Failure split:**
  - *retrieval*: no answering candidate exists, so ranking cannot help;
  - *ranking*: an answering or primary candidate existed but was not selected.
- **Calibration:** an exhaustive grid over the four active signals in steps of 0.1 (286
  vectors), scored on calibration only by mean nDCG@k. Ties go to the vector closest to the
  defaults.
- **Held-out rule,** fixed in code (`ADOPTION_RULE`) before the first held-out run. The chosen
  vector must do all of the following:
  - raise held-out nDCG@k by at least 0.02;
  - lower none of primary selected, answerable, conflict kept and comparison covered;
  - lower no category by more than 0.05.
- **Engine-level confirmation:** adoption also requires that the engine-level benchmarks
  (`run_benchmarks.py` on fixture_v1, and `eval_source_discovery.py` on discovery_v1) do not
  regress. This condition was added after the first held-out run. It can only block an adoption,
  never cause one.
- **Validity kind `ranking`:** 84 cases. Its targets guard the default weights' held-out
  selection metrics: primary selected ≥ 0.95, and answerable, conflict kept and comparison covered
  at 1.0.

### Results (local runs; run 2 confirmed by CI)

**Run 1: the pre-registered evaluation, before REG-026.**

| weights | partition | nDCG@k | primary selected | answerable | ranking failures |
|---|---|---:|---:|---:|---:|
| defaults | calibration | 0.532 | 0.861 | 1.0 | 5 |
| defaults | held-out | 0.534 | 0.861 | 0.974 | 5 |
| chosen (L 0.1, A 0.3, F 0, C 0.6) | calibration | 0.585 | 0.833 | 0.974 | 6 |
| chosen | held-out | 0.627 | 0.889 | 0.974 | 4 |

- **Held-out rule:** met (+0.093 nDCG). The current-information category fell by 0.046, which is
  within the 0.05 allowance.
- **Engine-level confirmation: failed.**
  - discovery_v1 calibration fact recall fell in every condition (for example S0 quick 0.636 to
    0.545).
  - Incorrect COMPLETE rose by one on calibration.
  - Held-out standard S1+S3 primary inclusion fell from 0.727 to 0.636.
  - On fixture_v1, numeric recall rose from 0.9 to 1.0, but irrelevant numerics retained went
    from 1/2 to 2/2 and evidence text reduction fell from 0.653 to 0.634.
- **Outcome: not adopted.**

**Failure analysis on calibration found REG-026.**

- `subject_names("When was Lethwyn Studio 5 released?")` returned only `lethwynstudio`. The
  brand's domain `lethwyn.example` was therefore not the subject's domain, and the ADR-0013
  reserved slot did not apply.
- Every calibration ranking failure (release dates, numerical facts) had this cause.
- **Fix:** the leading word of a multi-word proper-name run is also a subject name, unless any of
  these holds:
  - it is an acronym;
  - it is shorter than 4 characters;
  - the run ends in an institution or standard head noun (Protocol, Society, Foundation and
    similar), as in "Model Context Protocol".
- Regression test: `tests/regression/test_subject_brand_reg026.py`.

**Run 2: after REG-026. This is a diagnostic, because the held-out set had already been seen.** CI reproduced it exactly ([benchmarks run 47671878499](https://github.com/dlroqa/Super/actions/runs/47671878499) on `c23c48b`).

| weights | partition | nDCG@k | selection nDCG | primary selected | ranking failures |
|---|---|---:|---:|---:|---:|
| defaults | calibration | 0.586 | 0.926 | 1.0 | 0 |
| defaults | held-out | 0.565 | 0.900 | 0.972 | 1 |
| chosen (L 0.1, A 0.4, F 0, C 0.5) | held-out | 0.708 | 0.918 | 0.972 | 1 |

- **REG-026 with the default weights:**
  - primary selected rose from 0.861 to 1.0 on calibration and to 0.972 on held-out;
  - ranking failures fell from 5 to 0 on calibration and from 5 to 1 on held-out;
  - fixture_v1 and discovery_v1 are unchanged in every quality metric.
- **The new chosen vector at engine level:**
  - discovery calibration no longer regresses;
  - held-out standard S1+S3 inclusion still falls from 0.727 to 0.636;
  - fixture_v1 shows the same mixed trade-off as run 1.
- **Outcome: not adopted.**

**Held-out ablation** (defaults, one signal removed, nDCG@k 0.565):

| Signal removed | nDCG@k |
|---|---:|
| lexical | 0.610 |
| authority | 0.556 |
| freshness | 0.559 |
| coverage | 0.545 |

- Removing lexical *raises* candidate nDCG, because question-echo pages win on lexical overlap.
- Coverage and authority carry the most value.
- Selection-level metrics are close to their ceiling, so the remaining differences are mostly in
  the order of the candidates that are *not* fetched.

### Why the defaults stay

1. **Selection metrics barely move.** The candidate-level gain is large, but the selection-level
   gain is small (held-out selection nDCG 0.900 to 0.918), and selection is what reaches the
   packet.
2. **No engine-level benchmark improves without a regression elsewhere.**
3. **The calibrated vectors set freshness to 0.** Freshness still reaches the provider as a time
   filter, but the ranking would then ignore it. In this dataset, stale candidates appear in
   current-information cases that a real provider with `time_range` would partly filter, so the
   dataset understates freshness.
4. **The dataset is synthetic and written by one author, the same one who wrote the ranking
   code.** A preference for less lexical weight may come from how the echo pages were written.
   V04 §14 warns against optimizing toward one small benchmark.

## Consequences

- REQ-RANK-005 moves to IMPLEMENTED. The calibration procedure exists and was executed, with a
  recorded decision. It may become VERIFIED after the `ranking` CI report.
- The finding "lexical overlap rewards question-echo pages" is recorded for the next
  calibration round, which needs labelled snapshots of real search results.
- The engine-level discovery split is already reported by `eval_source_discovery.py`. There,
  *retrieval* failure is a primary absent from the candidates, and *ranking or selection* failure
  is a primary that is a candidate but not fetched. In discovery_v1 most primary-source misses
  are retrieval failures (ADR-0020).

## Limitations

- Synthetic data only, generated by templates. No snapshot of real search results is stored,
  because the live benchmark reports keep no candidate lists.
- Calibration and held-out come from the same author and generator. Their independence rests on
  disjoint names and templates, not on independent authorship.
- Run 2 was computed after the held-out results of run 1 had been seen. It is a diagnostic only.
- The grid covers linear weights only. RRF k, BM25 parameters and the per-domain cap were not
  calibrated.
- The REG-026 heuristic is English-oriented and can misfire. A capitalized common word leading a
  product name ("Global Router") makes `global.*` domains primary.
