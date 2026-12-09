# `realworld_v2`: untouched validation partition with real search snapshots (corrective §9–§10)

**Status (2026-12-08): objectives committed first (`7f86161`); real search results recorded;
page acquisition BLOCKED.**

- Recorded: 33 queries DRE issued live (16 objectives x quick and standard), with 150 ranked
  Wikipedia results (`snapshot/searches.json`). These are actual search results, not simulated
  search.
- **Blocked:** every page fetch (106) was refused by Wikimedia with HTTP 403: "Please respect our
  robot policy https://w.wiki/4wJS". The policy asks automated clients for a User-Agent with
  contact information. DRE's User-Agent is a generic product string, and adding a contact (the
  owner's e-mail or a project URL) needs the owner's approval. The refusal was not circumvented
  (no other client or User-Agent was tried for pages). `snapshot/pages.json` records the attempts.
- **Owner action to unblock:** approve a contact string for the acquisition run's User-Agent (used
  only by `benchmarks/snapshot_realworld.py record`, not by the product), or name another source
  whose terms permit automated retrieval and redistribution.
- No packet from the recording run was stored or inspected, and no replay was scored: without
  pages, the partition cannot measure page-level recall.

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
