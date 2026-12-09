"""Pure post-retrieval stages, shared by the in-process path and the stage worker (ADR-0034).

The engine runs these functions in its own process by default. With the opt-in hybrid
(``defaults.isolation.stage_workers: on``, ADR-0032 option 4, ADR-0034) the same functions run
in a supervised stage worker, so the results are identical by construction:

- :func:`score_passages`: passage scoring for ``EXTRACT_EVIDENCE``, which is BM25 over the
  passage pool plus fact coverage per passage. It is the largest in-service CPU consumer:
  about 62 % of the worst case (`benchmarks/eval_inprocess_cpu.py`, profiled 2026-12-09).
- :func:`simhash_texts`: document fingerprints for ``DEDUPLICATE_EVIDENCE``, about 18 %.
- :func:`prepare_document` (final consolidation §7, 2026-12-09): the per-document work that runs
  before scoring. It applies query-directed bounding of a long document
  (:func:`select_for_analysis`, REG-042) and injection screening of the kept passages. In the
  integrated hybrid baseline, these were about 44 % and 48 % of the service CPU left at CPU
  allowances of 0.5-2 s on the worst case; they produce most of the whole-request overshoot.

Both are deterministic pure functions of their inputs. They take no clock, randomness, I/O,
cache or credentials. The stage worker receives only the inputs below: no URLs beyond the page
context string, no tenant, no request id.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dre.evidence.coverage import PassageView, fact_view, passage_view, resolves
from dre.evidence.dedup import simhash
from dre.evidence.extraction import Passage
from dre.query.planner import index_terms
from dre.ranking.bm25 import BM25, normalize_scores
from dre.ranking.relevance import is_creator_question, states_creator
from dre.security.content import looks_like_injection

ANSWER_TYPE_WEIGHT = 0.2  # creator questions only: a passage stating who created the subject (REG-015)
SNIPPET_WEIGHT = 0.5  # snippet-only evidence ranks below fetched text


def score_passages(
    views: Sequence[PassageView],
    meta: Sequence[tuple[float, bool]],
    *,
    query_terms: Sequence[str],
    aliases: Sequence[str],
    facts: Sequence[str],
    objective: str,
    wanted_ids: frozenset[str] | set[str],
) -> list[tuple[int, float]]:
    """(index, raw score) for every relevant passage, in input order.

    ``meta[i]`` is ``(source score, snippet only)`` for ``views[i]``. A passage with no lexical
    match and no resolved fact is dropped. Scores are not normalized here: the caller divides
    by the top score.
    """
    bm = BM25([v.index_terms for v in views])
    lex = normalize_scores(bm.scores(index_terms(" ".join([*query_terms, *aliases]))))
    creator_q = is_creator_question(objective)
    fviews = [fact_view(f) for f in facts]
    out: list[tuple[int, float]] = []
    for i, ((src, snip), lx, pv) in enumerate(zip(meta, lex, views, strict=True)):
        fact_hits = sum(1 for fv in fviews if resolves(fv, pv)) / len(facts) if facts else 0.0
        if lx <= 0 and fact_hits == 0:
            continue
        score = 0.6 * lx + 0.25 * src + 0.15 * fact_hits
        if creator_q and states_creator(pv.text, objective):
            score += ANSWER_TYPE_WEIGHT
        if wanted_ids:
            present = {t.replace(",", "") for t in pv.tokens}
            if not wanted_ids & present:
                score *= 0.6  # protected identifier (version/number) mismatch
        if snip:
            score *= SNIPPET_WEIGHT
        out.append((i, score))
    return out


def simhash_texts(texts: Sequence[str]) -> list[int]:
    return [simhash(t) for t in texts]


SELECTION_TERMS = 32


def select_for_analysis(passages: list[Passage], terms: list[str], limit: int) -> list[Passage]:
    """Passages for the analysis cap, in document order (REG-042; see ``ResearchEngine._bounded``).

    Half of ``limit`` keeps the document's leading passages. The rest takes passages by the summed
    inverse passage frequency of the request terms they contain (ties: earlier first), then the
    remaining room continues the leading run. Substring tests on casefolded text only, for at most
    ``SELECTION_TERMS`` terms.
    """
    # at most SELECTION_TERMS terms, the most distinctive first (with a digit, then longest): an
    # objective at the 8,192-character contract limit has hundreds of terms, and the scan is
    # passages x terms (REG-030 worst case: 7.4 s -> 20.7 s uncapped)
    uniq = sorted(
        {t.casefold() for t in terms if len(t) > 1},
        key=lambda t: (not any(c.isdigit() for c in t), -len(t), t),
    )[:SELECTION_TERMS]
    lowered = [p.text.casefold() for p in passages]
    hits = [[t for t in uniq if t in low] for low in lowered]
    df: dict[str, int] = {}
    for h in hits:
        for t in h:
            df[t] = df.get(t, 0) + 1
    chosen: set[int] = set()
    used = 0
    head = limit // 2
    for i, p in enumerate(passages):
        if used + len(p.text) > head:
            break
        chosen.add(i)
        used += len(p.text)
    scored = sorted(
        ((sum(1.0 / df[t] for t in h), i) for i, h in enumerate(hits) if h and i not in chosen),
        key=lambda x: (-x[0], x[1]),
    )
    for _, i in scored:
        n = len(passages[i].text)
        if used + n <= limit:
            chosen.add(i)
            used += n
    for i, p in enumerate(passages):  # leftover room: continue the leading run
        if i in chosen:
            continue
        if used + len(p.text) > limit:
            break
        chosen.add(i)
        used += len(p.text)
    return [passages[i] for i in sorted(chosen)]


def prepare_document(
    texts: Sequence[str], *, terms: list[str], limit: int, bound: bool
) -> tuple[list[int], list[int]]:
    """Per-document preparation before scoring: (kept, flagged).

    ``kept`` lists the indices of the passages that the analysis keeps, in document order. With
    ``bound`` (the document's text exceeds ``limit``), these are the passages chosen by
    :func:`select_for_analysis`; otherwise every passage is kept. ``flagged`` lists the positions
    *within kept* of the passages that resemble prompt injection. The engine does exactly this
    in process (``_bounded``, then the screening loop of ``_extract_evidence``), so both paths
    agree by construction.
    """
    ps = [Passage(t, i) for i, t in enumerate(texts)]
    keep = select_for_analysis(ps, terms, limit) if bound else ps
    kept = [p.order for p in keep]
    flagged = [j for j, p in enumerate(keep) if looks_like_injection(p.text)]
    return kept, flagged


# ------------------------------------------------------------------ worker side
MAX_STAGE_PASSAGES = 20_000  # far above any profile's pool; a bound on worker input


def run_stage(req: dict[str, Any]) -> dict[str, Any]:
    """Stage worker entry point: validate the structured input, run the pure stage."""
    stage = req.get("stage")
    if stage == "score_passages":
        rows = req.get("passages")
        if not isinstance(rows, list) or len(rows) > MAX_STAGE_PASSAGES:
            raise ValueError("passages")
        views: list[PassageView] = []
        meta: list[tuple[float, bool]] = []
        for r in rows:
            if not (isinstance(r, list) and len(r) == 4):
                raise ValueError("passage row")
            text, ctx, src, snip = r
            if not (isinstance(text, str) and isinstance(ctx, str) and isinstance(snip, bool)):
                raise ValueError("passage row types")
            views.append(passage_view(text, ctx))
            meta.append((float(src), snip))
        scores = score_passages(
            views,
            meta,
            query_terms=_strs(req.get("query_terms")),
            aliases=_strs(req.get("aliases")),
            facts=_strs(req.get("facts")),
            objective=str(req.get("objective", "")),
            wanted_ids=frozenset(_strs(req.get("wanted_ids"))),
        )
        return {"scores": [[i, s] for i, s in scores]}
    if stage == "simhash":
        texts = _strs(req.get("texts"))
        return {"hashes": simhash_texts(texts)}
    if stage == "prepare_document":
        texts = _strs(req.get("texts"))
        limit, bound = req.get("limit"), req.get("bound")
        if len(texts) > MAX_STAGE_PASSAGES or type(limit) is not int or limit < 1 or type(bound) is not bool:
            raise ValueError("prepare_document input")
        kept, flagged = prepare_document(texts, terms=_strs(req.get("terms")), limit=limit, bound=bound)
        return {"kept": kept, "flagged": flagged}
    raise ValueError("unknown stage")


def _strs(v: object) -> list[str]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError("expected a list of strings")
    return v
