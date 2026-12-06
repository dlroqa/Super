# ADR-0018: Operational metrics and optional OpenTelemetry bridge

- Status: accepted (V03 §23)
- Date: 2026-12-06
- Requirements: REQ-TEL-001. Related: REQ-SEC-012 (audit log, separate), INV-003, INV-013.

## Context

Before this change, telemetry was stderr logging (with query redaction), a per-request summary
log line, and the audit log of the HTTP transports. No metrics existed, and KNOWN_LIMITATIONS
said "no OpenTelemetry export".

The directive asks for:

- optional, lightweight measurements of durations (request, search, fetch, extraction, ranking,
  encoding), cache hits and misses, budget exhaustion, cancellation, provider errors, status,
  evidence size, concurrency and resource use;
- low-cardinality labels, and nothing sensitive exported;
- no paid monitoring service, tests against local collectors, and documented overhead.

## Decision

### 1. An in-process registry, no dependencies (`dre.telemetry.metrics`)

- Counters, up-down counters and histograms (fixed millisecond buckets), each held as running
  totals per label set.
- A closed **catalogue** of instruments: `dre.requests`, `dre.requests.in_flight`,
  `dre.request.duration`, `dre.request.cpu`, `dre.stage.duration`, `dre.search.duration`,
  `dre.fetch.duration`, `dre.extraction.duration`, `dre.encoding.duration`, `dre.cache.lookups`,
  `dre.provider.errors`, `dre.budget.exhausted`, `dre.evidence.tokens`, `dre.dedup.removed`,
  `dre.transport.denied`. Ranking time is covered by `dre.stage.duration{stage=RANK_CANDIDATES}`.
- A closed set of **label names**: status, profile, stage, outcome, provider, kind,
  representation, transport, reason. Any other name raises. A value that is not a short
  identifier (`[A-Za-z0-9_.-]{1,40}`) becomes `"other"`.
- Because of these rules, request ids, client ids, objectives, queries, URLs and evidence text
  cannot become metric series, even by mistake. A test checks this against a real request.
- Cancellation: a call cancelled by its caller (for example MCP `notifications/cancelled`)
  counts as `dre.requests{status=ABANDONED}`. Cooperative cancellation returns a packet and
  counts as `status=CANCELLED`.
- On by default (`defaults.telemetry.metrics_enabled`). The registry is only readable
  in-process (`engine.metrics.snapshot()`), so nothing leaves the process unless the bridge is
  enabled.

### 2. Optional OpenTelemetry bridge (`dre.telemetry.otel.attach`)

- Enabled with `defaults.telemetry.otel_enabled: true` or `DRE_OTEL=1`. Every record is then
  forwarded to instruments created from the global OpenTelemetry `MeterProvider`, under scope
  `dre`.
- **DRE configures no exporter and sends nothing anywhere.** The operator installs an
  OpenTelemetry SDK and exporter (for example OTLP to a local collector) and configures them
  with the standard `OTEL_*` variables or programmatically. With only `opentelemetry-api`
  installed, which the MCP SDK already requires, the global provider is a no-op.
- A sink failure is logged at debug level and never fails a request.

### Rejected

- A `/metrics` HTTP endpoint (Prometheus text). It would be another network surface on a
  server that must not be exposed publicly, and the bridge already covers scraping through a
  collector.
- Tracing spans per request. They are useful, but they bring higher overhead and
  higher-cardinality attributes. Deferred until there is a need.
- Exporting the audit log through OpenTelemetry. The audit log is a separate, per-client record
  with its own privacy rules (ADR-0010).

## Dependencies

- Runtime: none added. `opentelemetry-api` is already a transitive dependency of `mcp`.
- Tests only: `opentelemetry-sdk` in the `dev` group, for an `InMemoryMetricReader` test of the
  bridge (a local collector, V03 §23). `uv.lock` gains `opentelemetry-sdk` and
  `opentelemetry-semantic-conventions` and nothing else.

## Overhead

`benchmarks/eval_telemetry_overhead.py` runs 200 warm fixture requests per configuration,
interleaved. It runs in the `fixture-benchmark` job under the `telemetry_overhead` validity
kind. The provisional targets are:

- p50 overhead with metrics on ≤ 1 ms;
- estimated cost ≤ 0.5 ms per request.

Local diagnostic run (4 CPUs, Python 3.14; the CI figures are authoritative):

| Configuration | Warm p50 | Overhead |
|---|---:|---:|
| metrics off | 13.7 ms | – |
| metrics on (default) | +0.2 ms | about 31 records per request, 2.2 µs per record |
| metrics + OpenTelemetry SDK (in-memory reader) | +0.7 ms | 10 µs per record |

CI run 47657659594 on `f108fd8` (GitHub-hosted, 4 CPUs, Python 3.13): warm p50 7.71 ms with
metrics off; +0.073 ms with metrics on; +0.419 ms with the SDK attached. 32.2 records per
request at 1.18 µs each (6.39 µs with the SDK). VALID_PASS against the targets.

At a few hundred records per second, memory is bounded by the number of distinct label sets,
which is small by construction (fixed label names, closed value sets).

## Consequences

- Operators get stage-level latency, cache efficiency, budget-limit and failure counts without
  log parsing.
- Totals are per process: several workers need a collector to aggregate them.
- Histograms use fixed buckets. Exact percentiles need the exporter's own aggregation.
