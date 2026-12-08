# `realworld_v2`: untouched validation partition with real search snapshots (corrective §9–§10)

**Status: objectives written and committed before any acquisition or engine run.**

- `objectives.jsonl`: 16 objectives (14 answerable, 2 unanswerable), written by the benchmark
  author on 2026-12-08 without looking at any search result, page or packet for them. They were
  written after the REG-040–REG-044 corrections, so no correction was tuned on them. Partition:
  `validation` (all 16). Single author; not independent of the engine's author.
- Expected values are the author's knowledge. They are checked against the acquired page text
  before scoring; a value that does not occur is reported (INVALID_LABELS), not silently edited.
- `primary` is filled after acquisition from the recorded result lists (the Wikipedia article
  about the objective's subject), before any packet is inspected.

Acquisition plan (corrective §10): a local SearXNG restricted to the Wikipedia engine; DRE runs
live once per objective and mode with a recording wrapper; stored: query, rank, URL, title,
snippet, retrieval time and SHA-256 of every result list and fetched page. Wikipedia text is
CC BY-SA 4.0; see `NOTICE.md` once acquired.
