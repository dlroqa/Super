"""REG-038: under process isolation, a spent request CPU budget did not stop queued extractions.

Found while making ``process`` the default (ADR-0030, corrective directive §3). The thread path
asks ``should_start`` once it holds an extraction slot, so pages queued behind a slow one are
skipped after the budget is spent. The process path asked *before* queueing for a worker: every
page of a batch passed the check together, and a request with a 100 ms budget was charged
1,239 ms with nothing skipped (the thread path: 767 ms, 4 skipped). ``WorkerPool.run`` now asks
``should_start`` after acquiring a worker slot; a refusal releases the slot and starts nothing.
"""

from __future__ import annotations

from typing import Any

import anyio
import anyio.lowlevel
import pytest

from dre.evidence.extraction import ExtractionSkipped, extract_document
from dre.isolation.pool import IsolationError, WorkerPool

pytestmark = pytest.mark.anyio

HTML = (
    "<html><body><article><p>"
    + "Quillon 4.2 was released on 3 June 2025. " * 6
    + "</p></article></body></html>"
)


async def test_refused_after_the_slot_is_held_and_the_slot_is_released() -> None:
    pool = WorkerPool(size=1, memory_mb=512)
    asked: list[int] = []

    def no() -> bool:
        asked.append(pool.stats["started"])
        return False

    try:
        with pytest.raises(IsolationError) as ei:
            await pool.run(
                "html",
                {"html": HTML, "url": "https://e.org/", "max_tree_size": 1000},
                cpu_s=2,
                wall_s=20,
                queue_s=5,
                should_start=no,
            )
        assert ei.value.kind == "not_started"
        assert asked == [0]  # asked once, and no worker was started for refused work
        assert pool.stats["not_started"] == 1
        # the slot was released: the single-slot pool still serves
        res, _ = await pool.run(
            "html",
            {"html": HTML, "url": "https://e.org/", "max_tree_size": 1000},
            cpu_s=2,
            wall_s=20,
            queue_s=5,
            should_start=lambda: True,
        )
        assert "Quillon 4.2" in res["text"]
    finally:
        await pool.aclose()


async def test_budget_spent_while_queued_stops_the_queued_document() -> None:
    """Two documents, one worker: the second queues while the first runs and spends the budget."""
    pool = WorkerPool(size=1, memory_mb=512)
    spent = anyio.Event()
    cpu: list[float] = []
    out: dict[str, Any] = {}

    async def one(name: str) -> None:
        try:
            await extract_document(
                HTML,
                url=f"https://e.org/{name}",
                content_type="text/html",
                max_parse_chars=100_000,
                min_passage_chars=10,
                max_passage_chars=400,
                timeout_s=20,
                cpu_ms=cpu,
                pool=pool,
                should_start=lambda: not spent.is_set(),
            )
            out[name] = "done"
            spent.set()  # the first completed document spends the whole budget
        except ExtractionSkipped:
            out[name] = "skipped"

    try:
        async with anyio.create_task_group() as tg:
            tg.start_soon(one, "a")
            await anyio.lowlevel.checkpoint()  # "a" takes the only slot; "b" queues behind it
            tg.start_soon(one, "b")
        assert sorted(out.values()) == ["done", "skipped"]
        assert pool.stats["not_started"] == 1 and pool.stats["ok"] == 1
    finally:
        await pool.aclose()
