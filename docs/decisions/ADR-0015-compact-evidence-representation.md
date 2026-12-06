# ADR-0015: Compact evidence representation (`dre-compact/1`)

- Status: accepted as **opt-in** (owner directive V03 §7–§12). Making it the default needs a
  separate decision (V03 §17).
- Date: 2026-12-06
- Requirements: REQ-EVD-008 (projection and preservation), REQ-EVD-009 (selection, single
  delivery, budget), REQ-EVD-010 (canonical retention). Related: REQ-EVD-007, INV-002, INV-004,
  INV-008, INV-009.

## Context

In the v0.2 host pilot, DRE's tool result had a median of 1,864 estimated tokens against 715 for
conventional tools, and cache-creation input was 22% higher ([HOST_PILOT.md](../benchmarks/HOST_PILOT.md)).
Passage text is only 15–27% of a canonical packet on the fixtures. The rest is structure: per-item
field names, a 4-decimal score, two booleans per item, 64-hex content hashes, a timestamp repeated
per source, metrics and a request id. The canonical packet is the audit record and must stay as
it is. What the model reads does not need all of it.

Host behaviour constrains the design: with `structuredContent` present, Claude Code 2.1.337 gives
the model the structured content instead of the text content. A compact form sent only as text
would therefore never reach Claude. The compact form must itself be the structured result.

## Decision

### Format: compact structured JSON

`dre-compact/1` (`src/dre/contracts/compact.py`, Pydantic model `CompactPacket`, `extra=forbid`):

```json
{"format":"dre-compact/1","request_id":"…","status":"COMPLETE","retrieved":"2026-12-06T12:56:30Z",
 "evidence":[{"id":"e1","source":"s1","text":"…verbatim passage…"},
             {"id":"e2","source":"s2","text":"…","snippet_only":true}],
 "sources":{"s1":{"url":"https://…","title":"…","published":"2025-06-03"}},
 "unresolved_facts":["…"],
 "limitations":["…verbatim…"]}
```

Transformation (canonical -> compact). It is deterministic and copies content, never rewrites it:

| Canonical | Compact |
|---|---|
| `evidence[].id`, `source_id`, `passage` | `id`, `source`, `text`, verbatim; same ids and same order (relevance order) |
| `relevance_score` | omitted; the order carries the ranking |
| `compressed`, `snippet_only` | present only when `true` |
| `sources[]` | table keyed by the canonical source id; `url` and `title` verbatim |
| `published_at` | `published`, a date when the time is midnight UTC, otherwise a timestamp to the second |
| `retrieved_at` (per source) | omitted when equal to the packet `retrieved`; otherwise `retrieved` |
| `content_hash`, `metrics`, `schema_version`, `objective` echo, `resolved_facts` | canonical only |
| `coverage.unresolved_facts` | `unresolved_facts`, omitted when empty |
| `limitations` | verbatim, except 3 operational notes (below); omitted when empty |

Only three limitation texts are left out, each matched by an exact pattern:

- "N duplicate queries merged before search", which is pipeline bookkeeping;
- "Objective echo shortened …", which refers to a field compact does not carry;
- the token-estimate disclosure, which refers to `metrics`.

All other limitations are kept verbatim. That includes the untrusted-content notice, conflicts,
syndication lineage, snippet warnings, budget limits, failed sources and the creator-question
warning. Adding to the operational list is a reviewed contract change.

### Formats evaluated

Measured on the 10 `fixture_v1` packets with adaptive sizing on, using tiktoken `o200k_base`
(Claude's tokenizer is not available offline):

| Format | Median reduction vs canonical | Decision |
|---|---|---|
| Compact structured JSON (above) | 43.8% | **chosen**: an object, so it can be `structuredContent`; schema-validated; easy for software |
| Citation-friendly text (`[e1\|s1] passage`, `[s1] title <url>`) | about 5 points more than JSON in the same exploratory run (45.8% against 41.0%, before the third operational note) | rejected for now: it cannot be `structuredContent`, so it would mean dropping the output schema, and it needs a grammar for software consumers |
| Positional arrays / limitation codes | not built | rejected: opaque semantics (V03 §8); limitation texts are decision-relevant and stay readable |

### Selection (not negotiation in the tool input)

The tool input contract is unchanged: there is no new request field, and the model does not choose.
The operator selects the representation per server or per call:

| Transport | Selection | Default |
|---|---|---|
| MCP stdio / Streamable HTTP | `dre-mcp --representation compact` or `DRE_REPRESENTATION=compact` | `full` |
| REST | `POST /api/v1/research?representation=compact`; response header `x-dre-representation` | config (`full`) |
| CLI | `dre research … --representation compact` | config (`full`) |
| Python SDK | `engine.research()` returns the canonical packet; `dre.contracts.compact.render(packet, "compact")` or `to_compact(packet)` | canonical |
| Config | `defaults.representation.default` (`config/defaults.yaml`) | `full` |

### Single delivery

A result carries exactly one representation. In compact mode, MCP sets `structuredContent` to the
compact packet. The text content is the same compact JSON (`DRE_MCP_TEXT_CONTENT=json`) or a
one-line summary (`summary`). It is never the canonical packet. REST returns one body.

### Compatibility

- Default behaviour is byte-identical to before: canonical packet, schema `1.0`.
- The advertised MCP `outputSchema` in full mode is unchanged. In compact mode it is
  `{"type":"object", anyOf:[CompactPacket, EvidencePacket]}`, because a failed projection falls back
  to the canonical packet. The official SDK client validates both forms (test
  `test_mcp_compact_mode_sends_one_compact_representation`).
- `format` identifies the version. A future incompatible change becomes `dre-compact/2`.

### Integrity and failure behaviour

`verify_projection(canonical, compact)` checks the following against the canonical packet:

- status and request id;
- the ordered evidence ids, source links and passage text;
- the `snippet_only`/`compressed` flags;
- source URLs, titles, dates and retrieval times;
- unresolved facts;
- the exact list of kept limitations.

`render()` returns the compact form only when this check passes and the compact JSON is no larger
than the canonical JSON. Otherwise it returns the canonical packet with `fallback_reason`, and the
transport logs a warning. The audit record carries `representation`.

### Budget accounting

The engine builds and budgets the canonical packet as before. Its whole serialized size stays
within the allowance (REQ-EVD-007), and every hard internal limit (queries, fetches, bytes,
deadline, concurrency) is unchanged. A compact projection is served only if its serialized bytes
are no larger than the canonical bytes. The token estimate (bytes/3) is monotonic in bytes, so
the compact result is also within the allowance. Compact mode therefore never grants extra
retrieval or extra evidence. It removes structure from the same evidence. This also keeps B2 -> B3
a pure encoding comparison (V03 §13). Letting compact mode fill the allowance with more passages
would be a separate, measured decision.

### Canonical evidence retention and access

- The canonical packet is always built first and is the authoritative record.
- REST, CLI and SDK callers get the canonical packet by default and can ask for either form.
- For MCP in compact mode, the operator can set `defaults.representation.canonical_archive.dir` (or
  `DRE_CANONICAL_ARCHIVE_DIR`). Canonical packets are then kept on local disk
  (`src/dre/evidence/archive.py`):
  - one directory per access scope, named by a SHA-256 of the scope (no path injection, no
    cross-client listing);
  - at most `max_packets_per_scope` files (200) and `max_age_s` (24 h), pruned on every write;
  - files `0600` and directories `0700`, written atomically;
  - never served over any network transport and never exposed to the model, so no second tool
    call or MCP resource exists;
  - lookup by `request_id`, which the compact packet carries.
- The archive is disabled by default: nothing is retained unless the operator opts in.

## Measured results (deterministic, no inference)

`benchmarks/eval_representation.py` runs every objective with sizing off and on. It serializes
each canonical packet both ways, so B2 -> B3 isolates encoding and B1 -> B2 isolates selection.
Local diagnostic run on the fixtures (o200k): B2 -> B3 median reduction 43.8%. Across the 20
packets there were 0 projection errors and 0 fallbacks, and citations, numbers, status and
unresolved facts were preserved in all of them. Encoding took 101 µs at p50, which is 0.3% of
backend time. The simulated host transcript (`run_baseline_comparison.py`, cumulative input o200k
p50) gave:

| A-par-full | B-dre (full) | B-dre-compact |
|---|---|---|
| 2,373 | 2,308 | 1,848 |

These are local, provisional figures. The CI figures are in the benchmark reports and
IMPLEMENTATION_STATUS. The real-model effect is measured separately (V03 §14).

## Consequences

- Structure still makes up about 65% of a compact packet on the fixtures, mostly the verbatim
  limitations. Shortening them would mean either codes or dropping material notes, and both are
  rejected here.
- Software consumers of compact output need `citations()` or the source table to resolve URLs.
  Hashes and scores need the canonical packet.
- Hosts that inject both text and structured content still see the packet twice unless
  `DRE_MCP_TEXT_CONTENT=summary` is set. This is unchanged from v0.1.
