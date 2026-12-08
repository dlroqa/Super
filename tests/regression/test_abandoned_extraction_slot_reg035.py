"""REG-035: an abandoned (timed-out) extraction thread kept running but gave its slot back.

Found during V05-RC §11 (default-mode resource control). ``anyio.to_thread.run_sync(...,
abandon_on_cancel=True, limiter=...)`` releases the limiter token when the waiting task is
cancelled, while the thread goes on parsing. So with ``isolation.mode: off`` every pathological
page that hit ``extraction_timeout_s`` left a CPU-bound thread running outside
``max_concurrent_extractions``, and repeated pages stacked threads without bound. ADR-0017 had
stated the opposite ("an abandoned extraction keeps its slot until it really finishes").
"""

from __future__ import annotations

import threading
import time
from typing import Any

import anyio
import pytest

from dre.evidence import extraction
from dre.evidence.extraction import ExtractionTimeout, extract_document

pytestmark = pytest.mark.anyio


def _kw(limiter: anyio.CapacityLimiter, timeout_s: float) -> dict[str, Any]:
    return {
        "url": "https://example.org/x",
        "content_type": "text/html",
        "max_parse_chars": 1000,
        "min_passage_chars": 1,
        "max_passage_chars": 100,
        "timeout_s": timeout_s,
        "limiter": limiter,
    }


async def test_abandoned_extraction_keeps_its_slot_until_the_thread_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()
    running = 0
    peak = 0
    lock = threading.Lock()

    def stuck(html: str, url: str, n: int) -> Any:
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        release.wait(10)
        with lock:
            running -= 1
        return ("some text here", "t", None, None)

    monkeypatch.setattr(extraction, "_extract_sync_meta", stuck)
    limiter = anyio.CapacityLimiter(1)
    with pytest.raises(ExtractionTimeout):
        await extract_document("<p>x</p>", **_kw(limiter, 0.1))
    # the request stopped waiting, but the thread still runs and still holds the only slot
    assert limiter.borrowed_tokens == 1
    # further pathological pages wait for that slot instead of starting more threads
    for _ in range(3):
        with pytest.raises(ExtractionTimeout):
            await extract_document("<p>x</p>", **_kw(limiter, 0.1))
    assert peak == 1
    release.set()
    with anyio.fail_after(5):
        while limiter.borrowed_tokens:
            await anyio.sleep(0.01)
    # the slot is free again and normal extraction works
    doc = await extract_document("<p>x</p>", **_kw(limiter, 5))
    assert doc is not None
    assert peak == 1


async def test_slot_released_when_the_thread_never_started(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cancelled after the slot was granted but before the thread ran: no leak, nothing runs."""
    calls = 0

    def count(html: str, url: str, n: int) -> Any:
        nonlocal calls
        calls += 1
        return ("some text here", "t", None, None)

    monkeypatch.setattr(extraction, "_extract_sync_meta", count)
    limiter = anyio.CapacityLimiter(1)
    for _ in range(20):
        with anyio.move_on_after(0):  # cancelled at the first checkpoint
            await extract_document("<p>x</p>", **_kw(limiter, 5))
    time.sleep(0.05)
    with anyio.fail_after(5):
        while limiter.borrowed_tokens:
            await anyio.sleep(0.01)
    assert limiter.borrowed_tokens == 0
    assert calls <= 20


async def test_normal_extractions_release_their_slot() -> None:
    limiter = anyio.CapacityLimiter(2)
    for i in range(6):
        doc = await extract_document(
            f"<html><body><p>Paragraph number {i} with enough text.</p></body></html>", **_kw(limiter, 5)
        )
        assert doc is not None
    with anyio.fail_after(5):
        while limiter.borrowed_tokens:
            await anyio.sleep(0.01)
