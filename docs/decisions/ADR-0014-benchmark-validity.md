# ADR-0014: Benchmark validity outcomes and verification gate

- Status: accepted (implementation; owner directive V03 §5)
- Date: 2026-12-06
- Requirement: REQ-BENCH-001 (V03/§5); affects REQ-TST-005, REQ-GOV-004

## Context

In `benchmarks` run [47600079635](https://github.com/dlroqa/Super/actions/runs/47600079635) the job
passed, but SearXNG answered every query with zero results: 8 searches, 0 errors, 0 results, in
every live variant including simulated Baseline A. Three things allowed this:

- The readiness loop (`for i in $(seq 1 60); do curl ... && break; done`) only checked for HTTP 200.
  It never failed, and a 200 with an empty result list counted as ready.
- The benchmark scripts record what happened but do not judge it. An empty run gives a well-formed
  report with recall 0.
- `gen_traceability.py --promote` treated any recorded `benchmarks` run as verification evidence.

A successful workflow was therefore not proof of a measurement.

## Decision

1. **Five outcomes** for every benchmark report (`benchmarks/validity.py`, rules in
   `benchmarks/validity_spec.json`, validity definition version 1):

   | Outcome | Meaning | Gate |
   |---|---|---|
   | VALID_PASS | required data present, enough valid samples, every target met | passes |
   | VALID_TARGET_MISS | valid measurement that misses a target; reported as a warning annotation | passes |
   | INVALID_ENVIRONMENT | provider unreachable or returned no results, or too few usable cases for environmental reasons | fails |
   | INCOMPLETE | required objectives or variants missing, or too few valid samples for other reasons | fails |
   | EXECUTION_FAILURE | report missing or unreadable, required keys missing, metrics not finite numbers | fails |

2. **Per-case classes.** Each search-backed case is `ok`, `deadline` (a valid sample that hit its
   deadline or budget, counted separately), `provider_empty`, `provider_error`, `not_executed` or
   `failed`. The engine now exposes a `search_results` diagnostic, and the live and baseline reports
   record it per case. Reports from before v0.3 have no result count. For them, "no page fetched,
   no evidence and no document" is taken as the empty-result signature.
3. **Provider probe.** A workflow step sends one JSON search and records `provider_probe.json`. An
   unusable probe (an error, or zero results) makes every live report INVALID_ENVIRONMENT. The probe
   step itself does not fail, so the benchmarks still run and keep their diagnostics.
4. **Gate step.** An `if: always()` step classifies every report, writes `validity.json` next to it,
   and fails the job unless every report is VALID_PASS or VALID_TARGET_MISS. A crashed step leaves no
   report, which gives EXECUTION_FAILURE.
5. **Verification gate.** `gen_traceability.py` accepts a `benchmarks` entry in `ci_runs` only if
   it records a VALID_* outcome. It reports an error otherwise, and `--promote` ignores the run.
6. **Targets** are provisional and come from the master specification where it gives one (warm
   backend < 500 ms, standard p95 < 15 s, recall >= 95% on fixtures). Live expected-fact recall
   uses 0.75, because live results vary (7/8 and 8/8 have both been measured). A miss is a result.
   It is never turned into a failure or hidden.
7. **Minimum samples.** Live: all 8 objectives must be executed and at least 6 must be valid.
   Fixture: all 10 cases. Simulated baselines: every objective/variant pair must be executed, with
   at least 9 (fixture) or 6 (live) valid cases per variant.

## Historical reconciliation

The classifier was run over the archived artifacts. No artifact or earlier record was deleted.

| Run | Report | Outcome |
|---|---|---|
| 47600079635 (`69d61e9`) | fixture, fixture baselines (x2) | VALID_PASS |
| 47600079635 | live, no-replay, no-sizing, no-primary | INVALID_ENVIRONMENT (8/8 `provider_empty`) |
| 47600079635 | live simulated baseline | INVALID_ENVIRONMENT (24/24 `provider_empty`) |
| 47600433361 (`a7a0e0b`) | all 8 reports | VALID_PASS |
| 47566012958 (`40cb308`), 47566421027 (`a20bf09`) | all reports (cited in README) | VALID_PASS |

Run 47600079635 keeps its "success" conclusion on GitHub, but its live figures are void and it is
not recorded as evidence. 47600433361, the run recorded in `ci_runs`, is valid. Its `ci_runs` entry
now states the outcome. The two void reports are kept as regression fixtures
(`tests/fixtures/benchmark_validity`, REG-019).

## Consequences

- A green `benchmarks` run now means a valid measurement. Target misses show as warnings and in
  `validity.json`.
- The validator is standard-library only, so it still runs when the benchmark crashed early.
- Targets and minimum sample counts are now policy, and changing them is a reviewable diff.
- Not covered: a provider that returns results that are plausible but wrong (for example spam).
  Expected-fact recall is the only signal for that.
