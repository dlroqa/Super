# ADR-0009: Warm-cache replay and failure-specific negative TTLs

- Status: accepted
- Date: 2026-12-05
- Kind: implementation detail. The evidence packet schema is unchanged, and no security
  control is relaxed. Two config defaults are new (`config/cache.yaml`).

## Problem (REG-014)

Live warm p50 was 1719 ms against a 500 ms target
([run 47550525481](https://github.com/dlroqa/Super/actions/runs/47550525481)). Some warm
repeats took longer than their cold request (for example 4698 ms warm against 3477 ms cold),
and their `cache_hits` rose between the first and second warm run.

The cause, reproduced on fixtures: a cold request spends its `page_fetches` budget on
successful fetches, failures and retries. On a warm repeat those outcomes come from the cache
without charging the budget, so the freed budget buys **new fetches of candidates the cold
request never attempted**. The warm request therefore does new network work and returns a
different packet. On the fixture benchmark, 6 of 10 warm repeats made such fetches.

An earlier explanation, that warm requests re-attempt fetches cut off by the request deadline,
did not hold. The slow cold requests finished in 2.3 to 3.5 s, far inside the 15 s deadline.
This ADR corrects it.

## Decision

1. **Replay cost.** A cached outcome, success or failure, charges the `page_fetches` budget
   with the attempts it originally cost, recorded as `attempts` in the cache entry. A warm
   repeat therefore replays the cold plan: same candidates, same evidence, no fetches. The
   charge uses `Budget.charge_replayed`. It is not a fetch, so `pages_fetched` stays 0 and no
   deadline or exhaustion flag is raised. Setting
   `cache.replay_cached_attempt_cost: false` restores the previous behaviour; the live
   benchmark runs that variant as an A/B comparison.
2. **Failure-specific TTLs** (`cache.negative_ttl_by_kind`, capped by `negative_ttl_max_s`,
   default 3600 s):

   | Failure | TTL |
   |---|---|
   | timeout, network | 60 s |
   | HTTP 429 and 5xx | 30 s |
   | other HTTP 4xx | 600 s |
   | content type, size or redirect limits, no extractable text | 1800 s |
   | SSRF refusal | 300 s |

   `no_extractable_text` was not cached at all before, so such pages were downloaded and
   parsed again on every request.
3. **Cached failures obey the request's max age**, like cached documents (REG-008). A request
   that accepts only data at most 30 s old ignores a 45 s old failure.
4. **Fetches cut by the request deadline or by cancellation are never cached.** The page did
   not fail; our deadline did. They are counted in diagnostics as `fetches_cut_by_deadline`.

## Effect on evidence and recovery

- **No evidence is discarded.** A warm repeat returns what the cold request returned.
- **A cold request that was incomplete because of failures** improves only once the failures
  expire: after 30 to 60 s for transient failures, at most 1 hour for any failure, and sooner
  if the request's max age is shorter. It no longer improves by accident on the next warm
  repeat. This is the accepted cost of replay.
- **Provider (search) recovery is unaffected.** Search failures keep their 60 s negative TTL,
  and the circuit breaker governs provider recovery.
- **Per-URL failures are scoped.** One failed page never suppresses other URLs.
- **Not adopted:** whole-packet result caching. It would return stale coverage decisions, and
  it bypasses per-document age checks.

## Measurement

| | Warm p50 | Warm p95 | Warm runs with network fetches | Expected-fact recall |
|---|---|---|---|---|
| Before ([run 47550525481](https://github.com/dlroqa/Super/actions/runs/47550525481), `882a92d`) | 1719 ms | 4698 ms | not recorded | 1.0 |
| After ([run 47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958), `40cb308`) | 90.4 ms | 170.4 ms | 0 / 16 | 1.0 |
| Replay disabled, same job ([run 47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958)) | 176.2 ms | 1085.2 ms | 4 / 16 (10 pages) | 1.0 |

On fixtures, 0 of 10 warm repeats fetch, against 6 of 10 before (REG-014 tests). Live figures
come from live pages and vary between runs.

## Evaluation of bounded recovery for incomplete cold results (2026-12-06)

The v0.2 directive (section 10) asked for an evaluation of four mechanisms. Their status:

| Mechanism | Status | Evidence |
|---|---|---|
| Failure-specific expiration | Implemented (this ADR) | Transient failures (`timeout`, `network`, `http_429`, `http_5xx`) expire after 30–60 s; permanent ones after 10–30 min. Each is capped by the request's max age. Tests `test_reg014_failure_specific_ttls` and `test_reg014_request_max_age_bounds_cached_failures` |
| Partial-result recovery | Implemented (this ADR) | After a cached failure expires, a warm repeat retries that source instead of replaying the failure (`test_reg014_expired_failure_is_retried`). Deadline-cut fetches are never cached (`test_reg014_deadline_cut_fetches_are_not_cached`), so a cold result cut by its deadline recovers on the next request |
| Selective revalidation | Implemented (Phase 3) | Conditional requests (`ETag` / `Last-Modified`) on stale documents, and content-class TTLs (`config/cache.yaml`) |
| Explicit refresh | Not implemented | A host can lower the accepted age with `freshness` (for example `day`), but there is no "bypass cache" input. Adding one changes the tool contract, so it needs its own ADR and a compatibility analysis. Proposed for a later version |

Warm latency stays under the 500 ms target in every recorded run since this ADR:

- [47598848429](https://github.com/dlroqa/Super/actions/runs/47598848429): p50 229.6 ms, p95 247.4 ms;
- [47599575639](https://github.com/dlroqa/Super/actions/runs/47599575639): p50 211.0 ms, p95 243.6 ms.

No further mechanism was added. The one incomplete live result in those runs was "What port does
HTTPS use by default?" (PARTIAL, run 47599575639). It came from fresh cold failures: 3 HTTP errors
and 2 pages without extractable text. Warm repeats replay it until those failures expire (`http_4xx`
600 s, `no_extractable_text` 1 800 s). A shorter TTL for these kinds would mostly retry pages that
fail the same way.
