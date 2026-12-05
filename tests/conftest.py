from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest

from dre.cache.store import Cache
from dre.config.settings import Settings, load_settings
from dre.contracts.models import EvidencePacket
from dre.orchestration.engine import ResearchEngine
from dre.orchestration.factory import create_engine

REPO = Path(__file__).resolve().parents[1]
CORPUS = REPO / "tests" / "fixtures" / "corpus"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    return load_settings(REPO / "config")


@pytest.fixture
def make_engine(tmp_path: Path, settings: Settings) -> Callable[..., ResearchEngine]:
    def factory(*, cache: Cache | None = None, persistent: bool = True, **kw: Any) -> ResearchEngine:
        if cache is None:
            cache = Cache(sqlite_path=(tmp_path / "c.sqlite3") if persistent else None, l1_max_entries=256)
        return create_engine(
            kw.pop("settings", settings), backend="fixture", fixture_dir=CORPUS, cache=cache, **kw
        )

    return factory


@pytest.fixture
async def engine(make_engine: Callable[..., ResearchEngine]) -> AsyncIterator[ResearchEngine]:
    e = make_engine()
    yield e
    await e.aclose()


RELEASE_REQ = {
    "objective": "When was Quillon 4.2 released and how much did it reduce memory use?",
    "required_facts": ["Quillon 4.2 release date", "memory reduction"],
}


def comparable(p: EvidencePacket) -> dict[str, Any]:
    """Packet minus per-run values (request id, timestamps, timing)."""
    d = p.model_dump(mode="json")
    d.pop("request_id")
    d.pop("retrieved_at")
    d["metrics"].pop("elapsed_ms")
    for s in d["sources"]:
        s.pop("retrieved_at")
    return d
