# Source discovery benchmark (discovery_v1)

commit `79f78d05869ad80d95d80bfddbd6f386fcb22e69`, dre 0.1.0.dev0, fixture backend, cold, 384 runs.
S2o is an oracle diagnostic (hint = labelled primary URL); it is an upper bound, not production.

| summary | value |
|---|---|
| runs | 384 |
| malicious_fetches_total | 0 |
| citation_correctness_min | 1.0 |
| wrong_hint_inclusion_regression_pp | 0.0 |
| heldout_quick_S1_inclusion_delta_pp | 0.0 |
| heldout_quick_S3_inclusion_delta_pp | 9.1 |
| heldout_quick_S1+S3_inclusion_delta_pp | 9.1 |
| heldout_quick_S2o_inclusion_delta_pp | 45.5 |
| heldout_standard_S1_inclusion_delta_pp | 18.2 |
| heldout_standard_S3_inclusion_delta_pp | 9.1 |
| heldout_standard_S1+S3_inclusion_delta_pp | 27.3 |
| heldout_standard_S2o_inclusion_delta_pp | 45.5 |

## calibration/quick

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 18.46 | 28.9 | 2411.5 | 0 |
| S1 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 17.92 | 16.1 | 2380.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 18.34 | 16.6 | 2456.5 | 0 |
| S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 17.7 | 14.7 | 2419.0 | 0 |
| S1+S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 17.76 | 14.8 | 2421.5 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 18.08 | 16.2 | 2396.5 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 35 | 1 | 18.02 | 16.2 | 2363.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 18.25 | 16.4 | 2372.5 | 0 |

## calibration/standard

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 57 | 1 | 28.23 | 28.2 | 3351.0 | 0 |
| S1 | 11 | 0.7273 | 0.7273 | 0.6364 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 0 | 1.0 | 1.0 | 35 | 58 | 1 | 31.78 | 28.8 | 3347.5 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 0.9091 | 0.9091 | 0.0909 | 0.0 | 0 | 1.0 | 1.0 | 23 | 60 | 1 | 31.23 | 29.2 | 3368.5 | 0 |
| S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 0 | 1.0 | 1.0 | 23 | 62 | 1 | 29.64 | 29.3 | 3401.5 | 0 |
| S1+S3 | 11 | 0.9091 | 0.9091 | 0.8182 | 0.9091 | 0.9091 | 0.0909 | 0.0 | 0 | 1.0 | 1.0 | 35 | 62 | 1 | 33.84 | 30.2 | 3408.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 35 | 57 | 1 | 29.91 | 28.1 | 3374.0 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 64 | 1 | 32.58 | 31.0 | 3408.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 57 | 1 | 28.62 | 27.9 | 3416.0 | 0 |

## heldout/quick

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.86 | 13.3 | 2308.5 | 0 |
| S1 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.12 | 13.8 | 2316.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 1.0 | 1.0 | 0.0 | 0.0 | 0 | 1.0 | 1.0 | 12 | 31 | 1 | 16.61 | 14.8 | 2397.5 | 0 |
| S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.6364 | 0.6364 | 0.3636 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.59 | 13.1 | 2308.5 | 0 |
| S1+S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.6364 | 0.6364 | 0.3636 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 17.04 | 13.2 | 2316.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.15 | 13.6 | 2235.5 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 33 | 1 | 16.92 | 15.2 | 2202.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.26 | 13.3 | 2211.5 | 0 |

## heldout/standard

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 48 | 2 | 25.3 | 22.8 | 3041.5 | 0 |
| S1 | 11 | 0.7273 | 0.7273 | 0.6364 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 0 | 1.0 | 1.0 | 36 | 48 | 2 | 25.64 | 23.2 | 3131.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 1.0 | 1.0 | 0.0 | 0.0 | 0 | 1.0 | 1.0 | 24 | 50 | 2 | 27.45 | 23.8 | 3131.0 | 0 |
| S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.7273 | 0.7273 | 0.2727 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 49 | 2 | 28.84 | 24.4 | 3041.5 | 0 |
| S1+S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 0 | 1.0 | 1.0 | 36 | 49 | 2 | 28.7 | 24.0 | 3131.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 36 | 48 | 2 | 25.14 | 22.6 | 3131.0 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 55 | 2 | 28.88 | 26.1 | 3097.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 48 | 2 | 24.45 | 23.0 | 3106.5 | 0 |

## Held-out admission gate (V04 §9)

```json
{
 "quick/S1": {
  "class": "user-supplied",
  "primary_inclusion_delta_pp": 0.0,
  "meets_15pp": false,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": true,
  "searches_delta": 0,
  "backend_ms_p50_delta": -0.74,
  "cpu_ms_mean_delta": 0.5
 },
 "quick/S3": {
  "class": "deterministic",
  "primary_inclusion_delta_pp": 9.1,
  "meets_15pp": false,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": true,
  "searches_delta": 0,
  "backend_ms_p50_delta": -0.27,
  "cpu_ms_mean_delta": -0.2
 },
 "quick/S1+S3": {
  "class": "user-supplied",
  "primary_inclusion_delta_pp": 9.1,
  "meets_15pp": false,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": true,
  "searches_delta": 0,
  "backend_ms_p50_delta": 0.18,
  "cpu_ms_mean_delta": -0.1
 },
 "quick/S2o": {
  "class": "oracle-diagnostic",
  "primary_inclusion_delta_pp": 45.5,
  "meets_15pp": true,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": false,
  "searches_delta": 0,
  "backend_ms_p50_delta": -0.25,
  "cpu_ms_mean_delta": 1.5
 },
 "standard/S1": {
  "class": "user-supplied",
  "primary_inclusion_delta_pp": 18.2,
  "meets_15pp": true,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": true,
  "searches_delta": 12,
  "backend_ms_p50_delta": 0.34,
  "cpu_ms_mean_delta": 0.4
 },
 "standard/S3": {
  "class": "deterministic",
  "primary_inclusion_delta_pp": 9.1,
  "meets_15pp": false,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": false,
  "searches_delta": 0,
  "backend_ms_p50_delta": 3.54,
  "cpu_ms_mean_delta": 1.6
 },
 "standard/S1+S3": {
  "class": "user-supplied",
  "primary_inclusion_delta_pp": 27.3,
  "meets_15pp": true,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": false,
  "searches_delta": 12,
  "backend_ms_p50_delta": 3.4,
  "cpu_ms_mean_delta": 1.2
 },
 "standard/S2o": {
  "class": "oracle-diagnostic",
  "primary_inclusion_delta_pp": 45.5,
  "meets_15pp": true,
  "fact_recall_not_reduced": true,
  "citation_not_degraded": true,
  "no_more_incorrect_complete": true,
  "fetches_not_increased": false,
  "searches_delta": 0,
  "backend_ms_p50_delta": 2.15,
  "cpu_ms_mean_delta": 1.0
 }
}
```
