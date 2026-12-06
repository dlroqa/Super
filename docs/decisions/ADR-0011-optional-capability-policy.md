# ADR-0011: Optional capability policy (Crawl4AI, semantic rankers, LLMLingua)

- Status: accepted
- Date: 2026-12-05
- Kind: architecture decision (Phase 5; REQ-EXT-005, REQ-RANK-006, REQ-QRY-005, REQ-EVD-003)

## Decision

The lightweight baseline stays the default. It uses static extraction, lexical BM25 with fusion,
extractive compression and no models. No optional capability is enabled automatically: not by
detecting an installed package, not by profile, and not by request.

Each optional capability may be added only when it has all of the following:

1. **Independent configuration.** It needs its own `enabled: false` switch in `config/`, which
   only an administrator can set. Requests cannot turn it on, because web content and callers
   must not change execution policy (INV-008).
2. **Optional dependencies.** They go in a separate `pyproject` extra and are imported lazily.
   The base install, wheel and container must not change size or behaviour.
3. **Resource budgets.**
   - Per-call time, memory and concurrency limits.
   - Browser calls count against the existing `browser_calls` budget, which is 0 in every
     profile today.
   - Model inference has a CPU-time cap.
   - Exceeding a limit falls back to the baseline and is disclosed in `limitations`.
4. **Security.**
   - A browser (Crawl4AI) runs sandboxed and out of process. Every subrequest is revalidated
     by the SSRF policy (REQ-SEC-005), and downloads, scripts and storage are off.
   - Models are loaded from pinned, hash-checked local files and never downloaded at request
     time.
5. **Acceptance criteria**, written before the work starts. They state the target metric and
   the threshold that justifies enabling the capability. Examples:
   - JavaScript-only pages recovered;
   - recall or citation precision improved on a labelled set;
   - tokens reduced while numeric integrity stays 1.0.
6. **Regression tests.**
   - Tests with the capability disabled: behaviour stays byte-identical to the baseline.
   - Tests with it enabled: limits, fallback and integrity hold.
7. **A comparative benchmark** in the `benchmarks` workflow, baseline against capability, on
   the same cases. It reports quality, latency, CPU, memory and dependency size, and is cited in
   the README before any claim is made.
8. **A documented decision.** An ADR records enable or disable, with the measured reasons. A
   capability that misses its criteria stays experimental and disabled.

## Current state

| Capability | Status | Reason |
|---|---|---|
| Crawl4AI / browser rendering | not implemented, disabled | Needs a sandbox and subrequest revalidation (REQ-SEC-005); JavaScript-only pages are reported as `snippet_only` |
| Semantic ranking / dedup (embeddings, cross-encoders) | not implemented, disabled | No labelled relevance set yet to show benefit over BM25 (REQ-RANK-005/006) |
| LLMLingua-2 compression | not implemented, disabled | Token-level compression can alter numbers and qualifiers. Extractive compression is integrity-checked (ADR-0004), and live runs needed none at the default allowance |
