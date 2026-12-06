# ADR-0016: Source hints (proposal, not implemented)

- Status: **proposed**. No public contract field is added. Owner authorization is needed before
  implementation (V03 §19).
- Date: 2026-12-06
- Related: REQ-RANK-004, REQ-RANK-005, REQ-SEC-001, INV-002, INV-007

## Problem

A conventional agent can fetch a URL it already knows is authoritative. In the v0.3 pilot, for
"What does HTTP status code 429 mean?", condition A fetched RFC 6585 and MDN directly, without a
search. DRE can only rank what search returns. Its primary-source citation rate was 5/6, against
6/6 for A ([HOST_PILOT_V03.md](../benchmarks/HOST_PILOT_V03.md)). In 2 of 12 DRE sessions, a packet
of secondary sources led to a second call, and a second call outweighs the whole compact-encoding
gain.

## What exists today, with no contract change

- The `queries` field (max 6) already lets the host steer discovery: for example
  `"RFC 6585 429 Too Many Requests"`, or `site:` operators, which SearXNG passes to engines that
  support them.
- In the pilot, the model passed `queries` naming MDN and RFC 6585 in 2 of 3 live B/Bc sessions,
  and the packet still held a mix of sources. Discovery quality, not the contract, limited the
  result.
- The model chose `mode: quick` (3 fetches) for every first call. That leaves 0–1 fetch slots for
  a primary source once search ranks blogs first.

## Proposed design (if authorized)

Add an optional `source_hints` field: at most 3 entries, each either an `https://` URL (at most 512
characters) or a bare registrable domain.

| Aspect | Proposal |
|---|---|
| Semantics | A hinted **URL** joins the candidate list as a search-like result (`provider="hint"`). A hinted **domain** adds a `site:` variant of the first planned query. Hints never bypass ranking, dedup, coverage or integrity. |
| Authority | A hint is **not** proof of authority. It gets no authority bonus beyond what the subject-domain signal (ADR-0013) already gives the same domain. Labels in benchmarks stay evaluation-only. |
| Budget | Hinted fetches consume the same fetch, byte, per-domain and deadline budgets. At most one reserved slot per request. No extra rounds. |
| Security | The SSRF guard applies unchanged: scheme and port allow-lists, DNS resolution and connect-time validation, rebinding protection, redirect revalidation, size and decompression limits, content-type allow-list. Hints are user-controlled input, so they can never be "trusted provider" exceptions. Private, loopback, link-local and metadata targets stay blocked. Credentials in URLs are rejected. |
| Abuse | A hint makes DRE fetch a third-party URL chosen by the caller. That is the same exposure as the conventional `web_fetch` tool, but behind DRE's limits. Per-client rate limits and quotas (ADR-0010) also bound hint fetches. Hints must not change cache scope: a fetched public document goes into the public document cache, and the search-key scope stays per client. |
| Provenance | Sources reached through a hint are marked in the canonical packet and in a limitation, for example "1 source fetched from a host-supplied hint". The model can then tell suggestion from discovery. |
| Injection | Hinted pages are untrusted web content, the same as any other page (INV-007). |
| Compatibility | The new optional field is backward compatible for callers. It changes the advertised input schema, which grows the tool definition for every session (measurable cache-creation cost). That is a public contract change, and the reason this needs owner approval. |

## Evaluation plan before any adoption

1. Benchmark-only adapter (no public field): the live benchmark can inject evaluation-time hints
   from a **separate**, held-out label set. It must not use the primary-source labels it is
   scored against. It measures `primary_source_in_packet`, recall, fetches and packet size, hint
   against no hint.
2. Discovery versus ranking: record whether the labelled primary source was among the search
   candidates at all (discovery) and, if so, where it ranked (ranking).
3. Real-model check, within a separately authorized session budget: does the model supply useful
   hints, and do second calls go away?

## Decision now

None. This ADR records the analysis. The evaluation in step 1 is **not yet performed**.
