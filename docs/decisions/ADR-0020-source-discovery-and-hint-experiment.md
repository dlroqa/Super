# ADR-0020: Source-discovery experiment, experimental source hints, authoritative discovery

- Status: **accepted as experimental**.
  - The source-hint public contract is **not admitted**: the V04 §9 gate is not met, see the
    decision below. The `dre_web_research` input schema is unchanged.
  - Authoritative discovery is implemented, but **off by default**.
- Date: 2026-12-06
- Supersedes nothing. It carries out the evaluation plan of ADR-0016.
- Requirements: REQ-DISC-001, REQ-DISC-002, REQ-DISC-003 (optional, conditional). Related:
  REQ-RANK-004, REQ-RANK-005, REQ-SEC-001, INV-002, INV-007.
- Directive: [V04 §7–§13](../specifications/V04_DIRECTIVE.md)

## Context

In the v0.3 pilot, DRE cited a primary source 5/6 times; the conventional baseline did 6/6. A
second DRE call (one per DRE condition) cancelled out much of the compact encoding's gain.
ADR-0016 proposed a `source_hints` field and asked for a benchmark-only evaluation first. V04 §8
asks for conditions S0–S3. V04 §13 asks for deterministic discovery improvements that do not
rely on a domain being named after the subject.

## Decision

### 1. Benchmark-only hint path (no contract change)

`ResearchEngine.research(..., experimental_hints=SourceHints(urls=..., domains=...))` is a
keyword-only argument of the core engine. **No transport passes it.**
`ResearchRequest` still rejects unknown fields, so `source_hints` sent over MCP, REST or the CLI
is a validation error, as before. A test asserts this.

| Aspect | Behaviour |
|---|---|
| Limits | At most 3 hints, URLs and domains together. A URL may have at most 512 characters, a domain at most 253. |
| URL validation | Hinted URLs must use **https**. They pass the same `validate_url` policy as page fetches: scheme and port allow-lists, no credentials, no non-public IP literals, no `localhost`, `.local` or `.internal`, no percent-encoded hosts. They are canonicalized (tracking parameters dropped) and deduplicated. |
| Domain validation | A domain must be a bare registrable host: IDNA, at least two labels, no IP literal, no wildcard, port, path or user part. |
| Fetching | A hinted URL becomes a candidate with `provider="hint"`. It is fetched through the ordinary SSRF-guarded fetcher, so connect-time DNS checks, rebinding protection, redirect revalidation, size, content-type and decompression limits, per-domain concurrency and deadlines all apply unchanged. Hints are never trusted endpoints. |
| Budget | A hinted fetch is charged to the ordinary page-fetch budget. A domain hint adds one `site:<domain>` variant of the first query, and only from query budget left after the planned queries. In `quick` (1 query) it therefore adds nothing. No budget is ever raised. |
| Dedup | A URL reached through search and a hint is one candidate and one fetch (a test covers this). |
| Priority | Hints change no score. A hinted candidate is eligible for the one reserved fetch slot only when no subject-domain candidate (ADR-0013) exists (see REG-024). |
| Failure | Rejected hints produce one **fixed-size** limitation, "N source hint(s) rejected by policy". Caller-chosen reasons are not echoed, because they would grow the packet. Ordinary discovery continues. |
| Provenance | "N source(s) were reached through a host-supplied source hint (not proof of authority)", or "No evidence came from the host-supplied source hints". The packet schema is unchanged. |
| Cache | Search keys are unchanged. A `site:` query is an ordinary query string in the client's scope. Documents go to the ordinary document cache, keyed by URL. Hints never change scope. |

### 2. Authoritative discovery, `ranking.authoritative_discovery` (default `false`)

- **Document-type cues** (`primary_document_cue`). These are generic: there is no domain list.
  The cues are:
  - a first host label among `docs`, `developer(s)`, `spec(s)` or `standards`;
  - one of the first three path segments among `docs`, `documentation`, `reference`, `spec(s)`,
    `specification`, `standards`, `rfc`, `rfcNNNN`, `release-notes`, `releases` or `changelog`;
  - a title term such as RFC NNNN, specification, standard, documentation, reference manual,
    release notes or technical report.
- **Citation lineage** (`dre.retrieval.links`). After the first batch, DRE reads the `<a href>`
  links in the fetched HTML:
  - external hosts only, at most 64 links per page;
  - no scripts, credentials or non-http(s) schemes.
  A cited URL becomes a candidate with `provider="cited"` if it carries a cue or is cited by at
  least 2 distinct fetched domains. At most 5 are added per request. Links are stored with the
  cached document, so warm requests can reuse them.
- **Held-back slot:** when no authoritative candidate is among the top ranks, the first batch
  fetches one page fewer. The remaining slot can then go to a cited candidate. The total fetch
  budget is unchanged.
- Cues and citations **change no score**. Like hints, they qualify a candidate for the one
  reserved slot and the passage-order promotion only when no subject-domain candidate exists.

### 3. REG-024 (found by the calibration set, fixed before the held-out evaluation)

- **Defect:** the first implementation let any "authoritative" candidate satisfy the
  reserved-slot rule.
  - With wrong domain hints (calibration topics c02, c03, c05), a hinted blog took the slot, or
    its passage was promoted over the documentation passage, which adaptive sizing then dropped.
  - Quick calibration primary inclusion fell from 0.45 to 0.09, and incorrect COMPLETE results
    rose from 3 to 6.
  - The community "/docs/" page in c09 did the same through a cue.
- **Fix:** tiered eligibility. Subject-domain candidates come first, and hints, cues or
  citations count only without one.
- `tests/regression/test_discovery_tiers_reg024.py` covers it.

### 4. Evaluation design (V04 §8, §14)

`benchmarks/datasets/discovery_v1` has 24 topics:

- 12 calibration and 12 held-out, with 11 labelled primary sources in each;
- 58 generated documents, all fictional, on `.example` domains;
- a generator script (`build.py`) that regenerates them.

The cases are ranked low, `site:`-only, cited but not indexed, undiscoverable, subject domain,
unavailable, conflict, unanswerable, and cue trap.

`benchmarks/eval_source_discovery.py` runs every topic cold in `quick` and `standard` under:

| Condition | Information class (V04 §8) |
|---|---|
| S0 | deterministic, existing discovery |
| S1 | user-supplied domain hint (the entities are fictional, so a host could only know the domain from the user) |
| S2o | **oracle diagnostic**: the hint is the labelled primary URL. An upper bound, never production evidence |
| S3 | deterministic authoritative discovery |
| S1+S3 | combination |
| S1w, S2w | incorrect hints |
| Smal | malicious hints (metadata, loopback, private, credentials, non-https, odd ports, local names) |

The metrics are:

- **Discovery:** primary in candidates (discovery recall), primary fetched, and primary in the
  packet (inclusion).
- **Answer quality:** required-fact recall and first-call answerability.
- **Simulated follow-up:** whether facts are missing, or present but with no primary source in
  the packet while one was available.
- **Status and integrity:** incorrect COMPLETE, contradiction retained, and citation
  correctness.
- **Cost:** searches, fetches, fetch failures, backend p50 latency, CPU and packet bytes.
- **Hint handling:** hinted fetches and malicious fetches.
- The report is gated as validity kind `source_discovery` (ADR-0014): no malicious fetch, every
  citation correct, no inclusion regression from wrong or malicious hints.

The live benchmark gains `--condition S0|S1|S2|S3|S1+S3`, which CI runs cold in `quick` on the
8-objective live suite, in a separate `live-discovery` job:

- The live S1 and S2 hints are author-written host knowledge, for example RFC 6585 for HTTP 429.
- They overlap the evaluation labels, so they measure "the host knew the source", not discovery.

### 5. Results ([benchmarks run 47662775943](https://github.com/dlroqa/Super/actions/runs/47662775943) on `06d008c`; `source_discovery` VALID_PASS; identical to the local diagnostic)

The held-out primary-source inclusion, with 11 labelled topics per mode:

| Mode | S0 | S1 | S3 | S1+S3 | S2o (oracle) |
|---|---:|---:|---:|---:|---:|
| quick | 0.455 | 0.455 (+0) | 0.455 (+0) | 0.455 (+0) | 0.909 (+45.5 pp) |
| standard | 0.455 | 0.636 (**+18.2 pp**) | 0.545 (+9.1 pp) | 0.727 (+27.3 pp) | 0.909 (+45.5 pp) |

Cost and safety in held-out `standard`:

- S1 issues 36 searches against 24 for S0, one `site:` query per request.
  - Fetches are the same (48).
  - Backend p50 latency is +0.8 ms and CPU is about the same.
  - Incorrect COMPLETE results fall from 4 to 3.
- S3 makes 1 extra fetch, adds about 3.5 ms p50 and changes CPU by +0.6 ms.
- In every partition and mode, wrong hints (S1w, S2w) and malicious hints (Smal) have exactly
  S0's inclusion and fact recall.
- No hint was ever fetched in Smal, and citation correctness is 1.0 everywhere.

Where discovery fails:

| Case | quick | standard |
|---|---|---|
| `site_only` without citations | only the oracle helps | S1 helps; S3 does not |
| `cited` with one citing page and no cue (h12) | S3 does not follow it, by design | same |
| `cited` with two citers (h04) | the held-back slot is spent on another candidate | S3 fetches the source |
| `undiscoverable` | only the oracle helps | only the oracle helps |
| `unanswerable` (c07, h07) | COMPLETE under every condition (fixed by REG-025) | same |

The unanswerable result was a coverage-heuristic defect: a passage that says the value "has not
been published", or one that only repeats the question, marked the fact resolved.

**REG-025 (fixed after this evaluation, on a later branch).** `fact_resolved_by` now ignores
absence statements and question echoes. Value slots must be met by the remaining text, which
must also share at least half of the fact's terms. A local re-run of `eval_source_discovery.py`
(not CI evidence) gave:

- c07 and h07 are BUDGET_EXHAUSTED with the fact unresolved, in every condition.
- Incorrect COMPLETE falls by one in each of the 32 condition-and-partition cells. The remaining
  ones are the undiscoverable and cited topics.
- Primary inclusion, fact recall, answerability, contradiction retention and citation correctness
  are unchanged in every cell.
- The fixture benchmark (`run_benchmarks.py`) is unchanged apart from timing noise.
- CI confirmed this on `b393939`
  ([benchmarks run 47670139395](https://github.com/dlroqa/Super/actions/runs/47670139395), all
  reports VALID_PASS). c07 and h07 were never COMPLETE in any of their 32 runs, and the
  incorrect-COMPLETE counts equal the local run.

**REG-031 (V05 §12).** Coverage now needs evidence of the value itself:

- quantity facts need a numeric value;
- `date` and `day` facts need a calendar day;
- page title and host may supply the subject, never the value.

A local re-run over the same 384 cases, confirmed in CI ([benchmarks run 47981995697](https://github.com/dlroqa/Super/actions/runs/47981995697) on `250d35a`: discovery VALID_PASS, all 384 statuses identical to the local run):

- incorrect COMPLETE fell from 69 to 3;
- the 3 left are c04 in quick mode, where the required fact does not ask for a person;
- fact recall (sum 242), first-call answerability (242), primary inclusion (201), contradiction
  retention (57) and citation correctness (384) are unchanged in every case;
- 16 correct COMPLETEs on h02 became BUDGET_EXHAUSTED: the primary page never says "API", and
  those cases had resolved only through a question echo.

**REG-033 (V05 §10, quick-mode authority).**

- Problem: quick S3 gained nothing on the held-out set. On h04, an off-subject page
  (`meridian-maps.example/docs/tiles`) carried the `/docs/` cue. It counted as an authoritative
  candidate in sight, so the discovery slot was not held, and the reserve rule then spent that
  slot on it.
- Fix: a cue counts only when the candidate's URL, title or snippet names the objective's
  subject (squashed name, or the subject's acronym as a whole token).
- Result, local re-run over 384 cases, confirmed in CI ([benchmarks run 47984230727](https://github.com/dlroqa/Super/actions/runs/47984230727) on `0dc6707`: all 21 reports VALID_PASS, per-case identical):
  - quick S3 and S1+S3 held-out primary inclusion went from +0 to **+9.1 pp** (h04);
  - every other case is unchanged;
  - searches are unchanged (640), and fetches went from 1381 to 1383 within the same per-request
    budgets (`fetches_not_increased` holds in quick);
  - incorrect COMPLETE (3), contradictions and citations are unchanged.
- Still below the 15 pp gate, so the public hint field stays unadmitted, and the directive does
  not ask for it.

The held-out gate figures above predate REG-025 and are not recomputed here; the fix applies to
every condition equally, so the S1-versus-S0 comparison is unaffected.

**Live attempt 1 (run 47662775943): not evidence.**

- The conditions ran last inside `live-benchmark`, and SearXNG then returned no results.
- S0, S1, S3 and S1+S3 were classified INVALID_ENVIRONMENT: `provider_empty` in 8/8 cases.
- S2 was VALID_TARGET_MISS, with 2 cases without search results and fact recall 0.25. Its hinted
  URLs were still fetched.
- The conditions now run in their own job, with a fresh runner and SearXNG instance.

**Live attempt 2 ([benchmarks run 47663559754](https://github.com/dlroqa/Super/actions/runs/47663559754) on `f442645`): VALID_PASS for every condition.**
In `quick`, cold, one run each, on 8 live objectives (6 with a labelled primary source):

| | S0 | S1 | S3 | S1+S3 | S2 |
|---|---:|---:|---:|---:|---:|
| Primary source in packet | 1/6 | 2/6 | 1/6 | 3/6 | 5/6 |
| Primary among candidates | 4/6 | 4/6 | 3/6 | 4/6 | 6/6 |
| Required-fact recall | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| Pages fetched | 15 | 17 | 17 | 19 | 20 |

- Unlike the fixture `quick` result, live S1 and S1+S3 include one or two more primary sources.
  With one run per condition on live search, one objective is within noise.
- S3 alone does not help live either.
- The live hints are author-written and overlap the labels, so S1 and S2 measure "the host knew
  the source". They do not change the gate decision below.

**Methodological limitations:**

- One author wrote both partitions at the same time, knowing the S3 mechanisms.
- The held-out results were printed once, together with calibration, before the REG-024 fix.
  That fix came from calibration rows only, and no held-out result changed any parameter. Even
  so, the held-out set is not a blind test.
- 11 labelled topics per partition means one topic is 9.1 points.
- The corpus is synthetic. Live results are in the CI benchmark run.

## Decision on the V04 §9 gate

**Not admitted. The implementation stays experimental and the public contract is unchanged.**

| Criterion | S1 (user domain hints) |
|---|---|
| +15 pp primary inclusion, held out | met in `standard` (+18.2); **not met in `quick` (+0)**, the profile the model chose for every first call in both pilots |
| No fact-recall reduction | met (it rose) |
| No citation degradation | met |
| No increase in incorrect COMPLETE | met |
| No security bypass | met on the tests and benchmark (Smal 0 fetches); hints go through the ordinary guarded fetcher |
| No uncontrolled fetch or search increase | fetches equal; searches +50% in `standard`, bounded at +1 per request |
| Latency and CPU | negligible on fixtures |
| Backward compatibility | not applicable (no field added) |

The gate is not met, for these reasons:

1. The gain exists only where spare query budget exists. That is not the path the host takes.
2. The evidence is synthetic, small, from one author, and not a blind held-out test.
3. It is not yet known whether a host would supply useful hints: on fictional entities it
   cannot, and on live objectives the hints were written by the benchmark author.
4. The oracle ceiling (+45 pp) shows that discovery, not ranking, is the main gap. Hints are
   only one way to close it.

To revisit:

- live S0–S3 results repeated over several runs (one run exists: run 47663559754);
- a model-driven check that the host actually supplies useful hints (V04 §30–§31, Bcs);
- a larger corpus that an independent person writes or captures.

## Consequences

- `dre_web_research` is unchanged. Without hints, and with `authoritative_discovery: false`
  (the default), behaviour is identical to v0.3: all existing tests pass unchanged, and a test
  compares the hint-free paths.
- An experimental limitation string may appear, but only when experimental hints are passed,
  which no transport does.
- The fixture provider supports `site:` and an `indexed` flag (`all`, `site` or `none`), so
  discovery failures can be modelled offline.
