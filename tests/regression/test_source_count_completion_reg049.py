"""REG-049: source quantity alone must not establish research sufficiency.

Found on the eval850_v1 **calibration** case ``e850-nonr-015`` (final closure directive §3; the
investigation and the correction use calibration and regression data only). The non-research
objective "Pick a random number between one and ten" was reported COMPLETE.

Mechanism (``ResearchEngine._status``): an objective without required facts has nothing for
coverage assessment to resolve, so the only remaining test was the *number* of independent
full-text sources: once it reached the profile target (4 in ``standard``) the packet was
COMPLETE. The four sources were API-limit pages ("Maximum number of concurrent connections:
35,130") that share a single generic word, "number", with the objective. Nothing checked that a
source addresses the objective at all.

Correction: a full-text source counts toward the target only when its selected passages, title
and host contain at least half of the objective's distinct index terms
(``coverage.addresses_objective``); otherwise the packet is PARTIAL with a limitation, and the
evidence is kept. Explicit required facts keep their own evidence-based criterion unchanged.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from dre.cache.store import Cache
from dre.config.settings import Settings, load_settings
from dre.contracts.compact import render
from dre.contracts.models import EvidencePacket, ResearchStatus
from dre.evidence.coverage import addresses_objective
from dre.orchestration.engine import ResearchEngine
from dre.orchestration.factory import create_engine

REPO = Path(__file__).resolve().parents[2]
NOTE = "address the objective"  # substring of the limitation the correction adds

pytestmark = pytest.mark.anyio


def _page(title: str, paragraphs: list[str]) -> str:
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    return (
        f"<!doctype html><html><head><title>{title}</title></head><body><main><article>"
        f"<h1>{title}</h1>{body}</article></main></body></html>"
    )


def _corpus(root: Path, docs: list[tuple[str, str, str, list[str]]]) -> Path:
    """docs: (url, title, snippet, paragraphs)."""
    root.mkdir(parents=True, exist_ok=True)
    index = []
    for i, (url, title, snippet, paras) in enumerate(docs):
        name = f"d{i}.html"
        (root / name).write_text(_page(title, paras), encoding="utf-8")
        index.append({"url": url, "title": title, "file": name, "snippet": snippet})
    (root / "index.json").write_text(
        json.dumps({"reference_time": "2025-07-01T00:00:00Z", "documents": index}), encoding="utf-8"
    )
    return root


def _settings(page_fetches: int | None = None) -> Settings:
    s = load_settings(REPO / "config", cache__enabled=False)
    if page_fetches is None:
        return s
    profiles = {k: v.model_copy(update={"page_fetches": page_fetches}) for k, v in s.budgets.profiles.items()}
    return s.model_copy(update={"budgets": s.budgets.model_copy(update={"profiles": profiles})})


async def _run(corpus: Path, request: dict[str, Any], settings: Settings | None = None) -> EvidencePacket:
    eng: ResearchEngine = create_engine(
        settings or _settings(),
        backend="fixture",
        fixture_dir=corpus,
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )
    try:
        return await eng.research(request)
    finally:
        await eng.aclose()


# Six distinct products' limit pages: each shares only the generic word "number" with a
# non-research objective (the shape of e850-nonr-015, but a different corpus and wording).
_LIMIT_NAMES = ("Ardavel", "Brosmund", "Cyrrane", "Dovelith", "Erquon", "Faltrine")


def _irrelevant(root: Path) -> Path:
    return _corpus(
        root,
        [
            (
                f"https://docs.{n.lower()}.example/limits",
                f"{n} limits",
                f"Maximum number of open sessions for {n}.",
                [
                    f"This reference page lists the service limits that apply to every {n} workspace.",
                    f"- Maximum number of open sessions: {1200 + 37 * i} sessions per workspace",
                    f"Limits are reviewed each quarter by the {n} platform team and announced in advance.",
                ],
            )
            for i, n in enumerate(_LIMIT_NAMES)
        ],
    )


_TIDAL = (
    "Orkney tidal energy",
    [
        "Tidal energy in the Orkney islands is harvested by turbines anchored in fast channels.",
        "Orkney tidal test sites have hosted several generations of tidal energy turbines.",
        "Tidal energy output in Orkney follows the predictable cycle of spring and neap tides.",
    ],
)


def _exploratory(root: Path, n: int = 6) -> Path:
    hosts = ("energyreview", "marinetech", "islandpower", "gridnotes", "oceanlab", "renewablesweekly")
    return _corpus(
        root,
        [
            (
                f"https://{hosts[i]}.example/orkney-tidal",
                f"{_TIDAL[0]} ({hosts[i]})",
                "Tidal energy projects in the Orkney islands.",
                [f"{p} Report {i + 1} describes this in detail." for p in _TIDAL[1]],
            )
            for i in range(n)
        ],
    )


def _bridge(root: Path, spans: tuple[str, ...]) -> Path:
    return _corpus(
        root,
        [
            (
                f"https://site{i}.example/velmora-bridge",
                f"Velmora bridge facts {i}",
                "Facts about the Velmora bridge.",
                [
                    "The Velmora bridge crosses the Tarrow river south of the old town centre.",
                    (
                        f"The Velmora bridge has a span length of {s}."
                        if s
                        else "The Velmora bridge is painted green."
                    ),
                    "Pedestrians and cyclists share a separated lane on the downstream side of the deck.",
                ],
            )
            for i, s in enumerate(spans)
        ],
    )


# --- 1. the calibration defect itself ---------------------------------------------------------


@pytest.fixture(scope="module")
def e850() -> Iterator[Any]:
    sys.path.insert(0, str(REPO / "benchmarks"))
    try:
        import eval_850 as mod
    finally:
        sys.path.remove(str(REPO / "benchmarks"))
    yield mod


async def test_calibration_case_e850_nonr_015_is_not_complete(e850: Any, tmp_path: Path) -> None:
    """End to end on the calibration case itself (never a validation case)."""
    (case,) = [c for c in e850.load_cases() if c["id"] == "e850-nonr-015"]
    assert case["partition"] == "calibration"
    e850.check([case], tmp_path)
    p = await _run(tmp_path / case["shard"], case["request"])
    assert p.status is not ResearchStatus.COMPLETE
    assert p.status is ResearchStatus.PARTIAL
    assert any(NOTE in lim for lim in p.limitations)
    assert p.evidence and p.sources  # nothing is withheld; only the claim of sufficiency changes
    m = e850._metrics(case, p, {}, 0.0)
    assert not m["incorrect_complete"] and m["appropriate_abstention"]
    ok, _ = e850.grade(case, m, {})
    assert ok


# --- 2. non-research objective, many irrelevant sources ---------------------------------------


async def test_non_research_objective_with_many_irrelevant_sources(tmp_path: Path) -> None:
    p = await _run(_irrelevant(tmp_path), {"objective": "Pick a lucky number for me today"})
    assert len({e.source_id for e in p.evidence}) >= 4  # the old source-count rule was met
    assert p.status is ResearchStatus.PARTIAL
    assert any(NOTE in lim for lim in p.limitations)


# --- 3. objectives without determinable required facts ---------------------------------------


@pytest.mark.parametrize(
    ("objective", "text", "context", "expected"),
    [
        (
            "Pick a random number between one and ten",
            "- Maximum number of concurrent connections: 35,130",
            "Corueph limits docs.corueph.example",
            False,
        ),
        ("Overview of async runtimes in Rust", "Rust has several async runtimes, such as Tokio.", "", True),
        ("Overview of async runtimes in Rust", "Python has asyncio.", "", False),
        # title and host count, as they do for required facts (REG-031)
        (
            "Velmora bridge history",
            "It opened in 1932 after a decade of planning.",
            "Velmora bridge history site.example",
            True,
        ),
        # an objective without any index term cannot be addressed: count alone remains
        ("What is it?", "It is a thing.", "", False),
        ("", "anything", "", False),
    ],
)
def test_addresses_objective(objective: str, text: str, context: str, expected: bool) -> None:
    assert addresses_objective(objective, text, context) is expected


def test_half_of_the_terms_is_the_bar() -> None:
    objective = "alpha beta gamma delta"
    assert addresses_objective(objective, "alpha beta")
    assert not addresses_objective(objective, "alpha")


# --- 4. legitimate exploratory research -------------------------------------------------------


async def test_exploratory_research_with_relevant_sources_stays_complete(tmp_path: Path) -> None:
    p = await _run(_exploratory(tmp_path), {"objective": "Overview of tidal energy in the Orkney islands"})
    assert p.status is ResearchStatus.COMPLETE
    assert not any(NOTE in lim for lim in p.limitations)


async def test_exploratory_research_with_some_relevant_sources_keeps_its_evidence(tmp_path: Path) -> None:
    """Relevant evidence below the source target: qualified, never discarded."""
    root = _exploratory(tmp_path / "a", n=2)
    extra = _irrelevant(tmp_path / "b")
    index = json.loads((root / "index.json").read_text())
    for d in json.loads((extra / "index.json").read_text())["documents"]:
        name = "x" + d["file"]
        (root / name).write_text((extra / d["file"]).read_text())
        index["documents"].append({**d, "file": name, "snippet": d["snippet"] + " Tidal energy islands."})
    (root / "index.json").write_text(json.dumps(index))
    p = await _run(root, {"objective": "Overview of tidal energy in the Orkney islands"})
    assert p.status is ResearchStatus.PARTIAL
    text = " ".join(e.passage for e in p.evidence)
    assert "Orkney" in text  # the useful evidence is still delivered


# --- 5-7. explicit factual research (criterion unchanged) -------------------------------------

_BRIDGE_REQ = {
    "objective": "What is the span length of the Velmora bridge?",
    "required_facts": ["Velmora bridge span length"],
}


async def test_factual_research_with_sufficient_evidence_is_complete(tmp_path: Path) -> None:
    p = await _run(_bridge(tmp_path, ("412 metres", "412 metres")), _BRIDGE_REQ)
    assert p.status is ResearchStatus.COMPLETE
    assert p.coverage.unresolved_facts == []
    assert not any(NOTE in lim for lim in p.limitations)


async def test_factual_research_with_insufficient_evidence_is_partial(tmp_path: Path) -> None:
    p = await _run(_bridge(tmp_path, ("", "")), _BRIDGE_REQ)
    assert p.status is not ResearchStatus.COMPLETE
    assert p.coverage.unresolved_facts == ["Velmora bridge span length"]


async def test_contradictory_evidence_is_preserved(tmp_path: Path) -> None:
    p = await _run(_bridge(tmp_path, ("412 metres", "430 metres")), _BRIDGE_REQ)
    text = " ".join(e.passage for e in p.evidence)
    assert "412 metres" in text and "430 metres" in text  # neither value is resolved away


# --- 8. canonical and compact compatibility ---------------------------------------------------


async def test_canonical_and_compact_carry_the_same_qualified_status(tmp_path: Path) -> None:
    p = await _run(_irrelevant(tmp_path), {"objective": "Pick a lucky number for me today"})
    full = render(p, "full")
    compact = render(p, "compact")
    assert compact.fallback_reason is None
    assert full.data["status"] == "PARTIAL"
    assert json.dumps(compact.data).count("PARTIAL") >= 1
    assert any(NOTE in lim for lim in full.data["limitations"])
    assert NOTE in compact.text
    EvidencePacket.model_validate_json(
        p.to_canonical_json() if hasattr(p, "to_canonical_json") else p.model_dump_json()
    )


# --- 9. budget-exhausted and partial-result behaviour -----------------------------------------


async def test_fetch_budget_limits_sources_without_claiming_completion(tmp_path: Path) -> None:
    p = await _run(
        _irrelevant(tmp_path), {"objective": "Pick a lucky number for me today"}, _settings(page_fetches=1)
    )
    assert p.status is not ResearchStatus.COMPLETE


async def test_fact_request_under_exhausted_budget_is_unchanged(tmp_path: Path) -> None:
    p = await _run(_bridge(tmp_path, ("", "")), _BRIDGE_REQ, _settings(page_fetches=1))
    assert p.status in (ResearchStatus.PARTIAL, ResearchStatus.BUDGET_EXHAUSTED)
    assert p.evidence  # partial results are still returned
