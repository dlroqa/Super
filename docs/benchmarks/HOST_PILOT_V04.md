# Model-driven host pilot v0.4 (V04 §30–§33): NOT RUN, blocked

**Status: no session has been run, and no inference was used.** This page records the blocker
and the prepared design, so that the pilot can start as soon as the blocker is cleared. Sessions
used: 0 of the 36 authorized.

## Blocker

V04 §30 requires two things before any inference: "Verify the authentication and billing mode
before inference begins. Stop if additional charges cannot be ruled out."

What could be verified locally on 2026-12-06, without running inference:

| Check | Result |
|---|---|
| `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` | unset |
| `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`, `ANTHROPIC_BASE_URL` | unset |
| Claude Code login | OAuth credentials present (subscription login); Claude Code 2.1.337 |
| Harness guard | stops on any session whose init event reports `apiKeySource` other than `none` |
| **Whether extra usage (overage billing) is enabled on the account** | **cannot be determined from this environment** |

These checks show that the login is a subscription and that no API key is in use. They cannot
show whether usage beyond the plan's included allowance would be billed as extra usage. That is
an account setting that neither the CLI nor the environment exposes. **Additional charges
therefore cannot be ruled out, and the pilot is stopped, as §30 requires.**

A second precondition is also open. §30 authorizes the pilot "only after source-discovery
improvements have passed deterministic validation". The improvements that the Bcs condition
would carry, REG-025 (PR #18) and REG-026 (PR #19), are validated locally, but their CI runs had
not completed when this was written.

**To unblock,** the owner needs to do two things:

1. Confirm that extra usage is disabled on the Claude account, or that the pilot (at most 36
   short sessions) stays within included usage.
2. Confirm that PRs #18 and #19 have passing CI.

## Prepared design (V04 §31)

- **Conditions:**
  - `Bc`: DRE with `dre-compact/1` and the default discovery.
  - `Bcs`: the same, with authoritative discovery on (ADR-0020). `config/` is copied per session
    with `ranking.authoritative_discovery: true`, and the copy is passed as `DRE_CONFIG_DIR`.
  - Nothing else differs. `tests/unit/test_host_pilot_conditions.py` checks this.
  - The conventional baseline `A` stays available. It is needed only if Bcs changes behaviour
    enough to warrant re-checking fairness.
- **Objectives:** the `discovery` set in `benchmarks/host_pilot/objectives.json`, three matched
  held-out topics from `discovery_v1` on its fixture corpus:

  | id | discovery_v1 topic | Why |
  |---|---|---|
  | `disc-h04-cited` | h04, cited primary | The only held-out topic where S3 changes the fixture result (standard mode). The test confirms that Bcs reaches the primary and Bc does not |
  | `disc-h05-control` | h05, primary ranked low | Control: S0 and S3 give the same fixture result |
  | `disc-h07-unanswerable` | h07, unanswerable | Checks abstention. After REG-025 the packet is no longer COMPLETE |

- **Size:** 3 objectives × 2 conditions = 6 sessions, with the condition order randomized per
  objective (seeded). Expand only if a difference appears, and stay within 12 objectives and 36
  sessions in total.
- **Command,** to be run only after the blocker is cleared:

  ```bash
  python benchmarks/host_pilot/run_host_pilot.py --set discovery --conditions Bc,Bcs --out "$OUT"
  ```

  `$OUT` is a new directory. The harness refuses to overwrite raw records.

- **Expected effect, from the deterministic data:** small. In `discovery_v1`, authoritative
  discovery changes held-out primary inclusion only in standard mode, and only for h04. A host
  that calls in quick mode would see no difference. The pilot would measure whether the host's
  mode choice and follow-up behaviour change that. It cannot create an effect that retrieval
  does not have.

## Metrics (V04 §32)

The harness labels every metric as MEASURED, COMPUTED, ESTIMATED or UNAVAILABLE:

- correctness, grounded citations and primary-source citation;
- DRE invocations and follow-up invocations, and inference rounds;
- input-token categories, output tokens and tool-result size;
- end-to-end and backend duration;
- Claude Code's cost estimate (ESTIMATED; not billing; the billed cost is UNAVAILABLE).
