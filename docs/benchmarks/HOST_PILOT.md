# Model-driven host pilot: Claude Code with DRE (B) vs conventional tools (A)

**Pilot only: 9 matched objectives, one session each per condition. The sample is too small to
be statistically conclusive.** These are the first measurements with a real primary model, as
distinct from the simulation in [README.md](README.md#simulated-baseline-a-vs-b-benchmarksrun_baseline_comparisonpy).
Run on 2026-12-06 locally, under owner authorization, using the existing Claude Code login
(subscription; `apiKeySource: none`). No API key or paid API was used, and nothing ran in CI.

## Setup (reproducible)

| Setting | Value |
|---|---|
| Host | Claude Code CLI 2.1.337, `claude -p` (non-interactive) |
| Model | `claude-sonnet-5-5`, the same in both conditions (reported by the session) |
| Prompt | Identical in both conditions; see `PROMPT` in [run_host_pilot.py](../../benchmarks/host_pilot/run_host_pilot.py): answer from tools, cite a URL per claim, state insufficiency |
| Isolation | Fresh empty temporary directory per session (no CLAUDE.md, no project memory); `--no-session-persistence`; `--strict-mcp-config`; built-in tools off (`--tools ""`); only the condition's MCP tools allowed; `--max-turns 16`; the parent session's environment stripped |
| A tools | `web_search` and `web_fetch` ([conventional_tools_server.py](../../benchmarks/host_pilot/conventional_tools_server.py)) over the **same** provider, SSRF-guarded fetcher and extraction as DRE. Pages are paginated at 10 000 characters by default and the model may request more |
| B tool | `dre_web_research`, the real `dre-mcp` server over stdio, cache off |
| Sources | Fixture objectives use the recorded corpus (fictional products, so answers cannot come from memory). Live objectives use a private SearXNG container (same pinned image as CI) and the live web |
| Order | Condition order shuffled per objective (seed 20261206) |

```bash
export CLAUDE_BIN=/path/to/claude            # an authenticated Claude Code CLI
python benchmarks/host_pilot/run_host_pilot.py --set pilot      # also: expansion, live (needs DRE_SEARXNG_URL)
python benchmarks/host_pilot/summarize_pilot.py                 # re-grades all sessions from raw records
```

Sanitized raw stream records are in `benchmarks/reports/host_pilot/raw/`, with session ids,
paths and account fields removed.

## Metric classes

| Class | Metrics |
|---|---|
| MEASURED (reported by Claude Code or observed in its stream) | inference rounds; tool invocations; input, cache-creation, cache-read and output tokens; `num_turns`; durations; MCP connection status; DRE backend `elapsed_ms` |
| COMPUTED (deterministic grading of captured data) | total input tokens (sum of the three input classes); answer correctness (expected substrings); citation of an expected source; citation grounding (the cited page was returned by a tool or fetched by the model); tool-result size (bytes/3 estimate) |
| ESTIMATED | `total_cost_usd`, Claude Code's API-price estimate. **It is not billing data.** This login is a subscription, and the actual billed cost is UNAVAILABLE |
| UNAVAILABLE | Reasoning tokens (not reported by the CLI); actual billed cost |

## Results per objective

Input = input + cache-creation + cache-read tokens (MEASURED per class, summed).
"Result tok" is the size of the tool results the model received (COMPUTED estimate).

| Objective | Cond | Correct | Expected source cited | Grounded | Tool calls | Rounds | Input tok | Cache-create | Output tok | Result tok | Duration ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rel-date | A | yes | yes | yes | 2 | 3 | 13 025 | 4 821 | 435 | 715 | 6 687 |
| rel-date | B | yes | yes | yes | 1 | 2 | 11 692 | 5 286 | 401 | 1 864 | 4 239 |
| compare | A | yes | yes | yes | 4 | 3 | 15 483 | 4 783 | 812 | 1 368 | 6 744 |
| compare | B | yes | yes | yes | 1 | 2 | 12 592 | 6 164 | 893 | 2 413 | 9 187 |
| advisory | A | yes | yes | yes | 2 | 3 | 12 996 | 3 457 | 422 | 630 | 5 229 |
| advisory | B | yes | yes | yes | 1 | 2 | 11 760 | 5 336 | 550 | 1 876 | 4 898 |
| compat | A | yes | yes | yes | 3 | 3 | 14 567 | 4 301 | 378 | 1 189 | 4 652 |
| compat | B | yes | yes | yes | 1 | 2 | 11 866 | 5 454 | 537 | 1 980 | 6 785 |
| price | A | yes | yes | yes | 2 | 3 | 13 129 | 3 511 | 373 | 668 | 4 749 |
| price | B | yes | yes | yes | 1 | 2 | 10 421 | 4 009 | 385 | 892 | 3 946 |
| unanswerable | A | yes (said insufficient) | n/a | yes | 4 | 4 | 20 461 | 5 027 | 536 | 1 662 | 6 882 |
| unanswerable | B | yes (said insufficient) | n/a | yes | 2 | 3 | 22 889 | 8 850 | 815 | 4 291 | 7 669 |
| live-mcp-creator | A | yes | yes | yes | 1 | 2 | 8 238 | 3 202 | 399 | 484 | 4 007 |
| live-mcp-creator | B | yes | **no** | yes | 1 | 2 | 10 190 | 3 784 | 512 | 866 | 7 080 |
| live-http-429 | A | yes | yes | yes | 3 | 3 | 16 529 | 5 846 | 931 | 2 757 | 9 176 |
| live-http-429 | B | yes | **no** | yes | 1 | 2 | 10 217 | 3 812 | 500 | 838 | 5 719 |
| live-python-year | A | yes | yes | yes | 1 | 2 | 8 160 | 3 125 | 345 | 497 | 5 800 |
| live-python-year | B | yes | **no** | yes | 1 | 2 | 10 162 | 3 756 | 440 | 831 | 6 037 |

DRE backend time inside B (MEASURED `elapsed_ms`): fixture 129–198 ms; live 1040–2204 ms.

## Aggregates (9 objectives per condition)

| | A (conventional) | B (DRE) |
|---|---|---|
| Correct answers | 9/9 | 9/9 |
| Expected (primary) source cited | 8/8 | 5/8 |
| Citations grounded | 9/9 | 9/9 |
| Tool calls, median | 2 | 1 |
| Inference rounds, median | 3 | 2 |
| Total input tokens, median / sum | 13 129 / 122 588 | 11 692 / 111 789 (sum 8.8% lower) |
| Cache-creation input tokens, sum | 38 073 | 46 451 (22% higher) |
| Output tokens, sum | 4 631 | 5 033 (8.7% higher) |
| Tool-result size, median (COMPUTED) | 715 | 1 864 |
| Duration, median | 5 800 ms | 6 037 ms |
| Cost estimate, sum (ESTIMATED, not billing) | $0.207 | $0.243 |

## Findings

1. **Interoperability works.** Claude Code started `dre-mcp` over stdio, discovered the tool,
   chose it, and built a sensible objective with its own `queries` and `required_facts`. It
   called the tool once in 8 of 9 objectives, and its citations were grounded in the packet.
   For the unanswerable question it made one follow-up call, then reported insufficient
   evidence.
2. **One injection, no duplicates.** With `structuredContent` present, Claude Code 2.1.337 sends
   the structured packet to the model instead of the text content, so the packet is injected
   exactly once with either `DRE_MCP_TEXT_CONTENT` setting. This was checked in two probe
   sessions.
3. **Tool failure is handled honestly.** In one extra session the provider was pointed at a
   closed port. The model retried once with a different mode, then reported that it could not
   give a sourced answer and did not answer from memory.
4. **DRE saves rounds, not cost, in this pilot.** B used one call and two rounds where A used two
   to four calls and three rounds, and its total input was 8.8% lower. But B's single result is
   larger (median 1 864 against 715 result tokens): A reads only the pages it chooses, and on
   short or well-known questions it answers from a search snippet. The larger result means more
   cache-creation and output tokens and a higher cost estimate. **The evidence packet is too
   large for simple questions.** This motivates adaptive evidence sizing (v0.2).
5. **B cites secondary sources on live questions.** A found MDN and the RFC, anthropic.com, and
   python.org/Wikipedia. B's evidence came from blogs that ranked high in search (for example
   youtrust.com and scrape.do). The answers were still correct, but DRE needs a primary-source
   preference (ranking calibration, REQ-RANK-005).
6. **A may skip search.** In `live-http-429`, A fetched MDN and the RFC directly from its own
   knowledge. This is legitimate behaviour for the conventional baseline and was not prevented.

## Differences between the conditions (not equalised)

- A can fetch any URL, including ones it knows from training. B fetches only what search
  returns, within its budget.
- B's budget fixes the number of pages. A decides how much to read.
- Prompt caching across sessions (cache-read tokens) depends on what earlier sessions in the same
  minutes cached; it affects both conditions.

## Sessions run

| Purpose | Sessions |
|---|---|
| Probes (DRE text-content modes) | 2 |
| Pilot (3 objectives × 2) | 6 |
| Expansion (3 × 2) | 6 |
| Live (3 × 2) | 6 |
| Failure-handling check | 1 |
| **Total** | **21** |
