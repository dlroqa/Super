# DRE-MCP — Deterministic Research Engine

DRE-MCP is a provider-neutral, **deterministic web research coprocessor** for LLM hosts. The host model
decides *whether* to research and states the objective; DRE plans queries, searches, fetches, ranks,
deduplicates, compresses and returns a compact, source-grounded **evidence packet** with provenance,
coverage and explicit limitations — through **one MCP tool** (`dre_web_research`), REST, a Python SDK
and a CLI. No generative model runs inside the pipeline.

## Development status

**Pre-release (0.1.0.dev0), Phases 0–4 implemented and CI-verified on branch `feature/dre-mcp-mvp` (PR #1, not merged).** Nothing in this
README is production-ready. A capability is marked VERIFIED only after the applicable GitHub Actions
job passes and the run is recorded in the
[traceability matrix](docs/specifications/TRACEABILITY_MATRIX.md).

<!-- STATUS-TABLE:START -->
| Capability | Status | Evidence / notes |
|---|---|---|
| Core engine (state machine, budgets, query planning, ranking, extraction, dedup, coverage, compression) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122) on `43bb87f`: unit + integration |
| Deterministic fixture backend | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122) |
| SearXNG provider | IMPLEMENTED | Recorded-response tests pass; live access NOT VERIFIED (manual `live-integration` workflow not yet run) |
| SSRF-guarded fetching, size limits, untrusted-content handling | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): `security` (tests, pip-audit: no known vulnerabilities, bandit) |
| L1 + SQLite cache, single-flight, conditional requests | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122) |
| MCP stdio / Streamable HTTP (`dre-mcp`) | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): `mcp-compliance` with the official SDK client |
| REST `POST /api/v1/research` | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): `integration` |
| CLI `dre research` and Python SDK | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): `integration`, `build`; README examples in [docs run](https://github.com/dlroqa/Super/actions/runs/47539232171) |
| Linux / macOS / Windows (Python 3.13); Linux Python 3.11–3.12 | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): unit matrix (unit/security/regression suites) |
| Docker image | VERIFIED | [ci run](https://github.com/dlroqa/Super/actions/runs/47539232122): `container` (build, non-root, fixture research, insecure-bind refusal). `compose.yaml` is NOT exercised in CI |
| Browser fallback (Crawl4AI), semantic ranking/dedup, LLMLingua-2 | PLANNED | Phase 5, optional |
| Multi-tenant auth, rate limiting, audit, OpenTelemetry | PLANNED | Phase 6 |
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
| Selection | Host reads and filters in context | BM25 + fusion + diversity + coverage, deterministic |
| Context cost | Grows with every page | Whole result capped at `max_evidence_tokens` |
| Provenance | Ad hoc | Every passage has a source id, URL, content hash |

The size of the difference is **NOT MEASURED** yet (Baseline A is not implemented; see Benchmarks).

## Capabilities and interfaces

Supported and tested in CI: MCP stdio, MCP Streamable HTTP, REST, CLI, Python SDK. Specific desktop/IDE MCP hosts are not yet tested.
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
`snippet_only`), `sources[]` (`id`, `url`, `title`, `published_at`, `retrieved_at`, `content_hash`),
`coverage` (`resolved_facts`, `unresolved_facts`), `limitations[]` and `metrics` (`queries_executed`,
`pages_fetched`, `cache_hits`, `evidence_tokens`, `elapsed_ms`). Full JSON schemas: `dre schema`.

## System requirements

- Python 3.11, 3.12 or 3.13 (CI: Linux on all three; macOS and Windows on 3.13). CPU only.
- For live research: a SearXNG instance with JSON output enabled (Docker is simplest).

## Installation

From a checkout (the package is not published; see License):

```bash
uv sync            # or: pip install .
```

Docker: `docker build -t dre-mcp .` (see [Deployment](docs/integration/DEPLOYMENT.md)).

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

Requires a running SearXNG instance ([SEARXNG.md](docs/integration/SEARXNG.md)). Live operation has
**not yet been verified in CI**.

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
UTF-8 bytes / 3). Concurrency: 4 searches, 6 fetches, 2 per domain; timeouts: search 4 s, fetch 5 s;
1 retry (charged to the budget).

## Cache and retrieval policies

L1 memory LRU + persistent SQLite (`~/.cache/dre-mcp/cache.sqlite3` on Linux; override `DRE_CACHE_PATH`;
disable with `--no-cache` or `DRE_CACHE_ENABLED=0`). Search entries are keyed by normalized query,
language, region, freshness, provider configuration, tenant scope and pipeline version, with TTLs by
requested freshness (day 5 min … any 24 h). Public documents are cached separately (6 h default, 30 min
for day/week freshness) and revalidated with ETag/Last-Modified. Failures are negatively cached for 60 s.
Identical concurrent work is coalesced. Expired entries are never served as fresh.

## Security

- SSRF: only http/https on allowed ports; private, loopback, link-local, metadata, CGNAT, multicast and
  obfuscated IP literals blocked; every resolved address validated at connect time and the validated IP
  dialed (DNS-rebinding safe); redirects re-validated; proxies from the environment ignored.
- Limits: download, decompressed and parser sizes; content-type allow-list; timeouts; budgets.
- Web content is untrusted: it cannot change configuration, budgets or credentials; instruction-like
  passages are dropped (defence in depth only).
- HTTP transports bind to loopback; remote binding requires `DRE_AUTH_TOKEN`; Host-header validation.
- Details: [THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md), [SECURITY.md](SECURITY.md).

## Benchmarks

No benchmark result is cited yet: the fixture benchmark (`benchmarks` workflow, manual) has not been run
in CI (manual workflows can only be dispatched once they exist on the default branch). Live latency, host inference savings, CPU and memory are **NOT MEASURED**. Method:
[docs/benchmarks](docs/benchmarks/README.md).

## GitHub Actions

| Workflow | Trigger | Jobs |
|---|---|---|
| `ci` | push, PR | format/lint/types; unit (Linux py3.11–3.13, macOS, Windows); integration; mcp-compliance; security (pip-audit, bandit, tests); build (wheel/sdist + clean install smoke); container (build + smoke) |
| `documentation` | push, PR, weekly | markdown lint, offline links, Mermaid render, contract/status consistency, README examples; external links weekly |
| `benchmarks` | manual | fixture benchmark report artifact |
| `live-integration` | manual | private SearXNG container + live research tests |
| `release` | tag / manual | build artifacts + checksums (no publishing) |

## Repository structure

```text
config/                 YAML defaults (budgets, providers, ranking, cache, security)
src/dre/                contracts, config, orchestration, query, budget, providers, retrieval,
                        ranking, evidence, compression, cache, security, telemetry, transports, cli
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

v0.1: verify CI, live SearXNG run, fixture benchmark report. v0.2: Phase 5 optional capabilities with
measured benefit (browser fallback, semantic ranking/dedup, LLMLingua-2), content-class TTLs, Baseline A
comparison. v1.0: Phase 6 production security/reliability and Phase 7 release with every mandatory
requirement verified. Details: [IMPLEMENTATION_PLAN.md](docs/specifications/IMPLEMENTATION_PLAN.md).

## Known limitations

Summary (full list: [KNOWN_LIMITATIONS.md](docs/specifications/KNOWN_LIMITATIONS.md)): live provider
access unverified in CI; no LICENSE yet; heuristic coverage; estimated token counts; static HTML/text
extraction only (no JavaScript, PDF); no semantic ranking; foundational auth only — do not expose
publicly; benchmarks cover fixtures only.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the PR checklist. README updates accompany every relevant
change.

## License and acknowledgments

**No license has been chosen yet** (owner decision pending); until then no rights are granted beyond
viewing. Built on the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[Trafilatura](https://github.com/adbar/trafilatura), [SearXNG](https://github.com/searxng/searxng),
httpx, Pydantic, AnyIO, Starlette and Uvicorn.
