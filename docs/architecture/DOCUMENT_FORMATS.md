# Supported document formats and parser security validation

This page records which document formats DRE parses and how each parser is validated against
hostile input. It is required by V05 §20. Decisions are in
[ADR-0021](../decisions/ADR-0021-process-isolated-extraction.md) (isolation),
[ADR-0022](../decisions/ADR-0022-pdf-extraction.md) (PDF) and
[ADR-0023](../decisions/ADR-0023-office-extraction.md) (OOXML).

## Format matrix

| Format | Content types | Default | Parser | Where it runs | What is extracted | Never done |
|---|---|---|---|---|---|---|
| HTML / XHTML | `text/html`, `application/xhtml+xml` | on | trafilatura (lxml) | in-process thread by default; isolated worker when `isolation.mode` is `process` or `strict` | main text, tables, title, date, declared canonical URL | scripts, styles, forms, external resources, network fetches by the parser |
| Plain text | `text/plain` | on | none | in-process | the text, control characters stripped | — |
| PDF | `application/pdf` | off (`documents.formats`) | pypdf | isolated worker only | text layer per page, title, date | OCR, JavaScript, forms, annotations, actions, attachments, external decoders (JBIG2) |
| DOCX | WordprocessingML | off | standard library (`zipfile`, `ElementTree`) | isolated worker only | sections, tables, footnotes, core properties | macros (rejected), embedded objects, nested archives, remote templates, external relationships, fields |
| XLSX | SpreadsheetML | off | standard library | isolated worker only | sheets, cell values, cached formula results (marked as formulas) | formula evaluation, macros, external links, embedded objects |
| PPTX | PresentationML | off | standard library | isolated worker only | slides in presentation order, text frames, tables | macros, media, embedded objects, external relationships |
| Anything else | e.g. legacy OLE2 `.doc`/`.xls`, ODF, gzip, executables | — | none | — | rejected (`unsupported_type` or `signature_mismatch`) | the content is never decoded as text |

The file name is never trusted. The route needs both the declared content type and the leading
signature bytes (`documents.route`).

## Limits (config/security.yaml)

| Limit | Default | Outcome when reached |
|---|---|---|
| `max_download_bytes` (HTML) / `documents.max_document_bytes` | 3 MB / 10 MB | download stopped, document skipped |
| `max_parse_chars` | 2,000,000 | HTML truncated before parsing |
| `defaults.max_analyzed_chars_per_document` | 200,000 | analysis capped, disclosed as partial (REG-030) |
| `pdf_max_pages`, `pdf_max_chars` | 200, 1,000,000 | disclosed partial extraction |
| `pdf_max_stream_bytes` | 50 MB | stream decoding stops (decompression bombs) |
| `office_max_entries`, `office_max_total_bytes`, `office_max_entry_bytes`, `office_max_ratio` | 2000, 50 MB, 20 MB, 100 | `archive_limits`, checked before decompression and again on actual bytes |
| `office_max_parts`, `office_max_cells` | 500, 200,000 | disclosed partial extraction |
| `isolation.cpu_s_per_document`, `memory_mb`, `max_output_chars` | 2 s, 768 MB, 2,000,000 | `cpu_limit`, `memory_limit`, output rejected (process/strict modes) |

## Hostile-input coverage (V05 §20)

| Threat | HTML | PDF | DOCX / XLSX / PPTX | Tests |
|---|---|---|---|---|
| Malformed structure | fuzz | fuzz, truncated, garbage | fuzz (container bytes, XML tokens, well-formed XML trees), truncated ZIP | `tests/security/test_parser_fuzz.py`, `tests/unit/test_documents.py`, `tests/unit/test_office.py` |
| Invalid encoding | invalid UTF-8, NUL and control characters | fuzz | invalid UTF-8 in parts, unknown declared encoding (REG-032) | `test_parser_fuzz.py` |
| Excessive nesting | 100,000-level `div`, unclosed nesting | — | 5,000 unbalanced levels (rejected), 4,000 balanced levels (bounded) | `test_parser_fuzz.py` |
| Oversized input | `max_parse_chars` truncation | page and character caps | per-entry and total size on actual bytes | `test_documents.py`, `test_office.py` |
| Decompression bomb | — | 200 MiB stream from about 200 KB | 200 MB ZIP entry, ratio guard | `test_documents.py`, `test_office.py`, `benchmarks/eval_documents.py` |
| ZIP path traversal | — | — | `..`, absolute, drive, backslash, NUL, duplicate names | `test_office.py` |
| XML entity attacks | — | — | billion laughs, external entity (any DTD or ENTITY rejected) | `test_office.py` |
| Invalid relationship targets | — | — | traversal, absolute, `file:`, remote, empty targets never followed | `test_parser_fuzz.py`, `test_office.py` |
| Encrypted documents | — | RC4/AES with user password rejected; owner-only opens | encrypted ZIP entries rejected | `test_documents.py`, `test_pdf_isolation.py`, `test_office.py` |
| Unsupported formats | — | signature mismatch | OLE2, macro-enabled, unknown kind | `test_documents.py`, `test_office.py` |
| Excessive output | — | worker output cap | worker output cap, parts and cells caps | `test_pdf_isolation.py`, `test_office.py` |
| CPU-intensive documents | measured, see below | hard CPU limit in workers | hard CPU limit in workers | `test_parser_sandbox.py`, `test_isolation.py` |
| Memory-intensive documents | — | `RLIMIT_AS`, cgroup OOM kill (`killed`) | same | `test_strict_profile.py`, `scripts/container_strict_check.py` |
| Parser crashes | contained | any parser error becomes `parse_error`, worker recovers | only `DocumentRejected` may escape (REG-032) | `test_parser_fuzz.py`, `test_*_isolation.py` |
| Resource cleanup | — | worker replaced after a memory error; pool serves the next request | same | `test_parser_fuzz.py`, `test_isolation.py` |
| Active content | scripts never run | JavaScript, embedded files, links not extracted | macros rejected, embeddings and nested archives never opened | `test_documents.py`, `test_office.py` |

### Fuzzing method

- **Seeds:** fixed strings such as `office/docx/xml_tree`, so every case reproduces.
- **Strategies:** byte flips, deletions, insertions and duplications; XML token injection inside a
  valid ZIP; well-formed XML tree mutations, including hostile attribute values and nesting up
  to 500 levels.
- **Volume:** about 3,000 cases in about 4 s, run on every CI `unit` job. No uncontrolled or
  open-ended fuzzing, and nothing touches a network service.
- **Reproductions:** the minimal REG-032 cases are kept in the test file. They are generated from
  synthetic fixtures, and no third-party documents are stored.

Exploratory runs before the suite was fixed (local, not CI evidence):

| Format | Cases | Unexpected exceptions before REG-032 | After | Worst time per case |
|---|---:|---:|---:|---:|
| DOCX/XLSX/PPTX, container bytes | 1,200 before, 3,000 after | 24 `zlib.error`, 2 `NotImplementedError` | 0 | 2 ms |
| DOCX/XLSX/PPTX, XML tokens | 4,500 | 12 `LookupError` | 0 | 1 ms |
| DOCX/XLSX/PPTX, well-formed trees | 6,000 | 0 | 0 | 7 ms |
| PDF, bytes | 400 | parser errors only (documented, contained as `parse_error`) | same | 83 ms |
| HTML, bytes | 400 | 0 | 0 | 107 ms |

### CPU-intensive HTML (measured; limitation)

Trafilatura checks `max_tree_size` on its *output* tree, after the main extraction work. A
2,000,000-character page, the largest accepted, therefore costs a lot of CPU when it holds many
small elements. Measured locally, single run, service-thread CPU:

- 400,000 `<p>` elements: **9.2 s**;
- 150,000 links: 3.3 s;
- 100,000-level nesting and comment bombs: under 0.2 s.

With `isolation.mode: off` (the default) the CPU budget is cooperative (ADR-0017). The request
stops waiting after `extraction_timeout_s` (5 s), but the abandoned thread runs to completion and
holds one of the `max_concurrent_extractions` slots. With `process` or `strict` the worker is
killed at `cpu_s_per_document` (2 s). See KNOWN_LIMITATIONS. A pre-parse element bound was not
adopted: it would change results for legitimate pages whose boilerplate trafilatura prunes.

## Real-world documents

All parser accuracy and performance figures in this repository (README, `eval_documents.py`) come
from **generated** fixtures: single-column text PDFs and minimal OOXML packages. Accuracy and
speed on files produced by real Office applications or complex PDF layouts are **not measured**.
Adding real documents needs material whose licence permits redistribution in a public repository.
Choosing those sources is an owner decision. Until then, no third-party documents are committed.
