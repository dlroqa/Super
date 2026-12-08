# Fireworks.ai bounded inference pilot (GLM 5.3 Flash; GPT-OSS 120B unavailable): A vs B vs Bc

Directive: [FIREWORKS_BENCHMARK_DIRECTIVE.md](../specifications/FIREWORKS_BENCHMARK_DIRECTIVE.md).

**Status:** the spending-control tests passed in GitHub Actions (ci 48073862198, 14/14 jobs).
The owner confirmed the billing environment on 2026-12-08: the account is intended for this
benchmark, auto-reload is off, the balance is at least $1 and a provider spend limit is set.
Results are added here only after real runs.

## Attempt 1: GPT-OSS 120B is not available on serverless (2026-12-08)

- The first smoke request (A/B/Bc order seeded; condition B, round 1) was refused with **HTTP 404
  "Model not found, inaccessible, and/or not deployed"**.
- The controls held:
  - the run halted at once, with no retry;
  - the request kept its reservation (USD 0.0030249), was written off at that full amount
    (no usage was reported, so it is not assumed free), and the halt stays recorded in the
    ledger.
- **Correction:** this page earlier cited the `GET /inference/v1/models` listing as evidence
  that the model is callable. That was wrong. The authoritative metadata
  (`GET /v1/accounts/fireworks/models/gpt-oss-120b`) says `supportsServerless: false`, with no
  deployments. That agrees with the model page's "Serverless: Not Supported". The pricing
  page's "Highlighted Serverless rates" table still lists it.
- **Owner decision (2026-12-08):** replace it with **GLM 5.3 Flash**
  (`accounts/fireworks/models/glm-5p3-flash`).
  - Metadata: `supportsServerless: true`, `supportsTools: true`, state READY, context
    1,048,576.
  - Prices: $0.15 / $0.03 / $0.50 per 1M tokens (input / cached input / output), on the model
    page and the serverless pricing docs.
  - Its reasoning controls are not documented for this model, so **no reasoning parameter is
    sent**: the provider default, identical across conditions.
  - The tokenizer is not GPT-OSS's. The input bound only needs "at least one byte per token",
    which holds for byte-level and byte-fallback BPE tokenizers, and every response is checked
    against it. The session-limit estimate (`o200k_harmony`) is only an ESTIMATE for this model.

Fireworks is an **optional benchmark provider, not a DRE runtime dependency.** Nothing in
`src/dre` knows about it. Ordinary installation is unchanged. DRE still runs no generative model.

## Scope and authorization

| Item | Value |
|---|---|
| Provider and type | Fireworks.ai, standard serverless inference |
| Model | `accounts/fireworks/models/glm-5p3-flash` (owner decision after GPT-OSS 120B returned 404; see attempt 1) |
| Where | the existing GitHub Codespace only. Refused in CI by code (`provider.check_environment`) |
| Absolute ceiling | USD 1.00, cumulative over every request, probe, retry, failure and resumed run |
| Operational ceiling | USD 0.80, enforced before every request; USD 0.20 safety reserve |
| Scope ceiling | 30 matched objectives and 90 sessions, smoke test included; no repeated trials |
| Claude inference | still blocked; none run |

## Verified facts (2026-12-08)

| Item | Finding | Source |
|---|---|---|
| Model availability | `GET /inference/v1/models` with the Codespace credential lists `accounts/fireworks/models/gpt-oss-120b`, `supports_chat: true`, `supports_tools: true`, `context_length: 131072`. The model page metadata says "Serverless: Not Supported". The live listing and the pricing table say otherwise, and the smoke test will confirm | API (no inference, no charge); model page |
| Standard serverless prices | input $0.15, cached input $0.015, output $0.60 per 1M tokens | fireworks.ai/pricing ("Highlighted Serverless rates"), model page FAQ |
| API | OpenAI-compatible: `POST https://api.fireworks.ai/inference/v1/chat/completions` with a Bearer key; `tools`, `tool_choice`; `reasoning_effort` `low`/`medium`/`high` | docs.fireworks.ai (OpenAI compatibility, chat completions reference, function calling) |
| Usage fields | `prompt_tokens`, `completion_tokens`, `total_tokens`, `prompt_tokens_details.cached_tokens`, `completion_tokens_details.reasoning_tokens` | API reference |
| `max_tokens` | maximum tokens to generate. Whether it also bounds reasoning tokens is **not documented**, so it is checked on every response (below) | API reference |
| Billing conditions | prepaid credits; optional monthly spend limit, at which "all API requests pause automatically"; optional auto-reload; no minimum or per-request charge documented; failed-request billing not documented | pricing FAQ, account quotas |
| Not established | the pricing page shows no date; reasoning-token billing; failed-request billing | — |

What remains uncertain is handled conservatively:

- Reasoning tokens are reserved and charged at the output rate.
- A failed or ambiguous request keeps its full reservation.
- Any response that contradicts a bound halts paid execution.

## Results (2026-12-08; GLM 5.3 Flash; captured fixtures; one session per objective and condition)

**Scope used:**

- 81 sessions: 60 matched A/B/Bc sessions, 20 A8 sessions and the failed GPT-OSS attempt.
- 248 inference requests: 247 with GLM and 1 with GPT-OSS, which got HTTP 404.
- Within the 90-session ceiling. No repeated trials.

**Spending:**

- Ledger settled: **USD 0.088012600**. Cached input is charged at the uncached rate, and the
  written-off 404 request is included.
- Calculated at published rates, with the cache discount: USD 0.062636 for GLM. This is
  COMPUTED, not a bill.
- Outstanding reservations: **0**. Halts: 1, the 404, cleared with a recorded reason after the
  write-off.
- Remaining operational allowance: USD 0.711987400.
- Provider billing records were not available to this session (UNAVAILABLE). The owner can
  compare against the Fireworks usage page.

**Usage (MEASURED, provider-reported, GLM):**

- 321,208 input tokens, of which 186,268 were cached.
- 73,613 output tokens, of which 33,432 were reasoning tokens.
- Every response satisfied the bounds:
  - `completion_tokens` ≤ `max_tokens` (the largest was 1421 of 4,096);
  - reasoning ≤ completion;
  - `total_tokens` = prompt + completion;
  - prompt tokens at most 0.26 × the reserved input bound.

### Per condition (20 objectives each)

A8 is a sensitivity condition: conventional tools with an 8-round cap. It was added because
6 of 20 A sessions hit the directive's suggested 4-round cap before answering. That cap
handicapped A, so **A8 is the fair conventional baseline**. A is reported unchanged.

| Metric | A | A8 | B | Bc |
|---|---:|---:|---:|---:|
| Sessions | 20 | 20 | 20 | 20 |
| Correct (expected answer) | 10 | 15 | 15 | 15 |
| Appropriate abstention | 3 | 4 | 5 | 4 |
| Other (incl. budget exhausted) | 7 | 1 | 0 | 1 |
| Budget exhausted (4-round cap) | 6 | 0 | 0 | 0 |
| Citations grounded / answers with citations | 14/14 | 20/20 | 20/20 | 19/20 |
| Primary source cited / labelled | 8/18 | 12/18 | 12/18 | 12/18 |
| Both conflicting values reported / conflict cases | 2/3 | 3/3 | 3/3 | 3/3 |
| Input tokens, sum (MEASURED) | 81716 | 96404 | 80951 | 62137 |
| of which cached (MEASURED) | 47892 | 61248 | 41980 | 35148 |
| Uncached input, sum | 33824 | 35156 | 38971 | 26989 |
| Output tokens, sum (MEASURED) | 13667 | 16494 | 22554 | 20898 |
| of which reasoning (MEASURED) | 5969 | 6352 | 11012 | 10099 |
| Input tokens, median | 3859.5 | 4187.0 | 3108.0 | 2604.0 |
| Inference requests, median | 4.0 | 4.0 | 2.0 | 2.0 |
| Tool calls, median / sum | 6.0 / 123 | 6.0 / 125 | 1.0 / 27 | 1.0 / 27 |
| Repeated DRE calls | 0 | 0 | 7 | 7 |
| Tool-result chars, median | 4181.0 | 3693.0 | 3966.0 | 2541.5 |
| Session duration ms, median | 5172.9 | 6527.5 | 7325.4 | 6855.9 |
| Provider latency ms, median | 5101.8 | 6453.2 | 7239.8 | 6761.5 |
| DRE backend ms, median | 0.0 | 0.0 | 41.0 | 46.0 |
| Calculated cost USD (COMPUTED) | 0.013344 | 0.015358 | 0.018382 | 0.015552 |

### Paired comparisons (same objectives)

| Pair (first → second) | Median input Δ % | Total input Δ % | Total output Δ % | Calculated cost Δ % | Correct | Objectives where second costs more |
|---|---:|---:|---:|---:|---|---:|
| A → B | -2.3 | -0.9 | 65.0 | 37.8 | 10 → 15 | 16/20 |
| B → Bc | -18.7 | -23.2 | -7.3 | -15.4 | 15 → 15 | 6/20 |
| A → Bc | -21.9 | -24.0 | 52.9 | 16.5 | 10 → 15 | 15/20 |
| A8 → B | -10.9 | -16.0 | 36.7 | 19.7 | 15 → 15 | 14/20 |
| A8 → Bc | -25.7 | -35.5 | 26.7 | 1.3 | 15 → 15 | 11/20 |

### By objective set

The pilot set is 6 simpler objectives; the discovery set is 14 harder ones (primary ranked low,
cited, unavailable or undiscoverable, conflicts).

| Set | A correct / input / USD | A8 | B | Bc |
|---|---|---|---|---|
| pilot set | 4 / 28489 / 0.004003 | 6 / 32494 / 0.004488 | 6 / 23955 / 0.005216 | 6 / 18759 / 0.004645 |
| discovery set | 6 / 53227 / 0.009341 | 9 / 63910 / 0.01087 | 9 / 56996 / 0.013166 | 9 / 43378 / 0.010907 |

### Interpretation

- **Correctness and citations.** Against the fair baseline A8, DRE (B, Bc) is **at parity**:
  15/20 correct each, primary cited 12/18, conflicts reported 3/3.
  - A alone is worse (10/20), but only because of the 4-round cap.
  - The 5 objectives no condition answered (h04, h08, h11, h12, c04) have their primary source
    out of reach of ordinary search. Most sessions abstained honestly rather than inventing a
    value.
  - Bc had one citation-grounding miss (19/20).
- **Orchestration.** DRE needed a median of 1 tool call and 2 inference requests, against 6
  and 4 for A8. 7 of 20 sessions made a second DRE call in both B and Bc.
- **Input tokens.** Against A8: B −16.0 % in total, Bc −35.5 %. Compact against full: −23.2 %.
- **Output tokens and cost: no saving shown on this model.**
  - DRE sessions produced 27–37 % more output tokens than A8, about half of it reasoning.
    The model writes longer, evidence-discussing answers when handed a packet.
  - Output is priced at 3.3 × input ($0.50 against $0.15 per 1M), so the calculated cost is
    **B +19.7 % and Bc +1.3 % against A8**. Bc is at parity; B is more expensive.
  - Against the capped A: B +37.8 %, Bc +16.5 %.
- **Latency.** The median session was longer for B and Bc (7.3 and 6.9 s) than for A8 (6.5 s),
  because of the longer outputs. DRE's own backend took a median 41–46 ms.
- **Where DRE was less efficient:** B cost more than A8 on 14 of 20 objectives, and Bc on 11.
  The per-objective rows are in `benchmarks/reports/fireworks_pilot/summary.json`.
- **Not claimed:**
  - any primary-model cost saving;
  - generalization beyond one model, one provider and 20 synthetic-corpus objectives;
  - anything about GPU use or FLOPs, which are not exposed.

### Cross-provider interpretation

The historical Claude Code pilots (v0.2, v0.3) used a coding-agent host with large system
prompts and prompt caching. This harness is minimal, with no system prompt. Tokenizers differ
too. Raw token counts are therefore not comparable across the two.

Only the relative directions are compared:

| Finding | Claude v0.3 | This pilot |
|---|---|---|
| DRE reduces tool calls and rounds | yes | yes |
| Compact reduces input against full | yes | yes |
| No overall cost saving over conventional research | yes | yes |

Here the reason is output and reasoning tokens. In v0.3 it was a second DRE call outweighing
the encoding gain.

### Limitations

- One model, one session per cell (no repeats), and 20 objectives on project-authored
  synthetic corpora (captured replay, no live web).
- Grading is deterministic and lexical (expected substrings, abstention patterns, grounded
  URLs), with no LLM judge.
- The reasoning parameter is the provider default. GLM 5.3 Flash's reasoning controls are not
  documented.
- `temperature: 0` does not guarantee identical repeats.
- A8 deviates from the directive's suggested 4-round limit, to avoid handicapping the
  conventional condition. All other limits were unchanged.

## Spending controls (implemented; tested without network)

- **Ledger** (`benchmarks/fireworks_pilot/ledger.py`): SQLite, persistent across restarts,
  integer nano-USD, one `BEGIN IMMEDIATE` transaction per reservation.
  - It refuses when `settled + outstanding + new > 0.80`.
  - Statuses: `RESERVED` → `SENT` → `SETTLED`, or `AMBIGUOUS`.
  - Outstanding reservations are never released automatically. A request that provably never
    left the process (`RESERVED`) can be released.
  - A halt blocks every reservation until it is cleared with a reason, and only after every
    ambiguous request is reconciled or written off at its full reservation.
  - One process per ledger (`flock`). `init` refuses an existing ledger, and refuses after a
    committed export exists, so deleting the ledger does not reset the budget.
- **Per-request reservation:**
  - Input: a conservative bound, **checked on every response, not guaranteed** (corrected under
    corrective directive §14). For a byte-level BPE such as GPT-OSS's (`o200k_harmony`) every
    token covers at least one byte, but the pilot ran GLM 5.3 Flash, whose tokenizer is
    undocumented, and the template allowance for provider-added context is assumed. It held on
    all 248 responses (prompt ≤ 0.26 × bound). The bound is the serialized request body's UTF-8
    byte count, plus 1,024 tokens of template allowance, plus 16 per message. It is reserved at
    the **uncached** rate.
  - Output: `max_tokens` × the output rate.
  - The bound is roughly 3–4 times the real token count, so reservations are generous and are
    released when usage settles.
- **Settlement:** from provider usage. Charged conservatively, with cached input at the
  uncached rate. The published-rate cost, with the cache discount, is recorded separately as
  COMPUTED. Paid execution halts when any of these happens:
  - usage is missing, or `total_tokens` ≠ prompt + completion;
  - `completion_tokens > max_tokens`, or `prompt_tokens >` the input bound;
  - reasoning tokens exceed completion tokens;
  - the response names another model;
  - the charge exceeds the reservation.
- **Client** (`provider.py`):
  - fixed HTTPS endpoint, with redirects not followed and the response host checked;
  - `trust_env=False` and `retries=0`;
  - the key is read at send time and appears only in the Authorization header to that
    endpoint; error text is scrubbed of it.
- **Session limits** (secondary, §10):
  - 4 rounds, `max_tokens` 4,096, request timeout 120 s, session timeout 600 s;
  - 16,384 cumulative input tokens (checked with an `o200k_harmony` estimate) and 8,192 output
    tokens;
  - at most 4 tool calls per turn.

  Exhaustion is an explicit outcome (`BUDGET_EXHAUSTED:*`).
- **Objective gate:** an objective starts only if the ledger can cover 3 worst-case sessions.
- **Run gate:** `run` requires `--owner-billing-confirmed`.

Tests: `tests/unit/test_fireworks_pilot.py` (50) cover every item in directive §22. They check
that a refused request never reaches the (mock) network.

## Harness and conditions

`benchmarks/fireworks_pilot/harness.py` is a minimal host loop (no agent framework).

- **A:** `web_search` and `web_fetch` from `benchmarks/host_pilot/conventional_tools.py`. These
  are the same functions the Claude pilot's MCP server now uses: the same provider, SSRF-guarded
  fetcher and extraction as DRE, nothing ranked or compressed. The model decides what to open.
- **B:** `dre_web_research` with the canonical packet.
- **Bc:** the same pipeline, `dre-compact/1`. Exactly one representation is returned.
- **Identical across conditions:**
  - the model, with no reasoning parameter sent (provider default);
  - `temperature: 0` and `tool_choice: auto`;
  - the prompt, which is the Claude pilot's text;
  - the limits, the fixture corpus (captured replay, no live web) and the grading.
- **Inherent difference:** the tool set itself.
- Each session is a clean conversation with a new engine, cache off. The condition order is
  shuffled per objective with seed 20261208.
- **Grading:** deterministic, using the Claude pilot's rules:
  - expected substrings, negation and abstention patterns;
  - cited URLs grounded in tool output, numbers grounded;
  - plus `contradiction_reported` when the topic has conflicting values.

  There is no LLM judge. Grading limitations are the pilot's: lexical matching can miss a
  correct paraphrase or accept a hedged answer.

## Frozen objective selection

`benchmarks/fireworks_pilot/objectives.json` was fixed on 2026-12-08, before any paid request.

| Stage | Objectives | Mix |
|---|---|---|
| 1 smoke | `rel-date` | simple factual, date |
| 2 pilot | `compare`, `advisory`, `compat`, `price`, `unanswerable` | comparison and numbers, version-specific, negation, snippet-sufficient, unanswerable |
| 3 broad | discovery_v1 held-out h01–h12, plus calibration c04 and c11 | contradictory values (h01, h10, c11), primary ranked low or cited (h03, h04, h12), primary unavailable (h06), unanswerable (h07), undiscoverable primary (h08), the lexical-coverage case h02, the residual false-COMPLETE case c04 |

Total: 20 objectives and 60 sessions.

Exclusions:

- the live set, which needs live SearXNG and whose live results vary between conditions;
- the other calibration topics (scope);
- the host-pilot `discovery` duplicates.

## Reproduction

```bash
python benchmarks/fireworks_pilot/run_pilot.py init      # once; writes the anchor export
python benchmarks/fireworks_pilot/run_pilot.py run --stage smoke --owner-billing-confirmed
python benchmarks/fireworks_pilot/run_pilot.py status
```

Records go to `benchmarks/reports/fireworks_pilot/`:

- `sessions/*.json`: per-session summary, request usage, tool calls, and assistant messages
  truncated to 4,000 characters;
- `run-*.json`;
- `ledger_export.json`.

The records hold no credentials or headers. Fixture content is project-authored.

## Requirement traceability

This pilot addresses the **actual host inference rounds and tokens** component of REQ-TST-006,
for Baselines A and B, on one provider and one model. It does not address:

- Baseline C (auxiliary models, deferred by the feature freeze);
- the 850-case suite;
- Claude inference (blocked).

REQ-TST-006 stays IN_PROGRESS whatever the result.

## Completion report (FIREWORKS_BENCHMARK_DIRECTIVE §27)

| # | Item | Answer |
|---|---|---|
| 1 | Model | `accounts/fireworks/models/glm-5p3-flash`. The owner chose it after `gpt-oss-120b` returned HTTP 404 (not on serverless) |
| 2 | Pricing and sources | $0.15 / $0.03 / $0.50 per 1M (input / cached / output). Sources: fireworks.ai model page and docs.fireworks.ai/serverless/pricing, plus the metadata API (`supportsServerless: true`), all on 2026-12-08. See `benchmarks/fireworks_pilot/pricing.json` |
| 3 | Authentication | `FIREWORKS_API_KEY` from the Codespaces secret, checked for presence only; never displayed. Authentication worked (HTTP 200) |
| 4 | Spending controls | Persistent SQLite ledger in integer nano-USD; atomic reservations; conservative input bound (checked, not guaranteed; corrective §14); settlement from usage; halts; one process per ledger; CI refusal (see "Spending controls") |
| 5 | CI test results | ci 48073862198 (before any paid request), 48075897532 and 48078799032: all jobs passed, including 50 offline tests |
| 6 | Operational ceiling | USD 0.80 (USD 1.00 absolute) |
| 7 | Inference requests | 248: 247 GLM and 1 GPT-OSS (404) |
| 8 | Sessions | 81: 60 A/B/Bc, 20 A8 and 1 failed GPT-OSS session |
| 9 | Completed matched objectives | 20 (A/B/Bc); 20 for A8 |
| 10 | Smoke test | First attempt: 404 → halt and write-off. Second attempt (GLM): 3/3 correct and grounded; every check passed |
| 11–12 | Provider-reported tokens | 321,208 input, 73,613 output (GLM sessions) |
| 13 | Cached tokens | 186,268 reported as cached; charged at the uncached rate in the ledger |
| 14 | Reasoning tokens | 33,432 reported, always ≤ completion tokens |
| 15 | Rounds and tool calls | Median requests: A 4, A8 4, B 2, Bc 2. Median tool calls: 6, 6, 1, 1 |
| 16–19 | Results, correctness, citations, latency | See "Results" above: A8, B and Bc are 15/20 correct each; citations grounded 20/20, 20/20 and 19/20; median session 6.5, 7.3 and 6.9 s |
| 20 | Calculated expenditure | USD 0.0626 at published rates (COMPUTED). The ledger's conservative charge is USD 0.0880 |
| 21 | Provider billing evidence | UNAVAILABLE to this session (no account access). The owner can compare against the Fireworks usage page |
| 22 | Outstanding or ambiguous reservations | 0 |
| 23 | Remaining allowance | USD 0.711987400 operational |
| 24 | Failed or incomplete sessions | 1 GPT-OSS 404; 6 A sessions hit the 4-round cap |
| 25 | Budget enforcement evidence | The 404 halted the run and kept its reservation (written off); no retry. Every response passed the bound checks |
| 26 | Traceability | REQ-TST-006 notes updated; still IN_PROGRESS |
| 27 | CI references | Items 5 and 28 |
| 28 | Branch and PR | `feature/rc-fireworks-benchmark`, PR #33 (base #32), open for owner review |
| 29 | Limitations | See "Limitations" above |
| 30 | **No paid inference in GitHub Actions** | Confirmed. The client refuses CI environments, and no secret exists in Actions |
| 31 | **No Claude benchmark sessions** | Confirmed |
| 32 | **No credentials disclosed or committed** | Confirmed. Staged diffs and every record file were scanned for the key before each commit |
| 33 | **No credit purchases** | Confirmed. No billing setting was touched |
| 34 | **No publication, deployment or licensing change** | Confirmed |

## Billing reconciliation (corrective directive §13–§14, 2026-12-08)

Read-only queries of the provider's billing API (`GET /v1/accounts/{account}/billingUsage`,
`GET .../billing/summary`, `POST .../usageCosts:query`) at 2026-12-08T19:05Z; no inference request
was made. The account identifier is not recorded here.

| GLM 5.3 Flash (standard), 2026-12-08 | Ledger (248 requests) | Provider |
|---|---:|---:|
| Prompt tokens | 321,208 | 321,208 |
| Cached prompt tokens | 186,268 | 186,268 |
| Completion tokens | 73,613 | 73,613 |
| Cost at list prices | USD 0.06263554 (COMPUTED) | USD 0.06263554 |
| Charged by the ledger (cached input at the uncached rate) | USD 0.0880126 | – |

- **Reconciled exactly** for every request the harness sent. The provider's cost is below the
  ledger's conservative settlement, so the ledger overstates spend by USD 0.02537706.
- The one `gpt-oss-120b` request (HTTP 404, written off at its reservation) has no billing line.
- **Not attributable to this project:** the same account shows other usage that is not in the
  ledger:
  - Inkling 2 Mini on 2026-12-08 (USD 0.00288611);
  - GLM 5.3 Flash on 2026-11-24 (USD 0.00192245);
  - GLM 5.3 Flash (Flex) and Inkling 2 Mini on 2026-12-04 to 12-07 (USD 0.05048922: Flex 0.04001671, Inkling 0.01047251).

  All of it predates the ledger (created 13:54 UTC on 12-08), or uses models the harness does
  not call. The billing API does not attribute it to an API key. Account month-to-date: USD
  0.12 (quota usage).
- **Provider-enforced control:** the account's `monthly-spend-usd` quota is 9,999,999 USD, so
  in practice there is no provider cap. Spend alerts are at 100, 1,000 and 10,000 USD.
- **Claims corrected (§14):** the input reservation is a checked conservative bound, not a
  guarantee. Reasoning-token inclusion in `max_tokens`, failed-request billing and provider-added
  context remain undocumented and are covered by halts, not proofs.
- **Owner actions before any of the nine authorized sessions:**
  1. Confirm that the account usage outside the ledger is not this project's, or decide how it
     counts against the USD 1.00 authorization.
  2. Set a provider-enforced cap, for example `firectl quota update monthly-spend-usd --value 1`.
     This is an account-wide setting, so it is the owner's decision.

  Until then no further paid request is made.

## Corrective nine-session pilot: design only, NOT executed (corrective directive §15)

Objectives were chosen before any execution, from `realworld_v1`, one per §15 criterion:

| Objective | Criterion | Why |
|---|---|---|
| q03 (RFC 9110, 422 reason phrase) | demonstrated evidence-recovery failure | lost to the analysis cap before REG-042 |
| q27 (EIA, Brent 2026 forecast) | long document / multi-source | 58-page PDF plus XLSX; killed PDF and a false COMPLETE before REG-041 and REG-043 |
| q24 (Python 3.13.0 release date) | repeated research or unnecessary reasoning | a false COMPLETE invites a wrong answer or a follow-up search |

- **Conditions:** A (fair conventional research: the A8 limits of the previous pilot, same
  tools), Bc-old (`main` `1372e37`), Bc-new (PR #35).
- **Model and settings:** GLM 5.3 Flash, with identical settings, source snapshot (the
  `realworld_v1` replay), answer instructions and session limits across the three conditions.
- **Size:** 3 objectives × 3 conditions = 9 sessions. Results would be diagnostic only.
- **Blocked:**
  - the two owner actions above (unattributed account usage; a provider-enforced cap);
  - PR #35 (the corrections Bc-new would measure) is unreviewed;
  - the harness replays fixture objectives, and running it on `realworld_v1` with a pinned old
    engine needs a harness change that has not been made or verified in CI.

  No paid request was made under the corrective directive.

