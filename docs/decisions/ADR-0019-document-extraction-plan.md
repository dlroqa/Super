# ADR-0019: Plan for isolated, bounded document extraction (PDF, Office)

- Status: **plan, phases 1–3 implemented**: the worker framework in [ADR-0021](ADR-0021-process-isolated-extraction.md),
  PDF in [ADR-0022](ADR-0022-pdf-extraction.md), and DOCX, XLSX and PPTX in
  [ADR-0023](ADR-0023-office-extraction.md). The owner's V04 authorization replaced the "measured
  PDF benefit" condition. Each phase has its own measured PR.
- Date: 2026-12-06
- Requirements: REQ-EXT-006 (isolated bounded document parser adapters). Related: REQ-SEC-004,
  REQ-SEC-005, REQ-BUD-004 (ADR-0017), INV-007, INV-008, INV-019.

## Context

DRE accepts only HTML, XHTML and plain text (`security.allowed_content_types`). PDF and Office
pages are refused and reported as fetch failures. Primary sources are often PDFs: standards,
papers and government reports. So the missing formats bear on the primary-source gap
(REQ-RANK-005).

Document parsers are a classic attack surface: malformed files, decompression and archive bombs,
deep object graphs, embedded scripts and external references. The current static HTML path runs
in-process, with input size limits and a cooperative CPU budget. That is not strong enough for
complex binary formats.

## Requirements for any document adapter

| Concern | Requirement |
|---|---|
| Isolation | Parse in a **separate worker process**, never in the server process. The worker gets the bytes and returns text, page numbers and metadata, and nothing else. |
| CPU | Hard limit: `RLIMIT_CPU` on POSIX, and a kill when the wall-clock deadline passes on every platform. This also gives HTML the hard limit that ADR-0017 does not provide. |
| Memory | `RLIMIT_AS` (or `RLIMIT_DATA`) on POSIX. On Windows, a job-object memory limit, or the format stays disabled there. |
| File size | Existing `max_download_bytes`, plus a separate per-format ceiling. |
| Decompression | PDF streams are decoded with an output cap. For Office, the ZIP central directory is checked first: total uncompressed size, entry count, per-entry compression ratio and nested archives, all before anything is extracted. |
| Malformed input | Any parser exception, timeout, kill or limit hit is recorded as an explicit `document_failed:<kind>` fetch failure (negative cache, `limitations`). It is never fatal. |
| Active content | Never execute or resolve macros, JavaScript, embedded files, form actions, external relationships (OOXML `TargetMode="External"`) or remote images. XML parsing has external entities disabled. |
| Network | The worker needs no network and must not resolve URLs found in the document. |
| Provenance | Each passage keeps its source URL. **Page attribution without a contract change:** a PDF source URL gets a `#page=N` fragment (RFC 8118 open parameters). A packet with passages from several pages uses one source per page range. A new evidence field would be a reviewed contract change. |
| Untrusted content | Extracted text passes the same injection filter and verbatim rules as HTML (INV-007, INV-009). |

## Candidate libraries (to be measured, not chosen)

| Format | Candidate | Licence (to confirm) | Notes |
|---|---|---|---|
| PDF | `pypdf` | BSD-3-Clause | Pure Python, page-level text. Historically susceptible to slow or looping parses on malformed files, so isolation is mandatory. |
| PDF | `pdfminer.six` | MIT | Pure Python, better layout analysis, slower. |
| PDF | `pypdfium2` (PDFium) | Apache-2.0 / BSD-3-Clause | Native code: fast and robust on real-world files, but a bigger binary footprint and a C attack surface. Isolation is mandatory. |
| PDF | PyMuPDF | AGPL-3.0 or commercial | **Excluded**: incompatible with an as-yet-unchosen project licence. The licence decision is the owner's. |
| DOCX | `python-docx` | MIT | ZIP plus XML. Needs ZIP pre-checks and hardened XML. |
| XLSX / PPTX | — | — | Deferred: little research value per byte, and a large surface. |

The selection criteria, measured on a fixture corpus:

- wheel size and transitive dependencies;
- worker start-up and per-page latency;
- peak RSS;
- text fidelity on the fixture PDFs;
- behaviour on a malformed and hostile corpus (truncated xref, recursive object streams,
  decompression bombs, a ZIP bomb DOCX, external relationships, macros).

## Phases

1. **Worker framework.** A bounded process pool with hard CPU, memory and wall limits, and kill
   on timeout. It is used first for HTML behind a setting (off by default), so the overhead
   against in-process extraction is measured on the existing benchmarks. Exit criterion: a hard
   limit is demonstrated in CI on a CPU-burning fixture, and overhead is reported.
2. **PDF, opt-in.** A `[pdf]` extra and `security.document_formats: [pdf]` (default empty). Then
   a hostile-file corpus under `tests/fixtures/documents`, regression tests for each hostile
   class, live benchmark A/B on primary-source objectives, and `#page=N` attribution.
3. **DOCX, opt-in.** Only if phase 2 shows a measured benefit.
4. **Browser rendering stays out.** REQ-SEC-005 (browser subrequest revalidation, sandbox) must be
   met before any browser touches untrusted live content (ADR-0011).

## Decision now

None for implementation. This ADR records the requirements and the plan. REQ-EXT-006 moves from
NOT_STARTED to IN_PROGRESS (planned), with no capability claimed. Static HTML extraction stays
the lightweight baseline.
