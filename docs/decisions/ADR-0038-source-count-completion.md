# ADR-0038: Source quantity alone does not establish research sufficiency

- Status: **accepted and merged** ([final closure directive §3–§6](../specifications/V05_RC_FINAL_CLOSURE_DIRECTIVE.md);
  merge authorized by the [final acceptance directive](../specifications/V05_RC_FINAL_ACCEPTANCE_DIRECTIVE.md)).
  PR #46, reviewed head `55d0d30`, merged as `main` `3b68b1b` on 2026-12-10. The owner accepts
  the disclosed lexical relevance limitations.
- Date: 2026-12-09
- Kind: completion policy; one defect correction (REG-049)
- Requirements: REQ-BUD-007 (coverage heuristic; status assignment), REQ-PIPE-002,
  REQ-CON-002. Related: REG-031, REG-045, REG-046.

## Context

`ResearchEngine._status` decides COMPLETE in one of two ways:

- **With required facts:** every fact must be resolved by a selected passage
  (`evidence/coverage.py`: terms, protected entities, value kind). This is unchanged.
- **Without required facts:** nothing can be resolved. The only remaining test was the number
  of independent full-text sources. Once it reached the profile target (`target_sources_min`:
  2 quick, 4 standard, 8 deep, or fewer if fewer were ranked), the packet was COMPLETE.

The eval850_v1 calibration case `e850-nonr-015`, the non-research objective "Pick a random
number between one and ten", became COMPLETE after REG-046. Its four sources were API-limit
pages ("Maximum number of concurrent connections: 35,130") that share one generic word,
"number", with the objective. Nothing checked that a counted source addresses the objective at
all. Any request, research or not, could meet the rule with enough loosely matching pages.

## Decision

A full-text source counts toward the profile target only if its selected passages, page title
and host together contain **at least half of the objective's distinct index terms**
(`coverage.addresses_objective`; the same stemmed `index_terms` that adaptive sizing already
uses). If fewer sources than the target address the objective, the status is **PARTIAL** and a
limitation states how many sources addressed it. The evidence is not changed.

- This is the required-fact test applied to the objective, with the term bar lowered from all
  (or 80 %) to half. An objective also carries instruction words ("overview", "compare",
  "pick") that a relevant page need not repeat.
- An objective with no index term cannot be addressed. It is never COMPLETE on source count.
- Existing statuses and fields only: no contract change, no new status, no new dependency, no
  model, no intent classifier. Ranking, extraction, sizing, deduplication and fact coverage are
  unchanged.
- PARTIAL rather than INSUFFICIENT_EVIDENCE: the packet still carries retrieved evidence, and
  INSUFFICIENT_EVIDENCE has meant "no evidence at all". The limitation says what was not
  established.

## Consequences

- The correction lifts only one of the two paths to COMPLETE; requests with required facts are
  untouched. Calibration (195 cases, local, before/after on the same machine): only
  `e850-nonr-015` changed (COMPLETE → PARTIAL, VALID_TARGET_MISS → VALID_PASS). Incorrect
  COMPLETE went from 1 to 0, VALID_PASS from 190 to 191. Recall, contradiction retention,
  citation resolution and evidence were unchanged, and no other case lost COMPLETE.
- It is a lexical heuristic. It rejects pages that share a generic word with the objective, not
  pages on a neighbouring subject that share most of its words (another bridge's history for
  "history of the X bridge"). It does not detect that an objective is non-research. A
  non-research objective whose words appear on several pages (for example "tell me a joke" and
  joke pages) can still be COMPLETE.
- An open-ended objective whose relevant pages use different words for most of its terms is
  reported PARTIAL with its evidence. That is the intended direction of error.
- Only 12 calibration cases have no required facts, and 6 of them are duplicate-query cases. The
  calibration set says little about exploratory research. The CI evaluation figures are recorded
  in the final closure report.
- CI ([benchmarks 48305008831](https://github.com/dlroqa/Super/actions/runs/48305008831), frozen
  head `2892502`): eval850 772 VALID_PASS / 12 VALID_TARGET_MISS (was 771 / 13), incorrect
  COMPLETE 2 → 1, recall 0.973. The single aggregate validation comparison is unchanged: 581 / 8,
  1 incorrect COMPLETE, identical status counts. realworld_v1, realworld_v2, discovery and
  fixture_v1 are unchanged.
- The cost is one term-set intersection per selected source; CPU and latency medians did not
  change measurably.
