"""Engine with opt-in Office extraction (ADR-0023; V04 §23, §25, §28).

Each cited part of a DOCX, XLSX or PPTX is its own source with a locator fragment
(``#section=N``, ``#sheet=Name``, ``#slide=N``), in both the canonical and the compact packet,
and the locators survive the cache.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dre.cache.store import Cache
from dre.config.settings import load_settings
from dre.contracts.compact import to_compact, verify_projection
from dre.orchestration.factory import create_engine
from tests.officegen import docx, pptx, xlsx

CT = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
OBJ = "What was the Torvane cluster hardware budget total in Q3 2025, and when is Torvane 2.0 planned?"


def _corpus(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    files = {
        "budget.xlsx": xlsx(
            [
                ("Summary", [["Torvane programme budget overview for 2025."]]),
                (
                    "Q3 2025",
                    [
                        ["Torvane cluster hardware item", "Cost EUR"],
                        ["Torvane servers", 1200],
                        ["Torvane switches", 300],
                        ["Torvane hardware budget total Q3 2025", ("=", "SUM(B2:B3)", 1500)],
                    ],
                ),
            ],
            title="Torvane budget 2025",
        ),
        "plan.pptx": pptx(
            [
                ["Torvane roadmap", "Torvane 1.4 shipped in May 2025."],
                ["Torvane 2.0", "Torvane 2.0 is planned for March 2026, subject to the hardware budget."],
            ],
            title="Torvane roadmap",
        ),
        "memo.docx": docx(
            [
                ("title", "Torvane programme memo"),
                ("p", "The Torvane programme covers cluster hardware and software releases."),
                ("h1", "Budget"),
                ("p", "The Torvane hardware budget total for Q3 2025 was approved without changes."),
            ],
            title="Torvane programme memo",
        ),
    }
    docs: list[dict[str, Any]] = []
    for name, data in files.items():
        (root / name).write_bytes(data)
        kind = name.rsplit(".", 1)[1]
        docs.append(
            {
                "url": f"https://torvane.example/files/{name}",
                "title": f"Torvane {kind} {name}",
                "file": name,
                "content_type": CT[kind],
                "snippet": "Torvane cluster hardware budget total Q3 2025 and Torvane 2.0 planned release.",
            }
        )
    (root / "index.json").write_text(
        json.dumps({"reference_time": "2025-12-01T00:00:00Z", "documents": docs}), encoding="utf-8"
    )
    return root


def _engine(corpus: Path, formats: list[str], cache: Cache | None = None):  # type: ignore[no-untyped-def]
    s = load_settings(
        providers__default="fixture",
        cache__enabled=cache is not None,
        defaults__isolation={"mode": "process"},
        security__documents={"formats": formats},
    )
    return create_engine(s, backend="fixture", fixture_dir=corpus, cache=cache)


@pytest.mark.anyio
async def test_office_evidence_cites_sheet_slide_and_section(tmp_path: Path) -> None:
    async with _engine(_corpus(tmp_path / "c"), ["docx", "xlsx", "pptx"]) as eng:
        p = await eng.research({"objective": OBJ, "mode": "deep"})
    src = {s.id: s.url for s in p.sources}
    cited = {src[e.source_id] for e in p.evidence if not e.snippet_only}
    assert "https://torvane.example/files/budget.xlsx#sheet=Q3%202025" in cited, cited
    assert "https://torvane.example/files/plan.pptx#slide=2" in cited, cited
    assert any(u.startswith("https://torvane.example/files/memo.docx#section=") for u in cited), cited
    total = next(e for e in p.evidence if "1500" in e.passage and not e.snippet_only)
    assert "cached result of =SUM(B2:B3); not recalculated" in total.passage
    compact = to_compact(p)
    assert not verify_projection(p, compact)
    assert any(cs.url.endswith("#sheet=Q3%202025") for cs in compact.sources.values())


@pytest.mark.anyio
async def test_office_locators_survive_the_cache(tmp_path: Path) -> None:
    cache = Cache(sqlite_path=tmp_path / "cache.sqlite3", l1_max_entries=64)
    async with _engine(_corpus(tmp_path / "c"), ["xlsx", "pptx", "docx"], cache) as eng:
        cold = await eng.research({"objective": OBJ, "mode": "deep"})
        warm = await eng.research({"objective": OBJ, "mode": "deep"})
    assert [s.url for s in warm.sources] == [s.url for s in cold.sources]
    assert any("#sheet=" in s.url for s in warm.sources)


@pytest.mark.anyio
async def test_each_office_format_is_a_separate_opt_in(tmp_path: Path) -> None:
    async with _engine(_corpus(tmp_path / "c"), ["pptx"]) as eng:
        diag: dict[str, int] = {}
        p = await eng.research({"objective": OBJ, "mode": "deep"}, diagnostics=diag)
    urls = [s.url for s in p.sources]
    assert any("#slide=" in u for u in urls)
    assert not any("#sheet=" in u or "#section=" in u for u in urls)
    assert diag.get("document_rejected_format_disabled", 0) >= 2


def test_office_requires_isolation() -> None:
    # explicit trusted-input compatibility mode: binary document parsing stays refused
    with pytest.raises(ValueError, match="isolation"):
        load_settings(security__documents={"formats": ["docx"]}, defaults__isolation={"mode": "off"})


def test_office_accepted_under_default_process_isolation() -> None:
    # ADR-0030: process is the default, so enabling the format needs no isolation change
    s = load_settings(security__documents={"formats": ["docx"]})
    assert s.defaults.isolation.mode == "process"
    assert "docx" in s.security.documents.formats
