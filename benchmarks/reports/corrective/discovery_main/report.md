# Source discovery benchmark (discovery_v1)

commit `1372e37cb3de07ed369d2f25f4000d74fb25be0e`, dre 0.1.0.dev0, fixture backend, cold, 384 runs.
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
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 21.26 | 30.9 | 2411.5 | 0 |
| S1 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 20.3 | 17.2 | 2380.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 18.52 | 17.7 | 2456.5 | 0 |
| S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 18.71 | 16.4 | 2419.0 | 0 |
| S1+S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 1 | 1.0 | 1.0 | 12 | 34 | 1 | 18.77 | 15.7 | 2421.5 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 19.18 | 17.3 | 2396.5 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 35 | 1 | 19.23 | 17.6 | 2363.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 12 | 34 | 1 | 19.21 | 17.3 | 2372.5 | 0 |

## calibration/standard

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 57 | 1 | 30.62 | 30.8 | 3351.0 | 0 |
| S1 | 11 | 0.7273 | 0.7273 | 0.6364 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 0 | 1.0 | 1.0 | 35 | 58 | 1 | 31.92 | 31.2 | 3347.5 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 0.9091 | 0.9091 | 0.0909 | 0.0 | 0 | 1.0 | 1.0 | 23 | 60 | 1 | 32.63 | 31.2 | 3368.5 | 0 |
| S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 0 | 1.0 | 1.0 | 23 | 62 | 1 | 35.8 | 31.3 | 3401.5 | 0 |
| S1+S3 | 11 | 0.9091 | 0.9091 | 0.8182 | 0.9091 | 0.9091 | 0.0909 | 0.0 | 0 | 1.0 | 1.0 | 35 | 62 | 1 | 35.71 | 32.2 | 3408.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 35 | 57 | 1 | 29.29 | 30.0 | 3374.0 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 64 | 1 | 34.39 | 31.7 | 3408.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 23 | 57 | 1 | 31.77 | 29.0 | 3416.0 | 0 |

## heldout/quick

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.11 | 13.8 | 2308.5 | 0 |
| S1 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.48 | 13.2 | 2316.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 1.0 | 1.0 | 0.0 | 0.0 | 0 | 1.0 | 1.0 | 12 | 31 | 1 | 16.23 | 14.5 | 2397.5 | 0 |
| S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.6364 | 0.6364 | 0.3636 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 17.14 | 13.7 | 2308.5 | 0 |
| S1+S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.6364 | 0.6364 | 0.3636 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.84 | 13.7 | 2316.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.35 | 13.6 | 2235.5 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 33 | 1 | 17.51 | 16.1 | 2202.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.5455 | 0.5455 | 0.4545 | 0.0 | 0 | 0.5 | 1.0 | 12 | 29 | 1 | 16.16 | 13.7 | 2211.5 | 0 |

## heldout/standard

| cond | lab | cand | fetched | incl | facts | answ | fu-facts | fu-prim | badCOMPLETE | contra | cite | search | fetch | fail | ms p50 | cpu ms | bytes | mal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 48 | 2 | 24.2 | 22.8 | 3041.5 | 0 |
| S1 | 11 | 0.7273 | 0.7273 | 0.6364 | 0.7273 | 0.7273 | 0.2727 | 0.0 | 0 | 1.0 | 1.0 | 36 | 48 | 2 | 25.11 | 22.4 | 3131.0 | 0 |
| S2o | 11 | 1.0 | 1.0 | 0.9091 | 1.0 | 1.0 | 0.0 | 0.0 | 0 | 1.0 | 1.0 | 24 | 50 | 2 | 24.69 | 23.3 | 3131.0 | 0 |
| S3 | 11 | 0.6364 | 0.6364 | 0.5455 | 0.7273 | 0.7273 | 0.2727 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 49 | 2 | 28.71 | 23.9 | 3041.5 | 0 |
| S1+S3 | 11 | 0.8182 | 0.8182 | 0.7273 | 0.8182 | 0.8182 | 0.1818 | 0.0 | 0 | 1.0 | 1.0 | 36 | 49 | 2 | 30.29 | 24.2 | 3131.0 | 0 |
| S1w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 36 | 48 | 2 | 25.0 | 22.2 | 3131.0 | 0 |
| S2w | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 55 | 2 | 29.81 | 25.8 | 3097.5 | 0 |
| Smal | 11 | 0.5455 | 0.5455 | 0.4545 | 0.6364 | 0.6364 | 0.3636 | 0.0909 | 0 | 1.0 | 1.0 | 24 | 48 | 2 | 24.52 | 23.0 | 3106.5 | 0 |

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
  "backend_ms_p50_delta": 0.37,
  "cpu_ms_mean_delta": -0.6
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
  "backend_ms_p50_delta": 1.03,
  "cpu_ms_mean_delta": -0.1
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
  "backend_ms_p50_delta": 0.73,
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
  "backend_ms_p50_delta": 0.12,
  "cpu_ms_mean_delta": 0.7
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
  "backend_ms_p50_delta": 0.91,
  "cpu_ms_mean_delta": -0.4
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
  "backend_ms_p50_delta": 4.51,
  "cpu_ms_mean_delta": 1.1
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
  "backend_ms_p50_delta": 6.09,
  "cpu_ms_mean_delta": 1.4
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
  "backend_ms_p50_delta": 0.49,
  "cpu_ms_mean_delta": 0.5
 }
}
```
