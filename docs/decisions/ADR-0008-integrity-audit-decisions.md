# ADR-0008: Integrity-audit decisions (syndication origin, contradictions, qualifiers, freshness, determinism)

- Status: accepted
- Date: 2026-12-05
- Kind: implementation detail (no contract, invariant or security property weakened; the
  evidence packet schema is unchanged)

Findings and regression tests: REG-004 to REG-011 in
[tests/regression/test_integrity_audit.py](../../tests/regression/test_integrity_audit.py) and
[CHANGELOG.md](../../CHANGELOG.md).

## Syndication origin (REG-004)

Duplicate documents (same hash, near-identical SimHash, or >= 60% shared passages) are now
clustered, and each cluster's origin is chosen by `origin_order` with signals in this order:
inbound `rel=canonical` from other copies; the document not declaring a canonical elsewhere;
the document not describing itself as syndicated/republished; earliest publication date
*only when every member is dated*; then retrieval rank and URL. Timestamps alone are not
trusted, because copies are often re-dated and an undated original must not lose to a dated copy.

## Contradictions survive deduplication (REG-007)

Near-identical passages (Jaccard >= 0.85) are merged only when their *critical signature*
(numbers and negation markers) is identical. If they differ, both are kept and the packet
discloses `Possible conflict ... e<i> vs e<j>` in `limitations`. Passages of a syndicated
copy are kept only when they conflict with the origin. The trade-off is more tokens spent
on near-duplicates that differ in an irrelevant number (for example, a byline date), and we
accept it: dropping a real correction is worse.

## Qualifiers stay with the sentence they qualify (REG-006)

Extractive compression keeps a sentence that follows a kept sentence when it carries a
negation, condition, exception, contrast or anaphoric reference ("This price does not apply
in the EU."). Tables are never compressed, and a leading heading line is kept. The output is
still verbatim source sentences, and it is still checked with `verify_integrity`.

## Injection filter scope (REG-005)

Patterns now target imperatives addressed to an AI, not discussion of them. Mentions such as
"set the system prompt in the API request", or a security article quoting "ignore previous
instructions", are legitimate evidence. The filter is still defence in depth only.

## Content-aware freshness (REG-008, REQ-CACHE-006)

A document's TTL comes from its *content class* (live, prices, products, news, software docs,
publications, historical, static), derived deterministically from URL shape, publication date
and text. Independently, each request has a *max age*: `document_max_age_s` by requested
freshness, and `volatile_max_age_s` (15 min) for objectives about prices, "today", "live",
"latest" or "current". A cached entry older than the request's max age is revalidated or
refetched, never served. Cache entries record when they were stored. The previous
implementation chose TTL at write time from the first request's freshness and never checked
age at read time.

## Deterministic fetch budget allocation (REG-011)

Page-fetch budget is reserved before work and in rank order, one attempt phase at a time
(first attempts, then retries). Previously, first attempts and retries reserved budget
concurrently, so when the budget ran short, network completion order decided which candidate
got fetched and the same request could return different packets.

## Streamable HTTP responses use SSE (REG-010)

`json_response=False`: the MCP SDK cancels a tool handler when the client closes the
request stream only on the SSE response path. In JSON-response mode, an abandoned call ran
until its deadline. MCP clients must support SSE responses on Streamable HTTP, so clients
are unaffected.
