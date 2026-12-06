from datetime import UTC, datetime, timedelta

import pytest

from dre.cache.freshness import acceptable, classify_document, content_ttl, request_max_age

NOW = datetime(2026, 12, 5, tzinfo=UTC)


@pytest.mark.parametrize(
    ("url", "title", "text", "pub", "expected"),
    [
        ("https://brindle.example/pricing", "Pricing", "", None, "prices"),
        ("https://x.example/plans-page", "Plans", "Basic $5 per month. Pro $20 per month, billed yearly.",
         None, "prices"),
        ("https://news.example/live/election", "Election", "", None, "live"),
        ("https://shop.example/product/123", "Widget", "", None, "products"),
        ("https://docs.quillon.example/releases/4.2", "Release notes", "", None, "software_docs"),
        ("https://proj.readthedocs.io/en/latest/", "Docs", "", None, "software_docs"),
        ("https://arxiv.org/abs/2401.00001", "Paper", "", None, "publications"),
        ("https://paper.example/blog/2026/12/post", "Post", "", NOW - timedelta(days=1), "news"),
        ("https://site.example/essay", "Essay", "", NOW - timedelta(days=3000), "historical"),
        ("https://www.rfc-editor.org/rfc/rfc9110.txt", "RFC", "", None, "static"),
        ("https://site.example/about", "About", "We make things.", None, "default"),
    ],
)  # fmt: skip
def test_classify(url: str, title: str, text: str, pub: datetime | None, expected: str) -> None:
    assert classify_document(url, title, text, pub, now=NOW) == expected


def test_ttl_lookup_falls_back_to_default() -> None:
    assert content_ttl("prices", {"prices": 60, "default": 100}) == 60
    assert content_ttl("unknown", {"default": 100}) == 100


def test_request_max_age() -> None:
    caps: dict[str, float | None] = {"day": 3600, "any": None}
    assert request_max_age("any", "history of the printing press", caps, 900) is None
    assert request_max_age("day", "history of the printing press", caps, 900) == 3600
    assert request_max_age("any", "current price of the Pro plan", caps, 900) == 900
    assert request_max_age("day", "latest release", caps, 900) == 900


def test_acceptable() -> None:
    assert acceptable(None, 1000.0, None)
    assert not acceptable(None, 1000.0, 60)  # unknown age cannot satisfy a cap
    assert acceptable(950.0, 1000.0, 60) and not acceptable(900.0, 1000.0, 60)
