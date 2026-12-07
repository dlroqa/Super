# Benchmarks

Two bounded backend benchmarks for Baseline B (deterministic DRE), and a simulated Baseline A/B
comparison (below). They run in the
`benchmarks` workflow, which is triggered manually (`workflow_dispatch`, after merge) or by the
`run-benchmarks` label on a PR from this repository
([ADR-0007](../decisions/ADR-0007-pre-merge-live-validation.md)). Reports are uploaded as artifacts
and written to the job summary. The README cites a figure only from a recorded run.

## Fixture benchmark (`benchmarks/run_benchmarks.py`, artifact `benchmark-report`)

10 cases (`benchmarks/datasets/fixture_v1.jsonl`) on the recorded fixture corpus; reproducible.

| Metric | How it is measured |
|---|---|
| cold / warm latency (p50, p95) | wall time of `engine.research()`; cold = empty SQLite cache, warm = same engine, populated cache |
| CPU time | `time.process_time()` delta per cold request and warm p50 |
| peak heap | `tracemalloc` peak of one cold request, in a separate run so it does not distort latency |
| process max RSS | `resource.getrusage` (Linux/macOS) for the whole benchmark process |
| searches, pages fetched | engine diagnostics (out of band, not in the packet) |
| duplicate elimination | duplicate documents (syndication) and passages removed by dedup; conflicts kept |
| compression ratio | compressed chars / original chars over passages that were compressed |
| evidence-text reduction | 1 - evidence passage chars / extracted document chars (excludes packet metadata) |
| result tokens | conservative estimate (UTF-8 bytes / 3) of the whole serialized result; with `--group bench`, also tiktoken `o200k_base` and `cl100k_base` counts and the estimate/actual ratio |
| evidence recall | expected substrings present in returned passages |
| citation correctness | every passage verbatim in its cited source document; every `source_id` resolves |
| numeric integrity | every number in every passage occurs in its cited source |
| numeric recall | numbers listed for a case appear in the passages (the `rel-date` case lists "2 GB", which is not about release dates; see CHANGELOG) |
| duplicate-query elimination | executed queries equal the expected count |

## Live benchmark (`benchmarks/run_live_benchmark.py`, artifact `live-benchmark-report`)

8 fixed objectives with well-known answers, `standard` profile, one cold and two warm runs
each, against a private SearXNG container and the live web. It reports the same backend
metrics as the fixture benchmark, plus `expected_fact_recall` (a known answer appears in the
passages) and pipeline integrity failures. Live results are **not reproducible** and describe
the recorded run only.

## Simulated Baseline A vs B (`benchmarks/run_baseline_comparison.py`)

**This is a simulation. No language model is called.** Baseline A is a scripted, deterministic
host policy driving two conventional tools, `web_search` (title, URL, snippet) and `web_fetch`
(page text). In a host-controlled loop every tool result is appended to the conversation, and the
whole conversation is input to the next inference round. Baseline B is one `dre_web_research`
call. Both baselines share:

- the same objectives (the fixture dataset, or the 8 live objectives);
- the same provider, SSRF-guarded fetcher and extraction;
- the `standard` profile limits;
- the same system prompt;
- a disabled cache.

| Variant | Host policy |
|---|---|
| A-seq-5k | One tool call per round: search, then fetch results in rank order until 6 pages have text or 8 attempts are spent. `web_fetch` returns at most 5000 characters (the default `max_length` of the MCP reference fetch server). |
| A-par-full | The same pages, all fetched as parallel tool calls in one round, with the full extracted text. |
| B-dre | One research call, then the answer round. |

Measured: tool invocations, searches, fetches, backend tool latency, CPU time and Python heap
(tracemalloc; lxml's C allocations are not included), and whether an expected answer is visible
to the host.

**Computed (estimates, not measured inference):**

- inference rounds for the scripted policy;
- cumulative serialized input tokens over all rounds (bytes/3 estimate, plus tiktoken
  `o200k_base` with `--group bench`), with no host-side pruning or prompt caching;
- the A/B input-token ratio.

A real model may search differently, stop earlier, or answer wrongly. Output tokens, answer
correctness and actual cost are **NOT MEASURED**. No paid API is called; an estimated cost is
the computed token count multiplied by your provider's price. Baseline C (hybrid with auxiliary
models) is not implemented.

This simulation does not measure backend evidence reduction (passages against extracted
document text, above). That figure and the computed host input tokens are different
quantities and must not be combined.

## Adaptive sizing evaluation (`benchmarks/eval_adaptive_sizing.py`)

This script chooses and checks the floors of [ADR-0012](../decisions/ADR-0012-adaptive-evidence-sizing.md).
It runs each case with sizing off and at `relative_floor` 0.2–0.5, and reports:

- the result size (whole serialized packet, estimated tokens);
- expected-answer recall in the passages;
- every status that changed compared with sizing off.

The sets are kept separate:

- **Calibration:** `fixture_v1.jsonl`, used to choose the floor.
- **Held-out** (not used to choose the floor):
  - the requests Claude Code itself sent in the [host pilot](HOST_PILOT.md), replayed on fixtures;
  - the REG-015 corpus.
- **Live:** the live job runs the suite with sizing on and a cold variant with sizing off
  (`--no-adaptive-sizing`). The simulated Baseline A/B comparison also runs with sizing off as an
  A/B variant.

Everything runs on recorded fixtures and is reproducible. Sizing changes `numeric_recall` on the
fixture benchmark, because `rel-date` lists numbers that are not about release dates (see the
metrics table above).

## Model-driven host pilot

[HOST_PILOT.md](HOST_PILOT.md) has the first measurements with a real model: Claude Code, 9
objectives, run locally (not in CI).

## Not measured

- Baseline C (auxiliary models). Baseline A with a real model was run only in the local
  [host pilot](HOST_PILOT.md), not in CI.
- Host inference rounds, host input/output tokens and cost from a real model, in CI. No primary
  LLM is part of these CI benchmarks, so **no inference saving is claimed or verified by CI**. The
  simulated A/B token figures are computed estimates under stated assumptions.
- Claude and Gemini tokenizer counts: no offline tokenizer is available. Counting through a
  vendor API would need credentials and would send evidence text to a third party, which
  requires owner authorization.
- Citation correctness against ground truth on live pages, because pages change between fetch
  and check. The pipeline's own integrity validation is reported instead.

## Recorded runs

| Run | Commit | Notes |
|---|---|---|
| [47549353442](https://github.com/dlroqa/Super/actions/runs/47549353442) | `b1b8a3e` | First reports. Live warm p50 1853 ms; profiling found quadratic passage dedup (REG-013) |
| [47549879934](https://github.com/dlroqa/Super/actions/runs/47549879934) | `4605c40` | Before REG-013 |
| [47550525481](https://github.com/dlroqa/Super/actions/runs/47550525481) | `882a92d` | After REG-013: fully cached live requests 72-158 ms; cold CPU p50 586 ms (was 1017 ms) |
| [47566012958](https://github.com/dlroqa/Super/actions/runs/47566012958) | `40cb308` | After ADR-0009 (REG-014): live warm p50 90.4 ms, p95 170.4 ms, no warm fetches; same-job no-replay variant 176.2 / 1085.2 ms. Cited in README |
| [47566421027](https://github.com/dlroqa/Super/actions/runs/47566421027) | `a20bf09` | First simulated Baseline A/B reports (artifacts `benchmark-report/baseline`, `live-benchmark-report/baseline`). Live warm p50 223.2 ms; expected-fact recall 7/8 (MCP creator objective; all pages fetched fresh) |

PR-triggered runs check out the PR merge commit, so the report's `commit` field shows that merge SHA
(for example `34e4640` for `882a92d`, `bd799de` for `b1b8a3e`).

## Ranking calibration (`benchmarks/eval_ranking.py`, report `ranking`)

The labelled candidate set `benchmarks/datasets/ranking_v1` has 84 generated cases across the 14
V04 §14 question kinds, split into 42 calibration and 42 held-out cases. The evaluator runs the
engine's own fusion, scoring and selection on the stored search results. It measures:

- candidate-level nDCG@k;
- selection-level metrics: primary selected, answerable, conflict kept, comparison covered;
- each miss classed as a retrieval failure or a ranking failure;
- a 286-vector weight grid scored on calibration, with a pre-registered held-out rule.

It never changes configuration. Adoption also needs the engine-level benchmarks not to regress.
Method and decision: [ADR-0024](../decisions/ADR-0024-ranking-calibration.md).

## Model-driven host pilots (local, not CI)

- v0.2: [HOST_PILOT.md](HOST_PILOT.md)
- v0.3: [HOST_PILOT_V03.md](HOST_PILOT_V03.md)
- v0.4 (Bc vs Bcs): [HOST_PILOT_V04.md](HOST_PILOT_V04.md). **Not run: blocked**, because
  extra-usage billing cannot be ruled out.
