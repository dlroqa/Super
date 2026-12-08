# ADR-0030: Resource-control acceptance review (REQ-BUD-004), REG-035, default isolation proposal

- Status: **review accepted; default change PROPOSED for owner review (not applied)**
- Date: 2026-12-08
- Kind: verification policy; security-relevant defect fix (REG-035); proposed config default change
- Requirements: REQ-BUD-004, INV-006, INV-015, REQ-EXT-003. Directive:
  [V05-RC §10–§13](../specifications/V05_RC_ACCEPTANCE_DIRECTIVE.md). Related: ADR-0017,
  ADR-0021, ADR-0025, ADR-0026.

## What the specification requires

Master "Budgets": the "central atomic controller also limits provider requests, browser calls,
bytes, estimated spend, CPU/memory resources; retries charged; cache hits separate; unknown cost
not zero". INV-006 adds "Hard resource budgets". Master "Extraction" asks for bounded parsers.

These texts do not name execution profiles or platforms. Read literally:

- CPU and memory must be **limited** by the controller.
- A budget is **hard**: work cannot go beyond it by more than a stated bound.

A cooperative counter that lets running work continue beyond the request does not limit that
work. A byte cap on inputs bounds memory only indirectly.

## Guarantees by profile (measured on 2026-12-08; see the evidence below)

| Scope | `off` (default) | `process` | `strict` (Linux only) |
|---|---|---|---|
| Estimated spend, unknown cost non-zero | yes (all profiles) | yes | yes |
| Per-document CPU | **none while running.** Measured: a 2 M-character page parsed for 9.7 s; the request stopped waiting at 5 s | `RLIMIT_CPU` (Linux; macOS late), wall-clock kill (Windows). Measured kill at 2.07 s for a 2 s allowance (Linux) | supervisor (20 ms poll) plus `RLIMIT_CPU`, with an atomic reservation. Measured kill at 2.07 s; CI isolation benchmark 1020 ms for a 1 s allowance |
| CPU after the request stopped waiting | **4.7 s measured** (abandoned thread runs to completion) | 0 (worker killed) | 0 |
| Concurrent parsing CPU, service-wide | `max_concurrent_extractions` threads (4). This **was not true before REG-035** (below) | `workers` processes (2) | the same, plus reservations |
| Per-document / per-worker memory | **none**: indirect only (`max_download_bytes`, `max_parse_chars`). Measured peak service RSS about 1.2 GB for one 2 M-character page of small elements | `RLIMIT_AS` 768 MB (Linux only; none on macOS or Windows) | `RLIMIT_AS`, plus OOM priority on workers |
| Service-wide memory | none | none | operator cgroup v2 `memory.max`, required at start |
| Whole-request CPU (in-process stages: ranking, dedup, coverage, compression, serialization) | cooperative accounting; bounded **by measurement** (REG-030: deep worst case 2.8 s on CI, 4.6–4.9 s locally) | same | same |
| Hard whole-request CPU ceiling | not implemented | not implemented | not implemented |

Distinctions held to (V05-RC §10):

- A verified worker CPU limit is not a whole-request ceiling.
- `RLIMIT_AS` is per-process address space, not aggregate resident memory.
- A cgroup `memory.max` is aggregate memory, not CPU.
- No profile sets a CPU-time allowance through cgroups. `cpu.max` would be bandwidth, not a
  finite allowance.
- The REG-030 figures are measured upper bounds, not kernel guarantees.

## Acceptance conclusion

- `strict` on Linux meets the CPU and memory parts of REQ-BUD-004 for parsing, with kernel
  mechanisms and a fail-closed start. In-process stages stay bounded by measurement only.
- `process` meets them partially: hard CPU on Linux and macOS, hard memory on Linux only.
- **The default `off` mode does not meet them.** Running work cannot be stopped, and there is
  no memory limit.

Because the requirement is unqualified and the default is the configuration people run,
REQ-BUD-004 cannot stay VERIFIED. It returns to **IN_PROGRESS**. The spend part, the cooperative
accounting and the strict-mode enforcement remain verified as components (CI evidence unchanged).

Closure needs **one owner decision**:

1. **Profile-scoped acceptance.** Accept REQ-BUD-004 as met by `strict` (Linux) for untrusted
   content, with `off` documented as a development and trusted-input mode. This is a
   specification interpretation and needs explicit owner approval, recorded in DEVIATIONS.
2. **Default change** (prepared below). This makes `process` the default. It still leaves
   macOS and Windows without hard memory and every platform without a whole-request ceiling, so
   on its own it does not close the requirement either.
3. **Keep IN_PROGRESS**, accepting the gap as a known limitation for the v0.5-RC scope.

## REG-035 (fixed): the extraction thread cap did not hold

ADR-0017 stated that "an abandoned extraction keeps its slot until it really finishes". In fact,
`anyio.to_thread.run_sync(..., abandon_on_cancel=True, limiter=...)` (anyio 4.16) releases the
slot when the waiting task is cancelled, while the thread keeps parsing.

- Reproduction: one slot and three timed-out busy threads gave `borrowed_tokens` = 0 each time,
  with three threads running at once.
- Effect: every timed-out pathological page left a CPU-bound thread running outside the cap.
  Repeated pages stacked threads without bound and starved the event loop through the GIL.
- Fix (`extraction._run_in_slot`): the slot is taken on behalf of the thread and released by the
  thread itself when it finishes. The release is a non-blocking hand-off to the loop; a blocking
  `from_thread` call hung interpreter shutdown in testing. If the thread never started, the caller
  releases the slot. A lock makes the two release paths exclusive.
- Test: `tests/regression/test_abandoned_extraction_slot_reg035.py`. It fails without the fix.
- Consequence: under sustained pathological input, `off` mode now **starves** instead of
  **stacking**. Benign pages wait for a slot and time out (measured: a benign page submitted
  behind 4 hostile pages timed out at 5 s, and the slots drained after 31 s). This is the
  behaviour ADR-0017 documented. It is still not a hard limit.

## Proposed default change (owner review; NOT applied)

```yaml
# config/defaults.yaml
isolation:
  mode: process   # was: off
```

- **Requirement:** REQ-BUD-004 (CPU/memory limits) and INV-006, in the default configuration.
- **Security rationale:** hostile HTML is killed at `cpu_s_per_document` (2 s), with no background
  CPU and no service-memory growth from parsing. Measured: benign pages were still served while
  4 hostile pages were in flight (4.9 s).
- **Compatibility:**
  - every user starts 2 worker processes on first extraction (cold start 0.4–0.7 s on CI);
  - each document pays an IPC copy (isolation benchmark, ADR-0021);
  - cache entries are keyed by isolation mode (V04 §28), so caches start cold;
  - Windows gets wall-clock kills only;
  - no API, contract or output change is expected for ordinary pages, because the same
    extraction code runs in the worker.
- **Measured on draft PR #34** (ci 48082770556 on `cbb3a50`; the change applied, nothing else):
  - 5 tests failed because they assume the `off` default: two CPU-budget tests, and the PDF and
    Office "requires isolation" checks, which no longer raise.
  - The read-only container smoke test failed: workers had no writable `/tmp`. That exposed
    REG-037, now fixed.
  - Windows also failed, from the corpus line-ending issue fixed later on #32.
  - Adopting the change therefore also needs those tests updated, and a tmpfs in read-only
    deployments.
- **Migration:** setting `DRE_ISOLATION=off` or `isolation.mode: off` restores today's behaviour.
  No option is removed.
- **Why not applied:** V05-RC §11 does not authorize a compatibility-breaking global default
  change, and the change alone does not close REQ-BUD-004 (above). It is recorded as an owner
  decision.

## Recommendation (until the owner decides)

- **`process`** is the recommended mode for untrusted web content.
- **`strict`** is the required mode for any security profile that processes untrusted content
  at volume or for multiple tenants.

Both are stated in README and KNOWN_LIMITATIONS.

## Evidence

- `benchmarks/eval_default_extraction.py`. It runs in the `benchmarks` workflow, fixture job, as
  a diagnostic, and fails the step if an isolated mode does not kill within allowance + 1 s,
  leaves CPU after the request, or keeps workers after close.
- Local run on 2026-12-08 (4 vCPU, Python 3.14, single run, not CI):
  - `off`: returned at 5.02 s; parse ended at 9.72 s; 4.69 s CPU after return.
  - `process` and `strict`: killed at 2.07 s, with 0 CPU after return.
  - Link-heavy page (222k links): `off` completed in 3.0 s; the isolated modes killed at 2.05 s.
- **CI, benchmarks run 48067896266** (PR #32 at `136f6da`, ubuntu-24.04, Python 3.13, single run;
  all 20 isolated-mode checks ok):

  | Mode | Page | Returned | Parse ended | CPU after return | Benign page with 4 hostile in flight | Peak service RSS | Peak worker RSS |
  |---|---|---|---|---|---|---|---|
  | off | 250k `<p>` | 5.017 s (timeout) | 8.43 s | 3.42 s | timed out (5.0 s) | 1,198 MB | – |
  | process | 250k `<p>` | 2.055 s (`cpu_limit`) | 2.055 s | 0 | result in 4.56 s | 66 MB | 315 MB |
  | strict | 250k `<p>` | 2.056 s (`cpu_limit`) | 2.056 s | 0 | result in 4.54 s | 66 MB | 315 MB |
  | off | 222k links | 3.017 s (result) | 3.017 s | 0 | timed out (5.0 s) | 872 MB | – |
  | process / strict | 222k links | 2.058 / 2.056 s (`cpu_limit`) | same | 0 | result in 4.54 s | 67 MB | 283 MB |

  Strict CPU enforcement overshoot on the runner: +56 ms over a 2 s allowance. The off-mode
  slots drained 26.9 s after the concurrent burst.
- REG-030 in-process worst case: `benchmarks/eval_inprocess_cpu.py` (CI 2.8 s).
- Strict enforcement: `test_strict_profile.py`, `test_parser_sandbox.py`,
  `scripts/container_strict_check.py` (container job).

## Addendum, 2026-12-08: owner decision on the default (corrective directive §3–§4)

- **Decision:** the owner authorized `process` as the default extraction mode (PR #34, kept open
  for final owner review). Profiles: `off` = explicit trusted-input compatibility mode;
  `process` = default general research mode; `strict` = fail-closed Linux profile for untrusted
  content within the trusted-deployment scope. Guarantees per profile are tabulated in README.
- **REQ-BUD-004 stays IN_PROGRESS** (directive §4). The default change gives hard per-document CPU
  (Linux, macOS) and per-worker memory (Linux) by default, and no CPU after cancellation or
  return. It does not give a whole-request CPU ceiling, service-level memory enforcement outside
  `strict`, or memory limits on macOS and Windows.
- **Found while completing the change:**
  - REG-038 (fixed): queued isolated documents were not refused after the request CPU budget was
    spent (`should_start` was asked before queueing). 100 ms budget: 1,239 ms charged → 316 ms.
  - REG-039 (open, intermittent): the strict container check was killed with no output in 2 of
    about 58 CI runs. Diagnostics added; not attributed yet.
  - The fixture benchmark's "stopped by the CPU limit" check failed when a fast runner parsed the
    link page inside the allowance. Such rows are now reported as NOT EXERCISED (never ok), and
    each isolated mode must still show at least one real CPU-limit kill.
- **Remaining redesign for full closure** (not undertaken under the feature freeze): a hard
  request-level CPU ceiling needs the in-process stages (ranking, coverage, packing) to run under
  an enforced limit too, for example in a supervised worker per request, or a cgroup per request
  on Linux; cross-platform memory limits need a job object (Windows) and a
  supervisor RSS poll (macOS).

