"""REG-036: facts that ask *who* were resolved by passages that name nobody (V05-RC §14).

discovery_v1 c04 asks "Who first measured the Tessaract satellite orbit decay rate?" with the
required fact "first measurement of orbit decay". The primary page's first sentence, "We report the
first measurement of the orbit decay of the Tessaract satellite", matches that fact word for word;
the authors are in another sentence. In quick mode with discovery or hints (S2o, S3, S1+S3) the
packet was COMPLETE without the names: the 3 remaining incorrect COMPLETEs after REG-031.

Two separate causes, kept apart:

- The original c04 label is under-specified: its fact does not ask for a person, so a passage
  that states the first measurement does satisfy it. The case is preserved unchanged and
  documented (KNOWN_LIMITATIONS); it still counts as incorrect COMPLETE in the benchmark.
- Coverage had no notion of a person answer. A fact that asks who (who/whom/whose) or names an
  agent (author, creator, inventor, founder, discoverer) now needs a name in the passage: two
  consecutive capitalized words, not starting with a function word. The corrected case below
  adds only "who" to the original wording.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dre.cache.store import Cache
from dre.config.settings import Settings
from dre.evidence.coverage import fact_resolved_by
from dre.orchestration.factory import create_engine

REPO = Path(__file__).resolve().parents[2]
DISCOVERY = REPO / "benchmarks/datasets/discovery_v1/corpus"
CORRECTED = "who made the first measurement of orbit decay"


@pytest.mark.parametrize(
    "fact, passage, resolved",
    [
        (CORRECTED, "We report the first measurement of the orbit decay of the Tessaract satellite.", False),
        (
            CORRECTED,
            "We report the first measurement of the orbit decay. Authors: Imre Kovach and Lena Oduya.",
            True,
        ),
        (CORRECTED, "The first measurement of the orbit decay was made by a university team in 2019.", False),
        (CORRECTED, "Who made the first measurement of orbit decay? Many readers ask.", False),
        (
            "Kestrel creator",
            "The Kestrel programming language creator is sometimes said to be students.",
            False,
        ),
        ("Kestrel creator", "The Kestrel creator is Ines Varga, who designed it in 2011.", True),
        # the original c04 fact does not ask who: unchanged behaviour (label ambiguity, documented)
        ("first measurement of orbit decay", "We report the first measurement of the orbit decay.", True),
        # facts that do not ask who are unaffected
        ("HarborDB 3.2 release date", "HarborDB 3.2 was released on 14 March 2025.", True),
    ],
)
def test_agent_facts_need_a_name(fact: str, passage: str, resolved: bool) -> None:
    assert fact_resolved_by(fact, passage) is resolved


@pytest.mark.anyio
@pytest.mark.parametrize("discovery", [False, True])
async def test_corrected_c04_case_is_never_complete_without_the_authors(
    settings: Settings, discovery: bool
) -> None:
    s = settings.model_copy(
        update={"ranking": settings.ranking.model_copy(update={"authoritative_discovery": discovery})}
    )
    eng = create_engine(
        s,
        backend="fixture",
        fixture_dir=DISCOVERY,
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )
    try:
        for mode in ("quick", "standard"):
            p = await eng.research(
                {
                    "objective": "Who first measured the Tessaract satellite orbit decay rate?",
                    "required_facts": [CORRECTED],
                    "mode": mode,
                }
            )
            text = " ".join(e.passage for e in p.evidence)
            if p.status.value == "COMPLETE":
                assert "Kovach" in text, (mode, discovery, text[:300])
            else:
                assert CORRECTED in p.coverage.unresolved_facts
    finally:
        await eng.aclose()
