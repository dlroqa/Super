# `realworld_v1`: real documents with clear reuse terms (V05-RC §17–§21)

This corpus was acquired on 2026-12-08 under the owner's authorization. It replaces nothing:
`discovery_v1` and the generated document fixtures stay as they are.

- `corpus/`: 14 third-party documents, stored complete and unmodified:
  - 7 IETF RFCs (plain text);
  - 2 Python "What's New" pages and 2 PEPs (HTML);
  - 1 W3C Recommendation (HTML);
  - 1 U.S. EIA report (PDF, 58 pages) and its data tables (XLSX, 19 sheets).
- `corpus/index.json`: the fixture-backend index. Titles are the documents' own; **snippets
  were written by the benchmark author**.
- `sources.json`: provenance for every file (V05-RC §18), plus excluded sources and the reasons
  for excluding them.
- `objectives.jsonl`: 32 independently written objectives, 3 of them unanswerable.
  - Every expected value was checked against the document text before any engine run.
  - Partition: a seeded hash of the ID (`realworld_v1-2026-12-08`) gives 12 calibration and
    20 held-out.
  - No held-out label has been used for tuning.
- `NOTICE.md`: third-party notices. They do not license DRE-MCP.

## What this corpus is, and what it is not

- **Real documents, synthetic search.** Search is the fixture backend's BM25 over these 14
  documents. It is **not** a snapshot of a live search engine. Live result lists (DEV-007)
  still need live SearXNG, which only the label-gated workflow runs. Their storage terms are
  also untested.
- **Small and uneven.** 14 documents, mostly standards and release notes.
  - There is no genuine cross-document conflict: the one available, RFC 7231 against RFC 9110,
    falls under unverified pre-TLP-5.0 terms.
  - There are no real DOCX or PPTX files with clear terms.
  - Results must not be generalized.
- **Replay is hash-checked.** `benchmarks/eval_realworld.py` refuses to score a file whose
  SHA-256 differs from `sources.json` (INVALID_ENVIRONMENT).
