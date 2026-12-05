"""DRE-MCP: a deterministic, provider-neutral web research coprocessor.

Native async SDK::

    from dre import ResearchRequest, create_engine

    async with create_engine(backend="searxng") as engine:
        packet = await engine.research(ResearchRequest(objective="..."))
"""

from __future__ import annotations

from typing import Any

from dre.contracts.models import EvidencePacket, ResearchRequest, ResearchStatus
from dre.orchestration.engine import ResearchEngine
from dre.orchestration.factory import create_engine

__version__ = "0.1.0.dev0"


async def research(objective: str, **kwargs: Any) -> EvidencePacket:
    """One-shot convenience wrapper. Engine options: ``backend``, ``fixture_dir``, ``cache_path``."""
    engine_opts = {k: kwargs.pop(k) for k in ("backend", "fixture_dir", "cache_path") if k in kwargs}
    async with create_engine(**engine_opts) as engine:
        return await engine.research(ResearchRequest(objective=objective, **kwargs))


__all__ = [
    "EvidencePacket",
    "ResearchEngine",
    "ResearchRequest",
    "ResearchStatus",
    "__version__",
    "create_engine",
    "research",
]
