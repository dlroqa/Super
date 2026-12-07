"""Authoritative discovery building blocks (ADR-0020): cues, link extraction, fixture site:."""

from __future__ import annotations

from pathlib import Path

import pytest

from dre.providers.fixture import FixtureCorpus, FixtureProvider
from dre.ranking.relevance import primary_document_cue
from dre.retrieval.links import MAX_LINKS_PER_PAGE, outbound_links

DATASET = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets" / "discovery_v1"


@pytest.mark.parametrize(
    ("url", "title", "cue"),
    [
        ("https://www.rfc-editor.org/rfc/rfc6585", "", True),
        ("https://docs.python.org/3/license.html", "", True),
        ("https://example.org/a", "RFC 6585: Additional HTTP Status Codes", True),
        ("https://example.org/specs/x", "", True),
        ("https://example.org/news/standardized-tests", "Ten tips", False),
        ("https://blog.example/velmora-row-size", "Velmora row size explained", False),
        ("https://example.org/a/b/c/docs/x", "", False),  # only the first path segments count
    ],
)
def test_primary_document_cue(url: str, title: str, cue: bool) -> None:
    assert primary_document_cue(url, title) is cue


def test_outbound_links_bounded_external_and_inert() -> None:
    html = (
        '<a href="/local">own</a><a href="https://other.example/p#frag">Spec</a>'
        '<a href="https://other.example/p">dup</a><script>var a="<a href=\'https://s.example\'>"</script>'
        '<a href="javascript:alert(1)">js</a><a href="https://u:p@cred.example/">cred</a>'
        '<a href="mailto:x@y.example">mail</a><a href="//proto.example/rel">rel</a>'
        + "".join(f'<a href="https://many{i}.example/">m</a>' for i in range(200))
    )
    links = outbound_links(html, "https://own.example/page")
    urls = [u for u, _ in links]
    assert urls[0] == "https://other.example/p" and links[0][1] == "Spec"
    assert "https://s.example/" not in urls and not any("cred.example" in u for u in urls)
    assert "https://proto.example/rel" in urls
    assert len(links) <= MAX_LINKS_PER_PAGE
    assert outbound_links("<a href=x>", "https://own.example/") == []  # malformed markup is safe


@pytest.mark.anyio
async def test_fixture_site_operator_and_indexed_flag() -> None:
    prov = FixtureProvider(FixtureCorpus(DATASET / "corpus"))

    async def urls(q: str) -> list[str]:
        res = await prov.search(q, freshness="any", language=None, region=None, limit=20, timeout_s=1)
        return [r.url for r in res]

    spec = "https://spec.orbitql.example/v2/limits"
    assert spec not in await urls("OrbitQL 2 nested subqueries")  # indexed: site
    assert await urls("site:orbitql.example OrbitQL 2 nested subqueries") == [spec]
    hidden = "https://archive.tessaract-lab.example/papers/2019-orbit-decay"
    assert hidden not in await urls("site:tessaract-lab.example Tessaract orbit decay")  # indexed: none
