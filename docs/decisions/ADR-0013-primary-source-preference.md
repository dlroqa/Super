# ADR-0013: Primary-source preference (subject-domain signal)

- Status: accepted
- Date: 2026-12-06
- Kind: ranking behaviour. The packet schema and tool input are unchanged. One config key is
  new: `ranking.primary_source_signal`, default `true`.

## Problem (REG-016)

In the Claude Code pilot ([HOST_PILOT.md](../benchmarks/HOST_PILOT.md), finding 5), DRE answered
all three live questions correctly. Each time, though, it cited blogs that ranked high in search
rather than the primary source the conventional baseline found: MDN and the RFC, anthropic.com,
python.org.

The cause is in candidate ranking:

- The `authority` signal was the normalized reciprocal-rank-fusion score unless an administrator
  override existed. Search rank measures popularity, and the specification says that domain
  popularity is not authority (REQ-RANK-004).
- Lexical scoring favours pages that repeat the question's words. A product's own documentation
  often does not repeat them: a "Limits" page never says the product name.

The defect is reproduced offline in `tests/fixtures/corpus_primary`:

- Three secondary pages repeat "Velmora maximum row size". One of them states an outdated beta
  figure.
- The `quick` profile never fetched the documentation. It returned the outdated figure as
  COMPLETE.

## Decision

A generic, deterministic signal. There is no domain list, and the names come only from the
objective.

1. **Subject names**, `ranking.relevance.subject_names`: the proper names and multi-word proper
   phrases in the objective, as compact lower-case strings. Examples: "Python" -> `python`, and
   "Model Context Protocol" -> `modelcontextprotocol`. Question words and stop words are excluded.
2. **Primary candidate**, `names_subject`: a domain label, or a hyphen-separated part of one,
   equals a subject name. Public suffixes and `www` are ignored, so `python.org`,
   `docs.python.org` and `modelcontextprotocol.io` match.
   - An initialism alone does not match: `mcp.so` is a third-party directory.
   - A partial word does not match: `pythonic-tips.example` is not `python`.
3. **Authority:** a primary candidate gets authority 1.0 instead of its search-rank authority.
   Administrator overrides still win.
4. **Reserved fetch slot:** when no primary candidate has been attempted or chosen, the best
   primary candidate takes the last slot of a fetch batch. Each request reserves at most one slot,
   and only when such a candidate exists.
5. **Passage order:** the best fetched passage of a primary source is placed right after the top
   passage. Order only: no score is changed and nothing is removed.
   - Adaptive sizing (ADR-0012) keeps this passage, because it is at most the second source and
     every profile's source target is at least 2.

Contradictions are preserved. Secondary passages are not penalized, and a contradicting claim
stays in the packet. In REG-016 both the documentation's 64 KB and the blog's outdated 16 KB are
returned, and the host model sees the disagreement.

Weights were not raised to force the result. In a sweep, a passage-score bonus large enough for
the `quick` profile was 0.3, which would be fitting the fixture. The structural rules 4 and 5 were
chosen instead.

## Evaluation

| Set | Role | Result |
|---|---|---|
| REG-016 corpus | regression | documentation fetched and its answer in the packet, in `quick` and `standard`; contradicting claim kept |
| `fixture_v1` | calibration and no-regression | recall 1.0, citation correctness 1.0, numeric integrity 1.0, statuses unchanged |
| Pilot requests and REG-015 (`eval_adaptive_sizing.py`) | held-out | recall 1.0, no status change |
| Live suite (CI) | held-out | new metric `primary_source_in_packet` against evaluation-only labels, plus a cold A/B variant with the signal off (`--no-primary-signal`) |

The live labels are in `benchmarks/run_live_benchmark.py`, for grading only, and the engine never
reads them. The signal can only help where a subject has its own domain. With the labelled set,
that is two of the six labelled objectives (python.org, modelcontextprotocol.io). Standards
bodies (MDN, IETF, OWASP, BIPM) are not named after the question's subject, and this signal does
not find them.

## Consequences and limits

- **False positives:**
  - A domain named after a *second* subject also counts. For "Does Quillon support Python 3.9?",
    python.org is treated as primary.
  - Fan sites or squatted domains that use the subject's name count as well.

  The effect is bounded: one reserved slot and one reordered passage.
- **Not found:** standards and reference bodies whose names differ from the subject. Finding them
  needs a calibrated, labelled approach (REQ-RANK-005), not a hardcoded list. Administrators can
  still set `authority_overrides`.
- `ranking.primary_source_signal: false` restores the previous ranking.
