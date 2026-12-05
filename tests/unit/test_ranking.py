from datetime import UTC, datetime

from dre.contracts.models import SearchResult
from dre.ranking.scoring import (
    canonical_url,
    effective_weights,
    freshness_score,
    fuse,
    score_candidates,
    select_sources,
)

NOW = datetime(2025, 7, 1, tzinfo=UTC)


def sr(url: str, rank: int, q: str = "q", title: str = "", snippet: str = "") -> SearchResult:
    return SearchResult(
        url=url, title=title, snippet=snippet, provider="t", rank=rank, retrieved_at=NOW, query=q
    )


def test_canonical_url_is_conservative() -> None:
    assert (
        canonical_url("HTTPS://Example.COM:443/a?id=7&utm_source=x&page=2#frag")
        == "https://example.com/a?id=7&page=2"
    )
    assert canonical_url("http://example.com") == "http://example.com/"
    assert canonical_url("https://example.com/a?b=2&a=1") == "https://example.com/a?b=2&a=1"  # order kept
    assert canonical_url("https://example.com:8443/x") == "https://example.com:8443/x"


def test_rrf_fusion_dedups_urls_and_rewards_agreement() -> None:
    fused = fuse(
        [
            [sr("https://a.example/x?utm_medium=y", 1), sr("https://b.example/", 2)],
            [sr("https://a.example/x", 3, "q2"), sr("https://c.example/", 1, "q2")],
        ]
    )
    assert fused[0].canonical_url == "https://a.example/x"
    assert fused[0].queries == ["q", "q2"] and len(fused) == 3


def test_semantic_weight_redistributed_explicitly() -> None:
    w = effective_weights(
        {"lexical": 0.30, "semantic": 0.25, "authority": 0.20, "freshness": 0.15, "coverage": 0.10}, False
    )
    assert "semantic" not in w and abs(sum(w.values()) - 1) < 1e-9
    assert abs(w["lexical"] - 0.40) < 1e-9 and abs(w["coverage"] - 0.1333333) < 1e-6


def test_freshness() -> None:
    assert freshness_score(None, "any", NOW) == 0.5
    assert freshness_score(datetime(2025, 6, 30, tzinfo=UTC), "week", NOW) > 0.9
    assert freshness_score(datetime(2024, 1, 1, tzinfo=UTC), "month", NOW) == 0.0


def test_ranking_stable_and_diverse() -> None:
    cands = fuse(
        [
            [sr(f"https://same.example/{i}", i + 1, title="quillon memory") for i in range(4)]
            + [sr("https://other.example/", 5, title="quillon memory")]
        ]
    )
    ranked = score_candidates(
        cands,
        objective="quillon memory",
        required_facts=[],
        freshness="any",
        now=NOW,
        weights={"lexical": 1.0},
        semantic_enabled=False,
        authority_overrides={},
    )
    again = score_candidates(
        fuse(
            [
                [sr(f"https://same.example/{i}", i + 1, title="quillon memory") for i in range(4)]
                + [sr("https://other.example/", 5, title="quillon memory")]
            ]
        ),
        objective="quillon memory",
        required_facts=[],
        freshness="any",
        now=NOW,
        weights={"lexical": 1.0},
        semantic_enabled=False,
        authority_overrides={},
    )
    assert [c.canonical_url for c in ranked] == [c.canonical_url for c in again]
    chosen = select_sources(ranked, limit=4, per_domain=2)
    assert sum(c.domain == "same.example" for c in chosen) == 2
    assert any(c.domain == "other.example" for c in chosen)
