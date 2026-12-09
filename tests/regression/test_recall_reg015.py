"""REG-015: "Who created the Model Context Protocol?" lost its answer (live run 47566421027).

The answering sentence used only the initialism ("MCP was created at Anthropic by ...") while
tutorial passages repeated the full phrase and "creating"/"created" in unrelated senses, so
BM25 ranked them above it; with no required facts the packet was still reported COMPLETE.
Reproduced offline with a fictional analog corpus (tests/fixtures/corpus_reg015).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import dre.orchestration.engine as engine_mod
from dre.config.settings import load_settings
from dre.contracts.models import ResearchStatus
from dre.orchestration.factory import create_engine
from dre.ranking.relevance import alias_terms, is_creator_question, phrase_acronyms, states_creator
from tests.conftest import CORPUS, REPO

CORPUS_015 = REPO / "tests/fixtures/corpus_reg015"
OBJ = "Who created the Lattice Sync Protocol?"


async def research(corpus: Path, objective: str, budget: int) -> Any:
    s = load_settings(REPO / "config", cache__enabled=False)
    async with create_engine(s, backend="fixture", fixture_dir=corpus) as e:
        return await e.research({"objective": objective, "mode": "quick", "max_evidence_tokens": budget})


@pytest.mark.anyio
@pytest.mark.parametrize("budget", [800, 1000])
async def test_reg015_creator_sentence_selected(budget: int) -> None:
    p = await research(CORPUS_015, OBJ, budget)
    assert any("Northwind Labs" in e.passage for e in p.evidence)
    assert p.status is ResearchStatus.COMPLETE


@pytest.mark.anyio
async def test_reg015_defect_reproduces_without_the_signals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine_mod, "alias_terms", lambda o, t: [])
    # passage scoring moved to dre.evidence.stages (ADR-0034); the signals are disabled where used
    from dre.evidence import stages as stages_mod

    for mod in (engine_mod, stages_mod):
        monkeypatch.setattr(mod, "states_creator", lambda p, o: False, raising=False)
        monkeypatch.setattr(mod, "is_creator_question", lambda o: False, raising=False)
    p = await research(CORPUS_015, OBJ, 1000)
    assert not any("Northwind" in e.passage for e in p.evidence)
    assert p.status is ResearchStatus.COMPLETE  # the old, wrong verdict


@pytest.mark.anyio
async def test_reg015_missing_creator_is_not_complete() -> None:
    """The main corpus never says who made Quillon: say so instead of COMPLETE."""
    p = await research(CORPUS, "Who created Quillon?", 1000)
    assert p.status is not ResearchStatus.COMPLETE
    assert any("states who created" in x for x in p.limitations)


def test_relevance_helpers_are_generic() -> None:
    assert is_creator_question("Who created the Model Context Protocol?")
    assert is_creator_question("Which company developed Kubernetes?")
    assert not is_creator_question("When was Quillon 4.2 released?")
    assert not is_creator_question("Who uses Quillon?")
    assert phrase_acronyms("Who created the Model Context Protocol?") == {"MCP"}
    assert phrase_acronyms("Compare Quillon 4.2 and Brindle 2.0") == set()
    # alias only when a page really uses it as an upper-case word
    assert alias_terms("Who created the Lattice Sync Protocol?", ["the lsp module"]) == []
    assert alias_terms("Who created the Lattice Sync Protocol?", ["LSP was created"]) == ["lsp"]
    assert alias_terms("What is SSRF?", ["Server-Side Request Forgery (SSRF) lets"]) == [
        "server-side",
        "request",
        "forgery",
    ]
    o = "Who created the Lattice Sync Protocol?"
    assert states_creator("LSP was created at Northwind Labs by Ada Ferreira.", o)
    assert states_creator("Northwind Labs introduced the Lattice Sync Protocol in 2025.", o)
    assert not states_creator("After creating the project, add the SDK.", o)
    assert not states_creator("The Lattice Sync Protocol was created to solve complexity.", o)
    assert not states_creator("Today, we are introducing three components.", o)
    assert not states_creator("The Lattice Sync Protocol introduced replicas.", o)
