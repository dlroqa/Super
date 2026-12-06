# ADR-0022: Opt-in PDF extraction in isolated workers, deterministic format routing, page attribution

- Status: **accepted**. Implemented, and **opt-in**: `security.documents.formats: []` by
  default. This is phase 2 of ADR-0019. Office formats are not implemented (see below).
- Date: 2026-12-06
- Amended by [ADR-0023](ADR-0023-office-extraction.md): `page_spans` (integers) became generic
  locator `spans` (`["page=N", start, end]`), and `page_count`/`pages_read` became
  `parts_total`/`parts_read`. The behaviour is unchanged.
- Requirements: REQ-EXT-006 (PDF part). Related: REQ-SEC-004, INV-007, INV-008, INV-019,
  ADR-0021.
- Directive: [V04 §22, §24, §25, §26, §27, §28](../specifications/V04_DIRECTIVE.md)

## Context

Primary sources are often PDFs: standards, technical reports and regulatory filings. DRE refused
every non-HTML type. ADR-0019 set the conditions for any document parser: isolation, hard limits,
explicit failures and page attribution without a contract change. ADR-0021 then provided the
worker framework.

## Decision

### Parser: pypdf (BSD-3-Clause), behind the `pdf` extra

| Criterion (V04 §22) | pypdf 6.21 | pdfminer.six | pypdfium2 | PyMuPDF |
|---|---|---|---|---|
| Licence | BSD-3-Clause | MIT | Apache-2.0 / BSD-3 | AGPL-3.0: **excluded** |
| Dependencies | none (pure Python) | `charset-normalizer`, `cryptography` | native PDFium binary | native MuPDF |
| Attack surface | Python only, with configurable caps on decompression, arrays, page trees and XObjects; `jbig2dec` can be disabled | Python only | C++ | C |
| Platforms | everywhere Python runs | same | wheels per platform | wheels per platform |
| Page attribution | per-page `extract_text()` | per-page layout | per page | per page |

- pypdf was chosen for its zero dependencies, a licence compatible with any choice the owner
  might make, a pure-Python surface and explicit resource caps.
- pdfminer.six and pypdfium2 were **not measured**. Their accuracy on real-world layouts may be
  better, and a comparison on a licensed real-world corpus remains future work.
- The licence decision for the project itself stays with the owner. pypdf is an optional extra
  (`uv sync --extra pdf` or `pip install '.[pdf]'` from a checkout), and a test dependency in CI.

### Routing (V04 §24): `dre.evidence.documents.route`

Routing uses the declared HTTP content type **and** the leading bytes. File names and URL
extensions are never inputs.

| Declared type | Leading bytes | Result |
|---|---|---|
| `application/pdf` | `%PDF-` within 1024 bytes | `pdf`, if enabled, otherwise `content_type` failure |
| `application/pdf` | anything else | `signature_mismatch` |
| `text/html`, `application/xhtml+xml`, `text/plain` | `%PDF-`, ZIP, OLE2, gzip or ELF signature | `signature_mismatch`: contradictory metadata is rejected, not guessed |
| anything else, including `application/octet-stream`, ZIP and OOXML | | `unsupported_type`. Archives are never unpacked, and generic types are never sniffed |

- **Fetcher:** document types have their own download and decompression ceiling,
  `max_document_bytes` (10 MB). HTML keeps `max_download_bytes`. The body is kept as bytes, and
  `Accept` advertises PDF only when it is enabled.
- **Cost:** PDF bytes are charged to the request byte budget like any download.

### Extraction (V04 §22): `extract_pdf_sync`, only in a worker

- `extract_document` sends a PDF to the worker pool, base64-encoded in the JSON frame (no
  pickle). With isolation `off` it raises `ExtractionUnavailable("isolation_off")`. A setting
  that enables PDF without isolation is a configuration error at load time.
- **pypdf configuration:**
  - `jbig2dec_binary=None`, so no external decoder runs (and `RLIMIT_NPROC` would refuse it
    anyway);
  - every stream decoder is capped at `pdf_max_stream_bytes` (50 MB);
  - decoding work is capped at 4× that.
- **Read only:** only the text layer of each page is read, with `PdfReader(strict=False)` and
  `page.extract_text()`. Forms, annotations, link and launch actions, JavaScript, embedded files
  and attachments are never read. A test plants markers in each of them and checks that none
  reaches the text.
- **Caps:**
  - `pdf_max_pages` (200) and `pdf_max_chars` (1,000,000);
  - the worker's `max_output_chars`, CPU allowance, `RLIMIT_AS` and wall-clock kill from
    ADR-0021.
  - Reaching a page or character cap gives `truncated: true`. The packet then says "A PDF was
    only partly extracted (page or text cap); its evidence covers the extracted part only." It
    never claims complete extraction.
- **Outcomes are explicit and negatively cached:**

  | Case | Outcome |
  |---|---|
  | Malformed, truncated or decompression limit hit | `parse_error` |
  | Encrypted, unless the user password is empty | `encrypted` |
  | Image-only or scanned | `no_text_layer` (there is no OCR in the baseline) |
  | Bytes do not match the declared type | `signature_mismatch` |
  | Limits of ADR-0021 | `cpu_limit`, `memory_limit`, `wall_timeout`, `output_too_large` |

  Each appears in `limitations`, for example "A document could not be extracted (encrypted); it
  was skipped."
- **Metadata and integrity:**
  - The info dictionary title is used, and its modification or creation date becomes
    `published_at`. Both are optional, and a damaged info dictionary never fails the document.
  - Control characters are stripped per page.
  - Extracted text then passes the same injection filter, integrity verification and coverage
    logic as HTML.

### Page attribution (V04 §25): no contract change

- Pages are joined with a blank line. The worker returns `page_spans`, which give each page's
  `[number, start, end]` in the joined text. These are validated as untrusted output: 1-based,
  ordered, non-overlapping and within the text. Otherwise the result is `malformed`.
- Passages are segmented **per page**, so no passage spans two pages. Each passage carries its
  page internally (`Passage.page`).
- When the packet is built, each cited page of a PDF becomes its own `sources[]` entry:
  - `url` is the document URL with an RFC 8118 fragment `#page=N`;
  - `title` is the document title, unchanged (not repurposed);
  - `content_hash` is the document's hash, the same for every page;
  - `published_at` and `retrieved_at` are as for any source.
- No field is added or repurposed, so `schema_version` is unchanged. Compact sources keep the URL,
  so the page survives `dre-compact/1` (a test verifies the projection).
- The per-document passage cap (`max_passages_per_source`) still counts the whole document. Pages
  of one PDF do not multiply its share of the packet.
- The cache stores `page_spans`, `page_count`, `pages_read` and `truncated` with the document.
  A warm request re-segments by page and produces identical evidence (a test checks this).
- The document cache key includes the enabled formats (`|docs=pdf`) as well as the isolation
  mode (V04 §28). A negative `content_type` entry recorded while PDF was disabled therefore never
  hides a PDF after it is enabled.

### Settings

`security.documents` (`config/security.yaml`): `formats` (`[]` or `[pdf]`),
`max_document_bytes`, `pdf_max_pages`, `pdf_max_chars` and `pdf_max_stream_bytes`. The
environment variable is `DRE_DOCUMENT_FORMATS=pdf`. Enabling PDF requires
`defaults.isolation.mode` `process` or `strict`.

## Evidence

- `tests/unit/test_documents.py` (27 tests) covers:
  - the routing matrix;
  - pages, numbers with units, the footnote, the negation and metadata;
  - active content not extracted;
  - image-only, encrypted (user password and owner-only) and malformed documents;
  - decompression bomb, page cap and character cap.
- `tests/security/test_pdf_isolation.py` (17 tests) covers:
  - the same documents through real workers, with page slices verbatim;
  - a pool that keeps serving after each hostile document;
  - output over the worker cap and the in-process refusal;
  - validation of untrusted `page_spans` and counts, and malformed PDF output.
- `tests/security/test_document_fetch.py` (6 tests) covers:
  - opt-in types and the `Accept` header;
  - the document ceiling (declared and streamed), with HTML keeping its own ceiling;
  - other binary types still refused.
- `tests/integration/test_pdf_engine.py` (9 tests) covers:
  - the engine on a generated corpus, with `#page=2` in canonical and compact packets and the
    same hash for every page;
  - the cache round-trip and the default-off behaviour;
  - the isolation requirement;
  - disclosure of encrypted, image-only, HTML-served-as-PDF, PDF-served-as-HTML and partial
    documents.
- `benchmarks/eval_documents.py` measures 24 generated reports of 2–8 pages, each with one fact
  planted on a known page, plus 9 hostile documents. Validity kind `documents` requires fact
  recall 1.0, page attribution 1.0 and every hostile document contained. A local run (not CI
  evidence) gave:
  - fact recall 1.0 and page attribution 1.0;
  - 9/9 hostile documents contained, with the pool healthy after each;
  - PDF p50 6.1 ms against 3.0 ms for the same text as HTML;
  - 769 pages/s, worker CPU 1.2 ms per page and worker peak RSS 78 MB;
  - the 200 MiB bomb stopped at the stream cap in 23 ms.

CI ([benchmarks run 47666364267](https://github.com/dlroqa/Super/actions/runs/47666364267) on `3cc432f`; `documents` VALID_PASS):

- fact recall 1.0 and page attribution 1.0;
- 9/9 hostile documents contained;
- PDF p50 2.38 ms against 1.28 ms for the same text as HTML;
- 1917 pages/s and worker CPU 0.48 ms per page;
- worker peak RSS 122 MB;
- the bomb stopped in 13 ms.

The new tests passed on the Linux, macOS and Windows unit runners
([ci run 47666363725](https://github.com/dlroqa/Super/actions/runs/47666363725)).

## Limitations

- Fixtures are generated: simple one-column Helvetica text. Real-world layouts (multi-column,
  ligatures, CID fonts, tables drawn as graphics) are **not measured**. pypdf may misorder
  columns or split table cells. Tables come out as text lines, not structured cells.
- There is no OCR, so scanned PDFs give `no_text_layer`. Encrypted PDFs with a user password are
  not opened.
- PDF is opt-in and requires isolation. On macOS memory is not hard-limited, and on Windows
  neither CPU nor memory is, so there the pypdf caps and the wall-clock kill are the only bounds
  (ADR-0021).
- The fixture search backend indexes a PDF's title and snippet only, not its text.
- No live A/B on primary-source objectives has been run. The live suite has no objective whose
  primary source is a PDF, so the benefit for the primary-source gap is **not demonstrated**.
- Office formats (DOCX, XLSX, PPTX) are not implemented. Their ZIP and XML containment
  requirements (V04 §23) are tracked by REQ-EXT-006, and ADR-0019 phase 3 makes them conditional
  on a measured PDF benefit.
