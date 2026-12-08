"""REG-037: a worker that cannot start (no writable temp directory, spawn failure) failed the whole
request with an unhandled ExceptionGroup.

Found by CI on the default-isolation proposal (PR #34): ``docker run --read-only`` without a
tmpfs leaves no usable temporary directory, ``tempfile.mkdtemp`` raised ``FileNotFoundError``
inside the pool, and the request returned an error instead of a packet. It is now an
``IsolationError("start_failed")``: the page is skipped with a disclosure, as for any other
unavailable isolated extraction.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable

import pytest

from dre.config.settings import Settings
from dre.isolation import pool as pool_mod
from dre.isolation.pool import IsolationError, WorkerPool
from dre.orchestration.engine import ResearchEngine

pytestmark = pytest.mark.anyio


def _no_tmp(*a: object, **k: object) -> str:
    raise FileNotFoundError("No usable temporary directory found")


async def test_pool_reports_start_failed_without_a_temp_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pool_mod.tempfile, "mkdtemp", _no_tmp)
    pool = WorkerPool(size=1)
    try:
        with pytest.raises(IsolationError) as ei:
            await pool.run(
                "html",
                {"html": "<p>x</p>", "url": "https://x.example/", "max_tree_size": 10},
                cpu_s=1.0,
                wall_s=5.0,
                queue_s=5.0,
            )
        assert ei.value.kind in {"start_failed", "restart_limit"}
        assert pool.stats["start_failed"] >= 1
    finally:
        await pool.aclose()


async def test_process_mode_request_survives_unstartable_workers(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pool_mod.tempfile, "mkdtemp", _no_tmp)
    d = settings.defaults
    s = settings.model_copy(
        update={
            "defaults": d.model_copy(update={"isolation": d.isolation.model_copy(update={"mode": "process"})})
        }
    )
    e = make_engine(settings=s, persistent=False)
    try:
        p = await e.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"})
    finally:
        await e.aclose()
    assert p.status.value != "FAILED"
    assert any("Isolated extraction unavailable" in lim for lim in p.limitations)
    assert tempfile.gettempdir()  # the real temp dir is untouched by the monkeypatch scope
