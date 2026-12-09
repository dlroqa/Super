"""Pure post-retrieval stages, shared by the in-process path and the stage worker (ADR-0034).

The engine runs these functions in its own process by default. With the opt-in hybrid
(``defaults.isolation.stage_workers: on``, ADR-0032 option 4, ADR-0034) the same functions run
in a supervised stage worker, so the results are identical by construction:

- :func:`score_passages`: passage scoring for ``EXTRACT_EVIDENCE``, which is BM25 over the
  passage pool plus fact coverage per passage. It is the largest in-service CPU consumer:
  about 62 % of the worst case (`benchmarks/eval_inprocess_cpu.py`, profiled 2026-12-09).
- :func:`simhash_texts`: document fingerprints for ``DEDUPLICATE_EVIDENCE``, about 18 %.

Both are deterministic pure functions of their inputs. They take no clock, randomness, I/O,
cache or credentials. The stage worker receives only the inputs below: no URLs beyond the page
context string, no tenant, no request id.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dre.evidence.coverage import PassageView, fact_view, passage_view, resolves
from dre.evidence.dedup import simhash
from dre.query.planner import index_terms
from dre.ranking.bm25 import BM25, normalize_scores
from dre.ranking.relevance import is_creator_question, states_creator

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
    raise ValueError("unknown stage")


def _strs(v: object) -> list[str]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError("expected a list of strings")
    return v
