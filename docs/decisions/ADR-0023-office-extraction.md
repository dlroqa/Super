# ADR-0023: Opt-in DOCX, XLSX and PPTX extraction with ZIP and XML containment and part locators

- Status: **accepted**. Implemented, and **opt-in per format**: `security.documents.formats`
  may list `docx`, `xlsx` and `pptx` next to `pdf`. This is phase 3 of ADR-0019.
- Date: 2026-12-06
- Requirements: REQ-EXT-006 (Office part). Related: REQ-SEC-004, INV-007, INV-008, ADR-0021,
  ADR-0022.
- Directive: [V04 §23–§28](../specifications/V04_DIRECTIVE.md)

## Context

The authoritative specification asks for "isolated bounded document parser adapters (PDF etc.)"
and does not list Office formats. V04 §23 asks that the required formats be determined, modern
non-executable formats preferred, and legacy formats evaluated separately. ADR-0019 made DOCX
conditional on a measured PDF benefit. That benefit cannot be measured offline. The owner's V04
authorization explicitly covers "secure PDF and Office extraction", so the Office adapters are
implemented now, off by default, and each format is enabled separately.

## Decision

### Formats

| Format | Status | Reason |
|---|---|---|
| DOCX, XLSX, PPTX (OOXML, ISO/IEC 29500) | **implemented, opt-in** | ZIP plus XML, with no executable content in the non-macro types |
| DOCM, XLSM, PPTM (macro-enabled) | **refused** (`unsupported_type`, or `macro_enabled` when a DOCX contains `vbaProject.bin` or declares a macro content type) | executable content |
| DOC, XLS, PPT (OLE2 binary) | **refused** (`unsupported_type`, and `signature_mismatch` when served under an OOXML type) | a complex binary format with a long parser-CVE history; no pure-Python parser in the standard library; low value relative to its risk. Evaluated and not implemented |
| ODF (ODT, ODS, ODP) | not implemented | not requested; it would reuse the same container checks |
| Encrypted OOXML | refused (`signature_mismatch`: an OLE2 container, or `encrypted` for encrypted ZIP entries) | no keys |

### Parser: standard library only

`dre.evidence.office` uses `zipfile` and `xml.etree.ElementTree` (expat). It adds no dependency.
python-docx and openpyxl were not needed:

- they bring lxml (native code) and object models DRE does not use;
- openpyxl can evaluate nothing either, but it adds a larger surface.

It runs **only in an isolated worker** (ADR-0021), under the same CPU, memory and wall-clock
controls as PDF.

### Container checks, from the central directory, before anything is decompressed

| Check | Default (`security.documents`) | Outcome |
|---|---|---|
| Entry count | `office_max_entries` 2000 | `archive_limits` |
| Declared size per entry | `office_max_entry_bytes` 20 MB | `archive_limits` |
| Declared total size | `office_max_total_bytes` 50 MB | `archive_limits` |
| Compression ratio (entries over 1 MB) | `office_max_ratio` 100 | `archive_limits` (ZIP bomb) |
| Absolute paths, `..`, backslashes, drive letters, NUL, duplicate names | always | `unsafe_path` |
| Encrypted entries (ZIP flag bit 0) | always | `encrypted` |
| `[Content_Types].xml` and an `officeDocument` relationship to an existing part | always | `malformed_container` |
| Main part content type matches the declared format | always | `signature_mismatch` (an XLSX served as DOCX) |
| `vbaProject.bin` or a `macroEnabled` content type | always | `macro_enabled` |

When a member is read, its **actual** inflated size is bounded (`read(cap + 1)`) and the
running total is enforced again. Declared sizes are therefore never trusted.

### XML safety

Any part containing `<!DOCTYPE` or `<!ENTITY` is refused (`unsafe_xml`) before parsing. Entity
expansion (billion laughs) and external entities (XXE) are therefore impossible regardless of the
parser's defaults. Expat never fetches anything in any case.

### Nothing is executed, evaluated or followed

- Only the main part, its internal relationships, shared strings, worksheets, slides, footnotes
  and endnotes, and core properties are read.
- Relationships with `TargetMode="External"` are dropped before any lookup. This covers
  hyperlinks, remote templates (`attachedTemplate`) and linked images.
- Embedded objects (`word/embeddings/*`), media and nested archives are never opened. A test
  puts a marked document inside an embedding and checks that the marker never appears.
- Word field instructions (`w:instrText`, for example `INCLUDETEXT "http://…"`) and tracked
  deletions (`w:delText`) are not read.
- **Spreadsheet formulas are never evaluated.**
  - A formula cell with a stored value appears as
    `B4 1500 (cached result of =SUM(B2:B3); not recalculated)`.
  - A formula cell without one appears as `B5 (formula =B4*1.1; no stored value)`.
  - A plain stored value appears as `B2 1200`.
  - So a cached result is never presented as independently recalculated (V04 §23).

### Text and locators (V04 §25)

| Format | Part (locator) | Text |
|---|---|---|
| DOCX | `section=N`: a new section starts at each `Heading*` or `Title` paragraph; footnotes and endnotes form a final "Notes" section | paragraphs, with tables as `\| a \| b \|` rows |
| XLSX | `sheet=<percent-encoded name>` | `Sheet: <name>`, then one `\| A1 v \| B1 v \|` row per sheet row, with cell references |
| PPTX | `slide=N`, in `sldIdLst` order | paragraphs (`a:p`); speaker notes are not read |

- The worker returns `spans` of `[locator, start, end]`. PDF uses the same field with `page=N`
  (ADR-0022 was generalized from `page_spans`).
- **Span validation:** spans are validated as untrusted. They must be ordered, non-overlapping
  and within the text. The locator must match
  `^(page|slide|section)=[1-9][0-9]{0,5}$|^sheet=[A-Za-z0-9%._~-]{1,200}$`, so it cannot break
  out of the fragment or carry a scheme.
- **Segmentation:** passages are segmented per part.
- **Sources:** each cited part becomes its own source:
  - `url#slide=2`, `url#sheet=Q3%202025` or `url#section=3`;
  - the title is the document title, and `content_hash` is the document's hash.
- **Compatibility:** no schema change. The locator survives `dre-compact/1` and the cache.
- **Fragment semantics:** unlike RFC 8118 `#page=`, these fragments are a **DRE locator
  convention**, not a registered media-type fragment syntax. A browser ignores them. They tell
  the model and the user where in the file the passage is.

### Caps

`max_chars` is shared with PDF (`pdf_max_chars`). `office_max_parts` (500) caps sections, sheets
and slides, and `office_max_cells` (200,000) caps spreadsheet cells. Reaching a cap gives
`truncated`. The packet then says "A document was only partly extracted (page, part or text cap)",
which applies to PDF too.

## Evidence

- `tests/unit/test_office.py` covers:
  - DOCX sections, tables, footnotes and metadata;
  - active content not read: a remote template, an external link, an `INCLUDETEXT` field and
    deleted text;
  - XLSX cells, sheets, booleans and cached versus missing formula results;
  - PPTX slide order;
  - 16 hostile or unsupported containers, among them a ZIP bomb, billion laughs, XXE, three
    traversal forms, an encrypted entry, too many entries, a VBA project, a DOCX served as XLSX
    and OLE2;
  - nested embeddings, the part, character and cell caps, and the actual-size enforcement.
- `tests/security/test_office_isolation.py` runs the same through real workers: locators, verbatim
  slices, and a pool that keeps serving after hostile input.
- `tests/integration/test_office_engine.py` checks, on a generated corpus:
  - the engine cites `#sheet=Q3%202025`, `#slide=2` and `#section=N`, with the cached-formula
    label in the packet;
  - the compact projection is valid, and locators survive the cache;
  - each format is a separate opt-in, and isolation is required.
- `benchmarks/eval_documents.py`, validity kind `documents`, adds 24 generated Office documents
  (8 per format, with a fact planted in a known part) and 8 hostile Office files. A local run
  (not CI evidence) gave:
  - Office fact recall 1.0 and locator accuracy 1.0;
  - 17/17 hostile documents contained, PDF and Office together;
  - Office p50 1.1 ms.
- **CI:** [ci run 47667560140](https://github.com/dlroqa/Super/actions/runs/47667560140) and
  [benchmarks run 47667560204](https://github.com/dlroqa/Super/actions/runs/47667560204) on
  `fcf10d6` (Linux, 4 CPUs, 3 reps). `documents` is VALID_PASS:
  - Office fact recall 1.0 and locator accuracy 1.0;
  - 17/17 hostile documents contained;
  - Office p50 0.54 ms.
  - In the same workflow, the live-discovery job was INVALID_ENVIRONMENT because the provider
    probe returned no results. That job does not exercise document extraction.

## Limitations

- Fixtures are generated: minimal packages with no styles, themes or drawings. Documents from
  real Office applications are not measured. These kinds of content are not extracted:
  - text in text boxes inside DOCX drawings (`w:txbxContent` within `mc:AlternateContent` may be
    read twice or not at all);
  - SmartArt, charts, comments, headers and footers;
  - speaker notes;
  - XLSX rich-text runs inside cells, which are joined.
- Reading order follows document order. Multi-column page layout does not exist in OOXML text
  flow, but floating shapes in PPTX follow tree order, not visual order.
- XLSX dates are stored as serial numbers and are reported as stored (for example `45811`),
  without applying number formats. Percentages and currency formats are not applied either.
  This is a known fidelity gap.
- Hidden sheets, rows and slides are extracted like visible ones.
- Legacy binary and macro-enabled formats are refused, not parsed.
- No live A/B: whether Office sources help on real objectives is not measured.
