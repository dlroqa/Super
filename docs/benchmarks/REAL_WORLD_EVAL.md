# Real-world corpus evaluation, `realworld_v1` (V05-RC §17–§22)

> **Corrective addendum (2026-12-08, ADR-0031).** The figures and findings below are the
> historical baseline and are kept unchanged. Per-stage attribution
> ([before](../../benchmarks/reports/corrective/attribution_before/attribution.md),
> [after](../../benchmarks/reports/corrective/attribution_after/attribution.md)) led to
> REG-040–REG-044. Re-measured on one machine, true `main` against the corrective branch:
> recall 0.379 → 0.621 (quick), 0.431 → 0.672 (standard); held-out 0.444 → 0.556 and
> 0.528 → 0.639; incorrect COMPLETE 4 → 0 per mode; abstention 3/3 unchanged. Findings 2, 3 and 4
> below are corrected; finding 1's remaining loss is evidence selection (11 of 31 values in
> quick). The held-out labels were seen during attribution (see ADR-0031).

**What this is:**

- Deterministic replay of 14 real third-party documents, with clear reuse terms, acquired on
  2026-12-08 ([dataset](../../benchmarks/datasets/realworld_v1/README.md),
  [provenance](../../benchmarks/datasets/realworld_v1/sources.json)).
- 32 independently written objectives: 12 calibration and 20 held-out, 3 of them unanswerable.

**What it is not:**

- It is not a live-search evaluation. Search is the fixture backend's BM25 over the 14
  documents.
- It is not a broad sample: standards, Python release notes and one government report.
- Results must not be generalized.

Every figure below comes from `benchmarks/eval_realworld.py`. Local run: Python 3.14, Linux
x86_64. CI: the benchmarks workflow fixture job (see IMPLEMENTATION_STATUS for the run). Engine
settings: process isolation, PDF and XLSX enabled, default limits, cache off.

## Retrieval and evidence (local run)

| Partition / mode | Fact recall | COMPLETE | Incorrect COMPLETE | Abstention when unanswerable | Primary among candidates | Primary in packet | Packet bytes (p50) | Backend ms (p50) | CPU ms (p50) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| all / quick | 0.379 | 9 | **4** | 3/3 | 1.0 | 0.897 | 2,432 | 876 | 786 |
| all / standard | 0.431 | 10 | **4** | 3/3 | 1.0 | 1.0 | 4,241 | 1,770 | 2,031 |
| held-out / quick | 0.444 | 2 | 0 | 2/2 | 1.0 | 0.889 | 2,416 | 1,011 | 888 |
| held-out / standard | 0.528 | 3 | 0 | 2/2 | 1.0 | 1.0 | 4,174 | 1,893 | 2,133 |

## Findings, including the unfavourable ones

1. **The primary source is found; its fact often is not.**
   - The primary is always among the candidates, and in the packet in 90–100 % of cases.
   - Fact recall is only 0.38–0.53. Most misses are on long documents.
2. **The REG-030 analysis cap truncates long specifications.**
   - `max_analyzed_chars_per_document` (200,000) bounds in-process CPU (REG-030), but RFC 9110
     is 502,907 characters.
   - The definitions of 413 and 422 are at offsets 362,504 and 367,801. The only "418
     (Unused)" inside the cap is the table-of-contents line.
   - The packet discloses "only partly extracted", but the answer is lost. **This is a direct
     trade-off between the CPU bound and recall**, invisible on the synthetic corpora, whose
     pages are short.
3. **4 incorrect COMPLETEs in each mode, all in the calibration partition:**
   - q24 and q25: a release-schedule page has many dates. The "release date" slot was
     satisfied by another date (a release candidate's) in a passage that names the release, so
     the expected final-release date was missing. This is **incorrect value association**.
   - q27: the report PDF was killed at the CPU limit (finding 4), and a number from the XLSX data
     tables satisfied the quantity slot. **The value was not associated with the entity**
     (Brent price, 2026).
   - q17: "16-byte array" satisfied neither the recall label nor a size slot, yet the fact
     terms matched a passage without the value.
   - The synthetic corpora never showed these. Coverage is lexical, and associating a value
     with its entity needs a semantic step that is not in the feature freeze's scope. **They are
     recorded as open defects, not fixed** (KNOWN_LIMITATIONS).
4. **A real 58-page PDF exceeds the default per-document CPU allowance.**
   - Direct extraction of the EIA report takes **5.7 s** of CPU, against a
     `cpu_s_per_document` of 2 s.
   - Under `process` or `strict`, the worker is killed and the page skipped, with a disclosure.
   - Generated PDF fixtures (≤ 10 pages) never reached the limit. Real reports need a higher
     allowance or page-level streaming. That is an operator setting; no default was changed.
5. **The XLSX hits the text cap.** 19 of 28 sheets were read before the 1,000,000-character cap,
   which is disclosed as truncated. Expected values were found with sheet attribution
   (`#sheet=1tab`, `#sheet=Dates`). The same number (14.3) occurs on unrelated sheets, so a
   numeric match alone is not attribution.
6. **Unanswerable questions:** 3/3 abstained (PARTIAL) in both modes. No COMPLETE was given for
   an absent fact.
7. **Quick against standard:** standard raises recall (0.379 → 0.431) at about twice the packet
   size and backend time. Standard CPU (p50 about 2 s) is near the standard profile's 5 s
   budget on long documents.

## Document validation (§21)

| Document | Parts read | Characters | Extraction CPU | Expected facts found | Attribution |
|---|---|---:|---:|---|---|
| EIA STEO report, PDF, 58 pages | 58/58 | 242,194 | 5.7 s (> 2 s default) | 3/3 | `#page=3`, `#page=4` |
| EIA STEO tables, XLSX, 28 sheets | 19/28 (text cap) | 999,091 | 0.2 s | 2/2 | `#sheet=Dates`, `#sheet=1tab` |

- PDF text quality: the cover page has kerning artifacts ("Novem ber 202 6"). Body text and
  tables extract cleanly.
- Table rows keep their values but lose their column headers ("Solar 7% 8% 10%"). A year-specific
  value therefore needs the row and its header together, which passage selection does not
  guarantee.
- XLSX formulas are not evaluated; their cached results are labelled as such.
- Excluded:
  - no real DOCX or PPTX with clear terms was found, so those formats are validated on generated
    fixtures only;
  - no OCR or visual model was used.

## Comparison with the synthetic evaluation

| Aspect | Synthetic (`discovery_v1`, generated documents) | Real (`realworld_v1`) |
|---|---|---|
| Document length | short pages, all under the analysis cap | up to 503k characters; caps bind |
| Primary discovery | the main difficulty (site-only, ranked low) | easy in a 14-document corpus |
| Incorrect COMPLETE | 3 / 384, from an ambiguous label | 4 / 32 per mode, from value association and a CPU kill |
| PDF CPU | well under 2 s | 5.7 s for one report |

The synthetic corpora under-represent long documents, many dates and numbers per page, and
heavy PDFs. They over-represent search difficulty.

## Source-discovery admission (§22)

The authoritative-discovery default (off) and the source-hint contract (not admitted) are
unchanged. In this corpus the primary source was always among the candidates, so it cannot test
discovery. No budget or default was changed.
