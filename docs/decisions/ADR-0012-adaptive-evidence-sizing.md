# ADR-0012: Adaptive evidence sizing (marginal-gain packing)

- Status: accepted
- Date: 2026-12-06
- Kind: behaviour change within the existing contract. The packet schema and the tool input are
  unchanged. One config block is new (`defaults.adaptive_sizing` in `config/defaults.yaml`).

## Problem

`max_evidence_tokens` is a ceiling, but DRE filled it whenever enough relevant passages existed.
A simple question therefore received as much text as a complex one.

- **Model-driven pilot** ([HOST_PILOT.md](../benchmarks/HOST_PILOT.md)):
  - DRE's tool result had a median of 1 864 estimated tokens, against 715 for conventional tools.
  - The larger result raised cache-creation and output tokens and Claude Code's cost estimate,
    even though DRE saved a tool call and a round.
  - The pilot packets ended in long tails of weakly relevant passages. For example, the advisory
    question had 13 passages, and 11 of them scored at or below 0.07 of the top score.
- **Simulated fixture comparison:** A-par-full computed 2 373 cumulative input tokens against
  2 958 for DRE ([run 47566421027](https://github.com/dlroqa/Super/actions/runs/47566421027)).
  There are two causes:
  1. Fixture pages are small, so reading them in full is cheap.
  2. DRE padded its packet up to the allowance with passages that added nothing.

- **Structure dominates the packet.** In the pilot packets, passage text was only about a third
  of the result:
  - for example `rel-date` was 1 611 of 5 592 bytes;
  - the rest is per-item fields (about 107 bytes per item), per-source metadata (about 237 bytes
    per source, including a 64-character `content_hash` and a `retrieved_at`), limitations
    (732 bytes) and the envelope.

  Every padding passage therefore costs more than its text. Sizing removes this overhead together
  with the passage. Compacting the schema itself would be a contract change and is not part of
  this decision (see Consequences).

The master specification already requires stopping on "low marginal gain" (REQ-BUD-006). Until
now that rule applied only to retrieval rounds, not to evidence packing.

## Decision

A deterministic selection step, `dre.evidence.sizing.select`, runs on the ranked,
diversity-ordered candidates before token packing.

1. The best passage is always kept.
2. A passage scoring at least `relative_floor` (0.3) of the top score is kept.
3. A passage that conflicts with a kept passage is always kept, whatever its score.
   Contradictions are never removed by sizing (REQ-RANK-004).
4. While fewer than the profile's `target_sources_min` full-text sources are kept, the best
   passage of each new source is kept. Sizing therefore never changes whether the independence
   target is met, so the status does not change.
5. Any other passage is kept only for a concrete marginal gain, and only if it scores at least
   `coverage_floor` (0.1). The gain must be one of:
   - it resolves a required fact that no kept passage resolves;
   - it contains a query term that no kept passage contains.
6. The rest are omitted. The omission is disclosed in `limitations` with a count and with the
   way to get more evidence (a deeper mode).

Passages are not cut or rewritten by this step. Numbers, dates, negations, qualifiers, security
statements, versions and provenance are preserved as before, because kept passages are verbatim.
Token packing, extractive compression, integrity validation and the final accounting are
unchanged and still enforce the ceiling.

## Calibration (no hardcoding, separate sets)

`benchmarks/eval_adaptive_sizing.py` sweeps `relative_floor` over {off, 0.2, 0.3, 0.4, 0.5}.

- **Calibration set:** `benchmarks/datasets/fixture_v1.jsonl`. The floor was chosen here, as the
  most conservative value that achieves most of the reduction:
  - total result tokens fell 32% at 0.3 and 35% at 0.4 (16 628 -> 11 251 and 10 781);
  - expected-answer recall stayed 1.0;
  - no status changed.
- **Held-out sets** (never used to choose the floor):
  - the 7 requests Claude Code itself sent in the pilot, replayed on fixtures: 30% fewer tokens,
    recall 1.0, no status change;
  - the REG-015 corpus: recall 1.0.
- **Live:** the `benchmarks` workflow runs the live suite with sizing on, and a cold A/B variant
  with sizing off.

The local figures above are from the development container. The authoritative figures are the
benchmark run recorded in README.

Measured trade-off: the fixture benchmark's `numeric_recall` falls from 1.0 to 0.9. The
`rel-date` case ("When was Quillon 4.2 released?") lists "18%" and "2 GB" as page numerics.
Neither is about the release date, and they were present only in padding passages. This is
already noted in [docs/benchmarks](../benchmarks/README.md). The dataset was not changed to hide
the drop. `numeric_integrity` (every number in every passage occurs in its source) stays 1.0.

**Live result** ([run 47600433361](https://github.com/dlroqa/Super/actions/runs/47600433361), cold A/B in the same job):

- Result tokens: p50 2 522 with sizing on, 2 508 with it off. Recall was 8/8 in both.
- Live packets are limited by the token budget: 4–14 passages were omitted for budget, and 0–4
  for low gain.
- Answer passages scored down to 0.30 of the top score (HTTPS port question), so on live pages
  the 0.3 floor is already at the edge. Raising it would lose answers.
- The saving on live questions has to come from elsewhere:
  - the host choosing `quick`, which the model did in the pilot;
  - a more compact encoding (see Consequences).

## Compatibility

- **Schema:** unchanged. Version `1.0`.
- **Inputs:** unchanged. `max_evidence_tokens` keeps its meaning as a ceiling. Results were
  always allowed to be smaller, and that already happened whenever few passages were relevant.
- **Clients** that relied on the packet filling the allowance get fewer, stronger passages. They
  can get the previous behaviour in two ways:
  - ask for a deeper `mode`, whose larger source target keeps more passages;
  - as an operator, set `defaults.adaptive_sizing.enabled: false`.
- **Status:** unchanged on every calibration and held-out case. Rule 4 guarantees this for the
  independence check. Required facts are only ever added by rule 5, never removed.
- **Cache:** cached documents and search results are unaffected. Selection happens per request.

## Consequences

- Smaller results for simple questions. Complex questions keep many passages, because more of
  them clear the floor or add facts, terms or sources.
- One more disclosure line when passages are omitted.
- The floors are provisional. Re-calibrate them together with the ranking weights (REQ-RANK-005),
  on a larger labelled set, with calibration and held-out splits kept separate.
- Not decided here: a more compact packet encoding (shorter hashes, omitted default flags,
  one shared `retrieved_at`). That changes the schema, so it needs its own ADR, a schema version
  and a compatibility analysis.
- Limitation: relevance scores are lexical, so a relevant passage that uses none of the query's
  terms can fall below the floor. Rule 5 only keeps such a passage when it resolves a required
  fact.
