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
  - Input: a guaranteed upper bound. GPT-OSS's tokenizer (`o200k_harmony`) is byte-level BPE,
    so every token covers at least one byte. The bound is the serialized request body's UTF-8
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

Tests: `tests/unit/test_fireworks_pilot.py` (47) cover every item in directive §22. They check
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
