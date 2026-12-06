# System architecture

Status: describes the code on this branch. Dashed nodes are PLANNED/optional and not implemented.
Diagram sources live in [diagrams/](diagrams/) and are rendered by the `documentation` workflow
(artifact `rendered-diagrams`); the blocks below are checked against those sources in CI.

## Planes and dependency direction

- **External intelligence plane** - the host LLM decides whether to research, states the objective,
  interprets evidence and writes the answer. DRE never calls a generative model (INV-001, INV-003).
- **Deterministic control plane** - `dre.orchestration`, `dre.query`, `dre.budget`, `dre.ranking`,
  `dre.evidence`, `dre.compression`, `dre.cache`, `dre.security`. Transport-independent (INV-004).
- **Retrieval / data plane** - providers (`dre.providers`), the SSRF-guarded fetcher (`dre.retrieval`)
  and caches. Providers are interchangeable behind `SearchProvider` (INV-005).

Adapters (`dre.transports`, `dre.cli`) depend on the core and on `dre.contracts`; the core never imports
an adapter or the MCP SDK (checked by `scripts/check_docs.py`).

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

## Pipeline state machine

The engine walks an explicit, validated state machine (`dre/orchestration/state.py`). The only cycle,
`QUERY_EXPANSION -> CHECK_CACHE`, is bounded by the round budget. Deadline, budget exhaustion,
cancellation or an internal error moves the run to `SELECT_FINAL_EVIDENCE`, so valid partial evidence is
always finalized and returned with an explicit terminal status.

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> VALIDATE
  VALIDATE --> ALLOCATE_BUDGET
  ALLOCATE_BUDGET --> NORMALIZE_QUERIES
  NORMALIZE_QUERIES --> DEDUPLICATE_QUERIES
  DEDUPLICATE_QUERIES --> CHECK_CACHE
  CHECK_CACHE --> PARALLEL_SEARCH
  CHECK_CACHE --> FUSE_RESULTS: all cached
  PARALLEL_SEARCH --> FUSE_RESULTS
  FUSE_RESULTS --> RANK_CANDIDATES
  RANK_CANDIDATES --> SELECT_SOURCES
  SELECT_SOURCES --> PROGRESSIVE_EXTRACTION
  PROGRESSIVE_EXTRACTION --> EXTRACT_EVIDENCE
  EXTRACT_EVIDENCE --> DEDUPLICATE_EVIDENCE
  DEDUPLICATE_EVIDENCE --> ASSESS_COVERAGE
  ASSESS_COVERAGE --> QUERY_EXPANSION: unresolved facts and rounds left
  QUERY_EXPANSION --> CHECK_CACHE: bounded by round budget
  ASSESS_COVERAGE --> SELECT_FINAL_EVIDENCE
  QUERY_EXPANSION --> SELECT_FINAL_EVIDENCE: no new queries
  SELECT_FINAL_EVIDENCE --> COMPRESS_IF_NECESSARY
  COMPRESS_IF_NECESSARY --> VALIDATE_INTEGRITY
  VALIDATE_INTEGRITY --> BUILD_EVIDENCE_PACKET
  BUILD_EVIDENCE_PACKET --> RETURN
  RETURN --> COMPLETE
  RETURN --> PARTIAL
  RETURN --> INSUFFICIENT_EVIDENCE
  RETURN --> BUDGET_EXHAUSTED
  RETURN --> CANCELLED
  RETURN --> FAILED
  note right of SELECT_FINAL_EVIDENCE
    deadline, budget, cancellation or error in any
    working state jumps here; partial evidence is kept
  end note
```

## MCP adapter

```mermaid
sequenceDiagram
  participant H as Host (MCP client)
  participant A as dre-mcp adapter
  participant E as ResearchEngine (core)
  H->>A: initialize (capabilities: tools)
  H->>A: tools/list
  A-->>H: [dre_web_research] readOnlyHint, inputSchema (additionalProperties=false), outputSchema
  H->>A: tools/call dre_web_research {objective, ...}
  A->>A: strict Pydantic validation (unknown fields rejected)
  alt invalid arguments
    A-->>H: CallToolResult isError=true, safe message
  else valid
    A->>E: research(request, scope)
    E-->>A: EvidencePacket
    A-->>H: structuredContent = selected representation (full or compact), text = same JSON or one-line summary
  end
  Note over H,A: unknown tool name gives JSON-RPC error INVALID_PARAMS
```

## Budgets

Profiles (quick/standard/deep) come from `config/budgets.yaml`. Caller limits can only lower them;
administrative ceilings always apply. Every unit of work is reserved before it starts; retries are
charged; cache hits are counted separately.

```mermaid
flowchart LR
  REQ["request: mode, max_evidence_tokens"] --> PROF{"mode = auto?"}
  PROF -- yes --> SEL["deterministic profile selection<br/>(facts, queries, objective cues)"]
  PROF -- no --> P["quick / standard / deep"]
  SEL --> P
  P --> LIM["limits = min(profile, admin ceilings, caller allowance)<br/>minus answer reserve and safety margin"]
  LIM --> CTRL["BudgetController<br/>atomic reserve-before-work"]
  CTRL --> Qs["queries"] & PR["provider requests (retries charged)"] & F["page fetches"] & B["bytes"] & R["rounds"] & DL["deadline"]
  CTRL --> TOK["evidence tokens: whole serialized packet"]
```

## Cache

```mermaid
flowchart TD
  classDef planned fill:#fff,stroke:#888,stroke-dasharray:5 5,color:#555
  Q["search(query)"] --> K["key = sha256(fingerprint, language, region,<br/>freshness, provider+config fp, tenant scope, pipeline version)"]
  K --> L1{"L1 memory LRU fresh?"}
  L1 -- yes --> HIT["cache hit (not charged to provider budget)"]
  L1 -- no --> SQ{"SQLite fresh?"}
  SQ -- yes --> HIT
  SQ -- negative --> SKIP["skip: recent failure (negative TTL)"]
  SQ -- no --> SF["single-flight: coalesce identical work"]
  SF --> LIVE["live provider search"] --> STORE["store with TTL by freshness"]
  D["fetch(url)"] --> DK["doc key = sha256(canonical url, pipeline version)<br/>public namespace, never tenant data"]
  DK --> DF{"fresh?"}
  DF -- yes --> DHIT["reuse extracted text"]
  DF -- stale with ETag/Last-Modified --> COND["conditional GET"] --> R304{"304?"}
  R304 -- yes --> DHIT
  R304 -- no --> EXT["extract + store"]
  L2["Redis/Valkey L2 (optional, planned)"]:::planned
```

## Evidence and compression

Baseline compression is purely extractive (verbatim sentences). No paraphrasing, so critical facts
(numbers, dates, versions, negations, units, quotations) are preserved by construction and then
re-verified against the source text.

```mermaid
flowchart TD
  HTML["fetched HTML (bounded)"] --> TR["Trafilatura (in worker thread)<br/>drops nav/ads/scripts/cookie banners"]
  TR --> SEG["verbatim passages: headings attached,<br/>tables with headers, long paragraphs split at sentences"]
  SEG --> INJ["injection heuristic filter (defense in depth)"]
  INJ --> SC["BM25 (stemmed) + source score + fact coverage<br/>protected-identifier penalty"]
  SC --> DD["dedup: doc SHA-256 / SimHash / passage overlap<br/>earliest-published copy kept as origin; lineage disclosed"]
  DD --> DIV["diversity ordering (per-source cap)"]
  DIV --> PACK["token packing; extractive compression (verbatim sentences, '[...]')"]
  PACK --> INT["integrity: every segment verbatim in source, no new numerals"]
  INT --> PKT["EvidencePacket: evidence, sources, coverage, limitations, metrics"]
  PKT --> REP{"representation (ADR-0015)"}
  REP -->|"full (default)"| FULL["canonical packet"]
  REP -->|"compact (opt-in)"| CMP["dre-compact/1 projection<br/>verified against canonical; else canonical sent"]
  CMP -.->|"if configured"| ARC["bounded per-scope canonical archive (never served)"]
```

## Network security

```mermaid
flowchart TD
  U["candidate URL (from untrusted search results)"] --> V["validate_url: http/https, allowed ports,<br/>no credentials, no local names, no non-public / obfuscated IP literals"]
  V --> C["GuardedNetworkBackend.connect_tcp"]
  C --> DNS["resolve host once"]
  DNS --> ALL{"all addresses public?"}
  ALL -- no --> BLOCK["blocked (never dialed)"]
  ALL -- yes --> DIAL["dial the validated IP; TLS verifies original hostname"]
  DIAL --> RESP["response: content-type allow-list, size caps,<br/>decompression cap"]
  RESP --> RED{"redirect?"}
  RED -- yes --> V
  RED -- no --> DATA["text treated as data only"]
  TP["trusted provider endpoint (admin config only)"] -.->|"narrow host:port exception,<br/>provider client only"| C
```

## Module map

| Module | Responsibility |
|---|---|
| `dre.contracts` | Versioned request/packet/search-result models (single source for all schemas) |
| `dre.config` | YAML configuration loading and validation, admin env overrides |
| `dre.orchestration` | `ResearchEngine`, state machine, engine factory |
| `dre.query` | Normalization, fingerprints, protected entities, dedup, profile selection |
| `dre.budget` | Atomic budget controller |
| `dre.providers` | Provider protocol/registry, SearXNG, deterministic fixture backend |
| `dre.retrieval` | Guarded HTTP client/fetcher, scheduling primitives |
| `dre.ranking` | Canonical URLs, RRF, BM25, weighted scoring, diverse selection |
| `dre.evidence` | Extraction/segmentation, dedup (SHA-256/SimHash), coverage |
| `dre.compression` | Extractive compression, token estimation, integrity checks |
| `dre.cache` | L1 + SQLite cache, scoped keys, single-flight |
| `dre.security` | SSRF policy and guarded network backend, untrusted-content handling |
| `dre.telemetry` | stderr logging, request traces |
| `dre.transports` | MCP server, REST app, HTTP security middleware |
| `dre.cli` | `dre` command |
