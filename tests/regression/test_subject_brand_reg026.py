"""REG-026: a "Brand Product" subject did not recognise the brand's own domain as primary.

``subject_names("When was Lethwyn Studio 5 released?")`` gave only ``lethwynstudio``, so
``www.lethwyn.example`` was not the subject's domain, and the reserved primary slot (ADR-0013) did
not apply. Found by the calibration partition of ``ranking_v1`` (ADR-0024): release-date and
numerical-fact cases selected a question-echo page, a rumour and a shop listing instead.
"""

from __future__ import annotations

from datetime import UTC, datetime

from dre.contracts.models import SearchResult
from dre.ranking.relevance import names_subject, subject_names
from dre.ranking.scoring import fuse, score_candidates, select_sources

W = {"lexical": 0.3, "semantic": 0.25, "authority": 0.2, "freshness": 0.15, "coverage": 0.1}
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_brand_of_a_product_names_its_domain() -> None:
    assert subject_names("When was Lethwyn Studio 5 released?") == {"lethwynstudio", "lethwyn"}
    assert names_subject("www.talmora.example", subject_names("What is the payload of the Talmora K7 drone?"))
    assert "sony" in subject_names("Sony WH-1000XM5 battery life")


def test_whole_names_acronyms_and_short_words_are_not_split() -> None:
    assert subject_names("Who created the Model Context Protocol?") == {"modelcontextprotocol"}
    assert subject_names("When was the Lethwyn Society founded?") == {"lethwynsociety"}
    assert subject_names("What does HTTP Client mean?") == {"httpclient"}
    assert subject_names("Is the Kia EV6 electric?") == {"kiaev6"}  # "Kia": too short
    assert not names_subject(
        "model-railway.example", subject_names("Who created the Model Context Protocol?")
    )


def test_brand_domain_gets_the_reserved_slot() -> None:
    obj = "When was Lethwyn Studio 5 released?"

    def r(url: str, title: str, snippet: str, rank: int) -> SearchResult:
        return SearchResult(
            url=url, title=title, snippet=snippet, provider="f", rank=rank, query=obj, retrieved_at=NOW
        )

    results = [
        r("https://forum.example/lethwyn-faq", f"{obj} Explained", f"{obj} Many readers ask.", 1),
        r(
            "https://blog.example/lethwyn-studio-5-rumours",
            "Lethwyn Studio 5 release date rumours",
            "A leak.",
            2,
        ),
        r(
            "https://news.example/lethwyn-studio-5",
            "Lethwyn Studio 5 release date confirmed",
            "Lethwyn Studio 5 released.",
            3,
        ),
        r(
            "https://wiki.example/Lethwyn_Studio_5",
            "Lethwyn Studio 5 release history",
            "Lethwyn Studio 5 release date.",
            4,
        ),
        r(
            "https://shop.example/lethwyn-studio-5",
            "Lethwyn Studio 5 release - buy now",
            "Lethwyn Studio 5 in stock.",
            5,
        ),
        r("https://www.lethwyn.example/blog/studio-5", "Now available", "Today we ship it to everyone.", 9),
    ]
    ranked = score_candidates(
        fuse([results]),
        objective=obj,
        required_facts=["Lethwyn Studio 5 release date"],
        freshness="any",
        now=NOW,
        weights=W,
        semantic_enabled=False,
        authority_overrides={},
        primary_source_signal=True,
    )
    chosen = select_sources(ranked, limit=3, per_domain=2, reserve_primary=True)
    assert "https://www.lethwyn.example/blog/studio-5" in [c.url for c in chosen]
