# ADR-0031: Real-world evidence corrections (REG-040 – REG-044)

- Status: proposed (corrective PR, owner review)
- Date: 2026-12-08
- Directive: [V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md](../specifications/V05_RC_CORRECTIVE_ACCEPTANCE_DIRECTIVE.md) §5–§9

## Context

On `realworld_v1` (14 real documents, 32 objectives) the primary source was always found, but
fact recall was 0.379 (quick) and 0.431 (standard), with 4 incorrect COMPLETEs per mode. The
corrective directive requires a per-stage attribution of the misses before any change, and
forbids generic ranking work that is not tied to measured failures.

## Attribution (before)

`benchmarks/attribute_realworld.py` follows each expected value through the pipeline and names
the first stage that loses it. Measured on `main` (`1372e37`), process isolation, 31 expected
values per mode
([records](../../benchmarks/reports/corrective/attribution_before/attribution.md)):

| Stage | quick | standard | Kind |
|---|---:|---:|---|
| recovered | 12 | 14 | – |
| evidence selection (in the scored pool, not in the packet) | 12 | 11 | budget and ranking: legitimate packet limits, not changed |
| analysis truncation (beyond the 200k analysis cap) | 3 | 3 | engine defect (REG-042) |
| segmentation (in the text, in no passage) | 2 | 2 | engine defect (REG-040) |
| resource exhaustion (PDF killed at the CPU allowance) | 1 | 1 | budget, with a defect in what was kept (REG-043) |
| download (primary not fetched in quick) | 1 | 0 | legitimate fetch budget |

The incorrect COMPLETEs were all association defects (REG-041): a pre-release's date for the
release (q24, q25), a spreadsheet cell reference read as money (q27), and a comparison read as
the quantity (q17). Each was confirmed by printing the passage that resolved the fact.

## Decision

Five narrow, deterministic corrections, each with a regression test that fails without it.
Decisions used calibration cases only. q28 (held-out) was inspected after REG-043 exposed it and
is a regression case from then on.

1. **REG-040, segmentation.** A list item is a passage of its own, never a "heading". Items
   shorter than `min_passage_chars` are kept when they carry a digit and have at least 12
   characters. Paragraph and table segmentation are unchanged.
2. **REG-041, association.** A fact is not resolved by:
   - a requested version followed by a pre-release qualifier the fact does not use ("3.13.0
     candidate 1");
   - a currency sign preceded by a letter or another sign (cell references such as `$G$2`);
   - a number after "<comparative> than" (shorter, longer, larger, ...; "more/less than" are
     still values).
3. **REG-042, long documents.** The analysis cap (`max_analyzed_chars_per_document`, 200,000)
   is unchanged. Half of it still keeps the document's start. The other half goes to passages
   containing the request's rarest terms (at most 32 terms, inverse passage frequency). The
   selection keeps document order and is still disclosed as partial. Locators and hashes are
   unchanged.
4. **REG-043, long PDFs.** The PDF worker stops reading pages at 75 % of the per-document CPU
   allowance and returns the pages read, marked truncated, with the limitation "A document was
   read to part N of M within its per-document CPU allowance". The hard limits (supervisor and
   `RLIMIT_CPU`) are unchanged, and so are the allowance, the request CPU budget, the deadline and
   the strict profile.
5. **REG-044, association.** Flow quantities (production, inventories, demand, supply, exports,
   imports, sales, revenue, consumption, output) need a number, in a sentence that does not name
   a different flow quantity instead.

## Consequences

Measured on the same machine, same evaluator, true `main` against this branch
([records](../../benchmarks/reports/corrective/)):

| | before | after |
|---|---:|---:|
| realworld_v1 recall, quick / standard | 0.379 / 0.431 | 0.621 / 0.672 |
| held-out only, quick / standard | 0.444 / 0.528 | 0.556 / 0.639 |
| incorrect COMPLETE per mode | 4 | 0 |
| appropriate abstention | 3/3 | 3/3 |
| discovery_v1 (384 runs): changed cases, incorrect COMPLETE | – | 0 changed; 3 (c04, the documented ambiguous label) |
| REG-030 worst-case in-process CPU (bound 12 s) | 7.2 s | 7.8 s |
| realworld standard backend p50 / CPU p50 | 1,712 ms / 1,990 ms | 1,999 ms / 2,427 ms |

- **Trade-offs.**
  - The PDF is now read (and charged) instead of killed.
  - Where REG-043 stops depends on CPU speed, so the number of pages read can differ between
    machines. The packet discloses it. Before, the kill itself was equally speed-dependent and
    returned nothing.
  - Short list items add passages (fixture packets changed by at most 3 tokens).
- **Not changed.** The selection-stage misses (12/11) are values ranked 5th–100th in pools of up
  to 1,800 passages under the quick and standard packet budgets. Fixing them is generic ranking
  or budget work, not a demonstrated defect, so it is outside this directive.
- **Held-out caveat.** The attribution tables printed held-out expected values. No correction
  was chosen from them, but the held-out partition is no longer untouched. `realworld_v2`
  (objectives committed before acquisition) was meant to be the untouched validation set. Its
  page acquisition is blocked (KNOWN_LIMITATIONS).
- English-only heuristics, like REG-015, REG-025 and REG-031.
