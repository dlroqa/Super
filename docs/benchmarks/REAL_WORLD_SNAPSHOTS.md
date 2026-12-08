# Real-world retrieval snapshots: methodology (V05 §11)

**Status (2026-12-08, corrective §10): real search result lists recorded, their pages not.** `realworld_v2` holds 33 live English-Wikipedia result lists (150 results, CC BY-SA 4.0) recorded by `benchmarks/snapshot_realworld.py`. Every page fetch was refused by Wikimedia's robot policy (HTTP 403), which asks for a User-Agent with contact information. That needs owner approval, so no page-level replay is scored ([dataset](../../benchmarks/datasets/realworld_v2/README.md)). Earlier status: **real documents acquired; real search snapshots not acquired.** The owner authorized storage (V05-RC §17). `realworld_v1` holds 14 documents with verified reuse terms, replayed with hash checks ([REAL_WORLD_EVAL.md](REAL_WORLD_EVAL.md)). Search over them is the fixture backend's BM25, not a recorded search engine. The text below is the original methodology, unchanged.

Earlier status: **methodology defined, corpus not acquired.** Every retrieval and ranking figure in this
repository so far comes from synthetic, single-author corpora (`discovery_v1`, the ranking
calibration set) or from small live runs. This page defines how a real-world evaluation corpus
would be built, stored and replayed. It also states what blocks acquisition.

## What a snapshot is

For each question, one recorded search and fetch, replayed deterministically later:

| Field | Stored | Why |
|---|---|---|
| question, required facts, expected values, case type | yes | evaluation target; written by the benchmark author |
| partition (`calibration`, `heldout`, `regression`) | yes | assigned before any tuning (see Leakage) |
| provider, engine set, query string, acquisition time (UTC) | yes | reproducibility and freshness |
| result order: rank, URL, canonical URL, title | yes | candidate-level metrics (discovery, ranking) |
| snippet | **hash only**, plus text when the source's terms permit | snippets are third-party text |
| fetched page: final URL, status, content type, byte length, SHA-256 | yes | detects drift and corrupted replays |
| extracted passages | **hash and span offsets only**, plus text when reuse is permitted | packet-level metrics need the text at replay time |
| source metadata: publisher, licence or terms URL, reuse class | yes | provenance (see Reuse classes) |
| primary-source label and its justification | yes | primary-inclusion metrics |

### Reuse classes

| Class | Examples | What may be committed to this public repository |
|---|---|---|
| `public-domain` | US federal government works | page text |
| `open-licence` | CC BY / CC0 documentation, IETF RFCs (under the IETF Trust's terms), Apache-licensed docs | page text with attribution, within the licence |
| `restricted` | news, most vendor docs, research publishers | metadata and hashes only; text is kept **outside** the repository (operator storage) or re-fetched at replay time |

## Coverage

The required case types (V05 §11):

- technical documentation;
- official specifications and standards organizations;
- government publications;
- research publications;
- release announcements;
- product documentation;
- historical, numerical and version-specific facts;
- unanswerable questions;
- conflicting sources;
- secondary-source alternatives;
- misleading snippets.

Each case type needs at least 3 questions per partition, about 120 questions in total.

## Leakage control

Partitions are assigned by a seeded hash of the question ID before any engine run, and are
recorded with the snapshot.

- Calibration may be used to choose weights or thresholds.
- Held-out is evaluated once per change, and nothing is tuned on it.
- Regression cases are added only for fixed defects.

A question whose primary domain appears in another partition is moved to that partition. This
keeps one source from training and scoring the same change.

## Replay and metrics

- **Replay:** a snapshot backend, like the fixture backend, serves the recorded result lists and
  page bytes (or their hashes plus an operator-supplied text store). Nothing is fetched live.
- **Drift:** a replay whose stored hash does not match the served bytes is `INVALID_ENVIRONMENT`
  (ADR-0014), never silently scored.
- **Candidate-level metrics:** primary among candidates, rank of the primary, nDCG@k of the
  labelled sources.
- **Packet-level metrics:** primary in packet, required-fact recall, incorrect COMPLETE,
  contradiction retention, citation correctness. These are reported separately from the
  candidate-level metrics, as in `eval_source_discovery.py`.

## Why it is not acquired

Acquisition itself is technically possible. The `live-integration` workflow runs SearXNG on a
GitHub runner, label-gated. Two decisions belong to the repository owner:

1. **Source and terms review.** The repository is public, and GitHub Actions artifacts may be
   public too. Someone must decide which sources may be stored, in which reuse class, and for
   how long (V05 §11: "respect source terms, copyright and applicable retention restrictions").
2. **Where restricted text lives**, if anywhere: an operator-controlled store outside the
   repository, or no storage, with text re-fetched at replay time and drift accepted as
   INVALID_ENVIRONMENT.

Until then no third-party content is committed, and every claim about real-world retrieval
quality remains limited to the small live runs recorded in README and ADR-0020.
