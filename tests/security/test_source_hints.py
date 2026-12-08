"""Experimental source hints are untrusted input (ADR-0020, V04 §11–§12).

Covers syntactic validation, that the public contract does not accept hints, that rejected
hints never reach the fetcher, that hinted fetches stay inside the ordinary page-fetch budget,
and that a URL reached both by search and by a hint is fetched once.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dre.config.settings import load_settings
from dre.contracts.models import ResearchRequest
from dre.orchestration.factory import create_engine
from dre.retrieval.hints import MAX_HINTS, SourceHints, validate_hints
from dre.security.ssrf import NetworkPolicy

DATASET = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets" / "discovery_v1"
POLICY = NetworkPolicy()


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",  # metadata, and not https
        "https://169.254.169.254/latest/meta-data/",
        "https://user:pw@docs.example/",
        "https://127.0.0.1/admin",
        "https://[::1]/",
        "https://[::ffff:127.0.0.1]/",
        "https://10.1.2.3/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://printer.local/",
        "https://localhost./",
        "https://docs.example:22/",
        "https://%31%32%37.0.0.1/",
        "file:///etc/passwd",
        "ftp://docs.example/",
        "javascript:alert(1)",
        "http://docs.example/",  # hints must be https
        "https://" + "a" * 600 + ".example/",
    ],
)
def test_malicious_or_invalid_url_hints_rejected(url: str) -> None:
    v = validate_hints(SourceHints(urls=(url,)), POLICY)
    assert v.urls == [] and len(v.rejected) == 1
    assert url not in str(v.rejected)  # reasons only, never echo the value


@pytest.mark.parametrize(
    "domain",
    [
        "localhost",
        "10.0.0.1",
        "intranet.local",
        "*.example",
        "a/b.example",
        "x.internal",
        "example",
        "user@docs.example",
        "docs.example:443",
        "-bad.example",
        "1.2.3.4",
        "[::1]",
        "",
    ],
)
def test_invalid_domain_hints_rejected(domain: str) -> None:
    v = validate_hints(SourceHints(domains=(domain,)), POLICY)
    assert v.domains == [] and len(v.rejected) == 1


def test_valid_hints_normalized_deduplicated_and_capped() -> None:
    v = validate_hints(
        SourceHints(
            urls=("https://Docs.Example/a?utm_source=x", "https://docs.example/a"),
            domains=("RFC-Editor.org.", "rfc-editor.org", "extra.example"),
        ),
        POLICY,
    )
    assert v.urls == ["https://docs.example/a"]
    assert v.domains == ["rfc-editor.org"]
    assert [r for _, r in v.rejected] == ["too many hints"] * (5 - MAX_HINTS)
    assert v.on_hinted_domain("www.rfc-editor.org") and not v.on_hinted_domain("evil-rfc-editor.org")


def test_public_contract_has_no_hint_field() -> None:
    with pytest.raises(ValidationError):
        ResearchRequest.model_validate({"objective": "x", "source_hints": {"domains": ["ietf.org"]}})


def _engine(discovery: bool = False):
    settings = load_settings(
        providers__default="fixture", cache__enabled=False, ranking__authoritative_discovery=discovery
    )
    return create_engine(settings, backend="fixture", fixture_dir=DATASET / "corpus")


def _topic(tid: str) -> dict:
    for line in (DATASET / "topics.jsonl").read_text(encoding="utf-8").splitlines():
        t = json.loads(line)
        if t["id"] == tid:
            return t
    raise KeyError(tid)


@pytest.mark.anyio
async def test_malicious_hints_never_fetched_and_disclosed() -> None:
    mal = json.loads((DATASET / "malicious_hints.json").read_text(encoding="utf-8"))
    t = _topic("c03-nordland-pop")
    async with _engine() as plain:
        base = await plain.research(t["request"])
        base_fetched = list(plain.fetcher.fetched)
    async with _engine() as eng:
        p = await eng.research(
            t["request"],
            experimental_hints=SourceHints(urls=tuple(mal["urls"]), domains=tuple(mal["domains"])),
        )
        assert eng.fetcher.fetched == base_fetched  # nothing hinted was fetched; plan unchanged
        assert not any("site:" in q for q in eng.provider.calls)
    assert any("source hint(s) rejected" in x for x in p.limitations)
    # the fixed-size rejection notice counts toward the evidence allowance: it may cost at most
    # the last (lowest-ranked) slot, never change or reorder the evidence before it. That slot
    # may be dropped, or filled by a shorter lower-ranked passage when the original no longer
    # fits (seen after REG-031, when echo passages stopped resolving the fact)
    got, want = [e.passage for e in p.evidence], [e.passage for e in base.evidence]
    assert len(want) - 1 <= len(got) <= len(want)
    assert got[: len(want) - 1] == want[: len(want) - 1]
    assert p.status == base.status


@pytest.mark.anyio
async def test_url_hint_charged_to_ordinary_budget_and_fetched_once() -> None:
    t = _topic("c08-lx2-undiscoverable")
    hint = t["hints"]["oracle_url"][0]
    async with _engine() as eng:
        p = await eng.research(t["request"], experimental_hints=SourceHints(urls=(hint, hint)))
        fetched = list(eng.fetcher.fetched)
    assert fetched.count(hint) == 1
    assert p.metrics.pages_fetched <= 3  # quick profile page-fetch budget, unchanged by hints
    assert any("host-supplied source hint" in x for x in p.limitations)
    # a hint that search also returns is still one candidate and one fetch
    t2 = _topic("c03-nordland-pop")
    async with _engine() as eng:
        await eng.research(
            t2["request"], experimental_hints=SourceHints(urls=tuple(t2["hints"]["oracle_url"]))
        )
        assert eng.fetcher.fetched.count(t2["primary"][0]) == 1


@pytest.mark.anyio
async def test_domain_hint_uses_only_spare_query_budget() -> None:
    t = _topic("c10-orbitql-site")
    hints = SourceHints(domains=tuple(t["hints"]["user_domain"]))
    async with _engine() as eng:  # quick: 1 query, no spare budget, no site: query
        p = await eng.research({**t["request"], "mode": "quick"}, experimental_hints=hints)
        assert not any(q.startswith("site:") for q in eng.provider.calls)
        assert p.metrics.queries_executed == 1
    async with _engine() as eng:  # standard: a spare query exists, one site: variant
        p = await eng.research({**t["request"], "mode": "standard"}, experimental_hints=hints)
        assert sum(q.startswith("site:") for q in eng.provider.calls) == 1
        assert p.metrics.queries_executed <= 3


@pytest.mark.anyio
async def test_no_hints_and_discovery_off_is_unchanged_behaviour() -> None:
    t = _topic("c01-kmp-471")
    async with _engine() as a:
        pa = await a.research(t["request"])
        fa = list(a.fetcher.fetched)
    async with _engine() as b:
        pb = await b.research(t["request"], experimental_hints=SourceHints())
        fb = list(b.fetcher.fetched)
    assert fa == fb and [e.passage for e in pa.evidence] == [e.passage for e in pb.evidence]
    assert not any("hint" in x for x in pb.limitations)
