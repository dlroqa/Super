# Model-driven host pilot v0.3: conventional vs DRE full vs DRE compact

Run on 2026-12-06, locally, under the owner's V03 §14 authorization. It used the existing Claude
Code login only:

- every session's init event reported `apiKeySource: none`, and the harness stops on any other
  value;
- no API key, paid API, new credential or CI inference was used.

This is a **small bounded pilot**: 6 objectives, one session per condition, 18 sessions out of the
30 authorized. **It is not statistically conclusive.** The v0.2 pilot
([HOST_PILOT.md](HOST_PILOT.md), raw records in `benchmarks/reports/host_pilot/raw`) is unchanged
and stays the historical reference. It predates adaptive sizing, the primary-source signal and
compact mode.

## Design

| Item | Value |
|---|---|
| Host | Claude Code CLI 2.1.337 (`claude -p`, stream-json), model `claude-sonnet-5-5` |
| Conditions | **A**: conventional `web_search` / `web_fetch` MCP tools. **B**: `dre_web_research`, canonical packet. **Bc**: `dre_web_research`, `dre-compact/1` (`DRE_REPRESENTATION=compact`). B and Bc run the same pipeline and the same code (merged v0.2 plus PR #7 at `9af91ad`). |
| Objectives | the v0.2 `pilot` set (3 objectives, captured fixture corpus, so the answers cannot come from model memory) and the v0.2 `live` set (3 objectives, local SearXNG with the same pinned image as CI, live web) |
| Matching | same prompt, model, turn cap (16), timeout, corpus or provider, citation requirement and grading. Built-in tools disabled, only the condition's MCP server allowed, no session persistence, a clean temporary directory per session |
| Order | seeded shuffle per objective (seed 20261206); recorded in `order` |
| Records | `benchmarks/reports/host_pilot_v03/` (raw stream per session, sanitized; per-run JSON). Re-grade with `python benchmarks/host_pilot/summarize_pilot.py benchmarks/reports/host_pilot_v03/raw` |

The conventional baseline was not handicapped. In `live-http-429`, A fetched the RFC and MDN URLs
directly, from its own knowledge, without searching. DRE has no equivalent (see
"Source hints" in KNOWN_LIMITATIONS).

## Metric classes

| Class | Metrics |
|---|---|
| MEASURED (Claude Code) | uncached input, cache-creation input, cache-read input and output tokens (from the `result` event); turns; duration |
| MEASURED (stream / DRE audit log) | tool invocations; inference rounds (distinct assistant message ids); which representation reached the model (`tool_result_forms`); DRE backend duration (`DRE_AUDIT_LOG`) |
| COMPUTED | total input = uncached + cache creation + cache read; tool-result size (bytes/3); correctness, citation and grounding grading |
| ESTIMATED | `total_cost_usd`, Claude Code's API-price estimate. **It is not billing data.** The login is a subscription |
| UNAVAILABLE | reasoning tokens (not reported); actual billed cost; Claude tokenizer counts of the tool result |

### Token aggregation audit (V03 §6)

- In all 18 v0.2 raw records and all 18 v0.3 raw records, the three input categories in the
  `result` event equal the sum over distinct assistant messages. They are disjoint categories,
  so total input does not double-count.
- Per-message `output_tokens` in the stream are partial snapshots. The final figure in `result`
  is used.
- The v0.2 reference table was recomputed from the raw records and matches exactly:
  A 122,588 / B 111,789 total input; 38,073 / 46,451 cache creation; 4,631 / 5,033 output;
  $0.207 / $0.243 estimate.
- "Total input" mixes cache reads with new input, and the two are priced very differently. For
  that reason cache-creation and uncached input are reported separately and not only as totals.

## Results

### Aggregates

| Metric (6 objectives) | A conventional | B DRE full | Bc DRE compact |
|---|---:|---:|---:|
| Correct answers | 6/6 | 6/6 | 6/6 |
| Expected (primary) source cited | 6/6 | 5/6 | 5/6 |
| Citations grounded in tool output | 6/6 | 6/6 | 6/6 |
| Median tool calls / rounds | 2 / 3 | 1 / 2 | 1 / 2 |
| Sessions with a second DRE call | n/a | 1 | 1 |
| Uncached input (sum) | 34 | 26 | 26 |
| Cache-creation input (sum) | 24,369 | 30,083 | **24,002** |
| Cache-read input (sum) | 52,506 | 41,535 | 43,530 |
| Total input (sum) | 76,909 | 71,644 | **67,558** |
| Output tokens (sum) | 3,236 | 3,391 | 3,227 |
| Median tool-result size (est. tokens) | 673 | 1,248 | **782** |
| Median duration (ms) | 6,150 | 5,250 | 4,925 |
| Cost estimate, sum (ESTIMATED, not billing) | $0.1352 | $0.1584 | **$0.1327** |

| By set | A total in / cache create / est. $ | B | Bc |
|---|---|---|---|
| Captured fixtures (3) | 39,348 / 11,979 / 0.0650 | 33,670 / 16,298 / 0.0837 | 31,189 / 11,935 / 0.0657 |
| Live web (3) | 37,561 / 12,390 / 0.0702 | 37,974 / 13,785 / 0.0748 | 36,369 / 12,067 / 0.0670 |

### Per session

| Objective | Cond | Order | Correct | Primary cited | Calls | Rounds | Uncached in | Cache create | Cache read | Total in | Output | Tool result (est) | Duration ms | DRE backend ms | Cost est. $ |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| advisory | A | 0 | yes | yes | 2 | 3 | 6 | 3457 | 9533 | 12996 | 355 | 630 | 5492 | - | 0.0183 |
| advisory | B | 1 | yes | yes | 1 | 2 | 4 | 4288 | 6422 | 10714 | 458 | 1125 | 4507 | 137 | 0.0224 |
| advisory | Bc | 2 | yes | yes | 1 | 2 | 4 | 3630 | 6418 | 10052 | 449 | 687 | 4297 | 137 | 0.0197 |
| compare | A | 0 | yes | yes | 2 | 3 | 6 | 3697 | 9612 | 13315 | 690 | 759 | 6989 | - | 0.0227 |
| compare | B | 2 | yes | yes | 1 | 2 | 4 | 5466 | 6420 | 11890 | 792 | 1892 | 6084 | 178 | 0.0304 |
| compare | Bc | 1 | yes | yes | 1 | 2 | 4 | 4444 | 6424 | 10872 | 775 | 1216 | 6081 | 180 | 0.0262 |
| rel-date | A | 1 | yes | yes | 2 | 3 | 6 | 4825 | 8206 | 13037 | 385 | 715 | 5351 | - | 0.0240 |
| rel-date | B | 0 | yes | yes | 1 | 2 | 4 | 6544 | 4518 | 11066 | 424 | 1371 | 4524 | 131 | 0.0309 |
| rel-date | Bc | 2 | yes | yes | 1 | 2 | 4 | 3861 | 6400 | 10265 | 378 | 877 | 4136 | 130 | 0.0199 |
| live-http-429 | A | 0 | yes | yes | 3 | 3 | 6 | 5814 | 10673 | 16493 | 917 | 2757 | 8589 | - | 0.0335 |
| live-http-429 | B | 2 | yes | yes | 2 | 3 | 6 | 6256 | 11371 | 17633 | 838 | 2633 | 12985 | 5773 | 0.0346 |
| live-http-429 | Bc | 1 | yes | yes | 1 | 2 | 4 | 3380 | 6403 | 9787 | 451 | 543 | 4599 | 639 | 0.0187 |
| live-mcp-creator | A | 1 | yes | yes | 1 | 2 | 4 | 3305 | 5035 | 8344 | 442 | 577 | 4332 | - | 0.0182 |
| live-mcp-creator | B | 0 | yes | yes | 1 | 2 | 4 | 3721 | 6404 | 10129 | 452 | 805 | 5129 | 783 | 0.0201 |
| live-mcp-creator | Bc | 2 | yes | yes | 1 | 2 | 4 | 3369 | 6401 | 9774 | 408 | 559 | 5251 | 1010 | 0.0182 |
| live-python-year | A | 0 | yes | yes | 2 | 3 | 6 | 3271 | 9447 | 12724 | 447 | 519 | 6807 | - | 0.0185 |
| live-python-year | B | 1 | yes | no | 1 | 2 | 4 | 3808 | 6400 | 10212 | 427 | 912 | 5370 | 829 | 0.0202 |
| live-python-year | Bc | 2 | yes | no | 2 | 3 | 6 | 5318 | 11484 | 16808 | 766 | 2104 | 11551 | 4607 | 0.0301 |

## Findings

1. **One injection, compact form verified.** Every B call reached the model as the canonical
   packet and every Bc call as `dre-compact/1` (`tool_result_forms`). In no session did both
   forms appear. This confirms V03 §10 for Claude Code: the compact structured content is what
   the model reads.
2. **B-compact vs B-full (the principal comparison).** Answers (6/6), primary citations (5/6),
   grounding (6/6) and median calls and rounds were equal. Compact used:
   - cache-creation input **−20.2%** (30,083 -> 24,002);
   - total input −5.7%;
   - output −4.8%;
   - estimated cost −16.3% (estimate only);
   - median tool result −37% (bytes/3);
   - median duration −6%.

   Where both conditions made one call (rel-date, compare, advisory, live-mcp-creator), Bc's
   cache creation was lower in each pair, by 2,683 / 1,022 / 658 / 352 tokens. The rel-date gap
   is inflated by a cold prompt cache: it was the first session of the run (cache read 4,518 vs
   about 6,400 elsewhere). Without rel-date, the one-call pairs show −15.1%. Total input changes
   less than cache creation, because most of every session is Claude Code's own cached system
   prompt.
3. **Follow-up calls, not encoding, cause the large swings.** On live-http-429, B made a second
   DRE call. On live-python-year, Bc did. Each time, the first packet held secondary sources
   (blogs, tutorials) and the model went looking for an authoritative one. A second call
   roughly doubles a session's input whatever the representation. With one session per
   condition, which condition is hit is chance. This is the primary-source deficiency
   (REQ-RANK-005), not a representation effect.
4. **The model chose `mode: quick` for every first DRE call.** Quick mode fetches at most 3 pages,
   which leaves less room for a primary source to be found. This affects B and Bc alike and is
   recorded as an evaluation finding for ranking and discovery work.
5. **Against conventional research (A), the overall objective is not yet met.**
   - Bc used 12.2% less total input than A and one fewer round.
   - Bc was at parity with A on cache creation (−1.5%) and on estimated cost (−1.8%), and
     slightly faster.
   - A cited the expected primary source 6/6, against 5/6 for Bc.
   - Conventional agents keep an advantage when they already know an authoritative URL
     (live-http-429 A fetched RFC 6585 and MDN directly).
6. **Changes since v0.2 cannot be separated in this pilot.** B in v0.3 is not the v0.2 B: it
   adds adaptive sizing and the primary-source signal. The Claude Code version (2.1.337) and
   the model are the same. v0.2 and v0.3 aggregates come from different session sets and must not be
   subtracted from each other.

## Interpretation and limits

- A sample of 6 objectives × 1 session is too small for statistical claims. The direction is
  consistent with the deterministic measurement: −43.8% (fixtures) and −33.4% (live) model-facing
  o200k tokens. But one extra call outweighs the whole encoding gain.
- The estimates use API list prices for a subscription session. **No financial saving is
  claimed.**
- Grading is by substring and URL matching. "Primary cited" uses the v0.2 labels (for the Python
  question, `python.org` or `wikipedia.org`).
- Compact remains **opt-in** (ADR-0015). The pilot does not authorize a default change.

## Authorization compliance

18 sessions were run: 9 on captured fixtures, then 9 on live objectives. That is within the
ceiling of 30 sessions and 10 objectives.

- No probe or failure-handling sessions were needed.
- `apiKeySource` was `none` in all 18 init events.
- No paid API, overage, new credential or CI inference was used.
- SearXNG ran locally on loopback with the pinned CI image, and was stopped after the run.
