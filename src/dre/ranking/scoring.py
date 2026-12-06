"""Candidate fusion, ranking and source selection (MASTER "Ranking").

* Conservative URL canonicalization: only well-known tracking parameters are removed;
  all other (potentially material) parameters and their order are preserved.
* Reciprocal rank fusion across queries/providers.
* Weighted score: lexical (BM25), semantic (optional, OFF in baseline), authority,
  freshness and fact coverage. When semantic is off its weight is redistributed
  proportionally over the remaining signals (explicitly, see ``effective_weights``).
* Authority is NOT popularity: it is an administrator override when configured, otherwise
  cross-query/provider agreement (normalized RRF). This is a provisional heuristic.
* Stable tie-breaking by canonical URL.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dre.contracts.models import Freshness, SearchResult
from dre.query.planner import index_terms
from dre.ranking.bm25 import BM25, normalize_scores
from dre.ranking.relevance import names_subject, subject_names
from dre.retrieval.scheduler import domain_of

_TRACKING_PREFIXES = ("utm_",)
_TRACKING_PARAMS = frozenset(
    {"gclid", "fbclid", "dclid", "msclkid", "mc_cid", "mc_eid", "igshid", "yclid", "_hsenc", "_hsmi"}
)


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    scheme = parts.scheme.casefold()
    host = (parts.hostname or "").casefold()
    port = parts.port
    netloc = host if port is None or (scheme, port) in (("http", 80), ("https", 443)) else f"{host}:{port}"
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.casefold() not in _TRACKING_PARAMS and not k.casefold().startswith(_TRACKING_PREFIXES)
    ]
    path = parts.path or "/"
    return urlunsplit((scheme, netloc, path, urlencode(query, doseq=True), ""))


@dataclass
class Candidate:
    canonical_url: str
    url: str
    title: str
    snippet: str
    provider: str
    best_rank: int
    published_at: datetime | None
    queries: list[str] = field(default_factory=list)
    rrf: float = 0.0
    lexical: float = 0.0
    authority: float = 0.0
    freshness: float = 0.0
    coverage: float = 0.0
    score: float = 0.0
    primary: bool = False  # domain named after the objective's subject
    hinted: bool = False  # experimental host hint (URL or domain); ADR-0020, never public
    cue: bool = False  # title/URL marks a primary document type (authoritative discovery)
    cited_by: int = 0  # distinct fetched source domains that link to it (citation lineage)

    @property
    def authoritative(self) -> bool:
        """Eligible for the one reserved fetch slot. Ranking scores are not changed by this."""
        return self.primary or self.hinted or self.cue or self.cited_by >= 2

    @property
    def domain(self) -> str:
        return domain_of(self.canonical_url)


def fuse(result_lists: list[list[SearchResult]], *, k: int = 60) -> list[Candidate]:
    """Reciprocal rank fusion with URL deduplication (stable)."""
    by_url: dict[str, Candidate] = {}
    for results in result_lists:
        for r in results:
            cu = canonical_url(r.url)
            c = by_url.get(cu)
            if c is None:
                c = Candidate(cu, r.url, r.title, r.snippet, r.provider, r.rank, r.published_at)
                by_url[cu] = c
            elif r.rank < c.best_rank:
                c.best_rank, c.title, c.snippet, c.url = (
                    r.rank,
                    r.title or c.title,
                    r.snippet or c.snippet,
                    r.url,
                )
            if c.published_at is None and r.published_at is not None:
                c.published_at = r.published_at
            if r.query not in c.queries:
                c.queries.append(r.query)
            c.rrf += 1.0 / (k + r.rank)
    return sorted(by_url.values(), key=lambda c: (-c.rrf, c.canonical_url))


def effective_weights(weights: dict[str, float], semantic_enabled: bool) -> dict[str, float]:
    w = {k: float(v) for k, v in weights.items()}
    if not semantic_enabled:
        removed = w.pop("semantic", 0.0)
        total = sum(w.values())
        if total > 0 and removed > 0:
            w = {k: v + removed * (v / total) for k, v in w.items()}
    total = sum(w.values())
    return {k: v / total for k, v in w.items()} if total > 0 else w


_WINDOW_DAYS = {"day": 1.0, "week": 7.0, "month": 31.0, "year": 366.0, "any": 365.0}


def freshness_score(published: datetime | None, freshness: Freshness, now: datetime) -> float:
    if published is None:
        return 0.3 if freshness != "any" else 0.5
    age_days = max(0.0, (now - published).total_seconds() / 86400)
    window = _WINDOW_DAYS[freshness]
    if freshness != "any" and age_days > window:
        return 0.0
    return 0.5 + 0.5 * math.exp(-age_days / window)


def fact_coverage(text_terms: set[str], facts: list[list[str]], fallback: list[str]) -> float:
    if facts:
        hit = sum(1 for f in facts if f and sum(t in text_terms for t in f) / len(f) >= 0.5)
        return hit / len(facts)
    if not fallback:
        return 0.0
    return sum(t in text_terms for t in set(fallback)) / len(set(fallback))


def score_candidates(
    candidates: list[Candidate],
    *,
    objective: str,
    required_facts: list[str],
    freshness: Freshness,
    now: datetime,
    weights: dict[str, float],
    semantic_enabled: bool,
    authority_overrides: dict[str, float],
    k1: float = 1.2,
    b: float = 0.75,
    primary_source_signal: bool = False,
) -> list[Candidate]:
    if not candidates:
        return []
    w = effective_weights(weights, semantic_enabled)
    query_terms = index_terms(objective + " " + " ".join(required_facts))
    fact_terms = [index_terms(f) for f in required_facts]
    docs = [index_terms(f"{c.title} {c.snippet}") for c in candidates]
    lex = normalize_scores(BM25(docs, k1=k1, b=b).scores(query_terms))
    rrf_norm = normalize_scores([c.rrf for c in candidates])
    subjects = subject_names(objective) if primary_source_signal else set()
    for c, lx, rn, terms in zip(candidates, lex, rrf_norm, docs, strict=True):
        c.lexical = lx
        override = authority_overrides.get(c.domain)
        c.primary = primary_source_signal and names_subject(c.domain, subjects)
        if override is not None:
            c.authority = float(override)  # administrator policy wins
        else:
            # search rank is popularity, not authority; the subject's own domain is primary
            c.authority = 1.0 if c.primary else rn
        c.freshness = freshness_score(c.published_at, freshness, now)
        c.coverage = fact_coverage(set(terms), fact_terms, query_terms)
        c.score = (
            w.get("lexical", 0) * c.lexical
            + w.get("authority", 0) * c.authority
            + w.get("freshness", 0) * c.freshness
            + w.get("coverage", 0) * c.coverage
        )
    return sorted(candidates, key=lambda c: (-round(c.score, 9), c.canonical_url))


def select_sources(
    ranked: list[Candidate],
    *,
    limit: int,
    per_domain: int,
    exclude: set[str] | None = None,
    reserve_primary: bool = False,
) -> list[Candidate]:
    """Pick up to ``limit`` candidates with a per-domain diversity cap (stable).

    With ``reserve_primary``, when no authoritative candidate has been attempted or chosen,
    the best one takes the last slot. Nothing else is reordered. Eligibility is tiered
    (ADR-0020): a subject-domain candidate (ADR-0013) always comes first; hinted and
    authoritative-discovery candidates are eligible only when no subject-domain candidate is
    available, so an incorrect hint or a misleading cue cannot displace the ADR-0013 rule.
    Without hints or discovery the rule is exactly the ADR-0013 rule.
    """
    exclude = exclude or set()
    chosen = _select(ranked, limit=limit, per_domain=per_domain, exclude=exclude)
    if not reserve_primary or not chosen:
        return chosen
    has_primary = any(c.primary and c.score > 0 for c in ranked)

    def eligible(c: Candidate) -> bool:
        return c.primary if has_primary else c.authoritative

    if any(eligible(c) for c in chosen):
        return chosen
    if any(eligible(c) and c.canonical_url in exclude for c in ranked):
        return chosen  # an authoritative source was already tried in an earlier batch
    best = next(
        (c for c in ranked if eligible(c) and c.score > 0 and c.canonical_url not in exclude),
        None,
    )
    if best is None:
        return chosen
    if len(chosen) < limit:
        return [*chosen, best]
    return [*chosen[:-1], best]


def _select(ranked: list[Candidate], *, limit: int, per_domain: int, exclude: set[str]) -> list[Candidate]:
    chosen: list[Candidate] = []
    per: dict[str, int] = {}
    for c in ranked:
        if len(chosen) >= limit:
            break
        if c.canonical_url in exclude or c.score <= 0:
            continue
        if per.get(c.domain, 0) >= per_domain:
            continue
        per[c.domain] = per.get(c.domain, 0) + 1
        chosen.append(c)
    return chosen
