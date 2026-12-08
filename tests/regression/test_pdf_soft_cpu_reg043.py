"""REG-043: a long PDF over its CPU allowance was killed and yielded nothing (corrective §8).

``realworld_v1`` q27: the 58-page EIA report needs about 5.7 s of extraction CPU against the 2 s
per-document allowance. The worker was killed, the page skipped, and a number from another
document satisfied the fact (REG-041). The worker now stops reading pages at 75 % of its allowance
and returns those pages as a truncated document; the hard limit still kills at 100 %.
"""

from __future__ import annotations

import time

import pytest

from dre.evidence import documents
from dre.evidence.documents import extract_pdf_sync
from dre.isolation.limits import capabilities
from dre.isolation.pool import WorkerPool
from tests.pdfgen import build_pdf

PAGES = [[f"Page {i} of the outlook: Brent crude oil averages ${60 + i} per barrel."] for i in range(40)]
LIMITS = {"max_pages": 200, "max_chars": 2_000_000, "max_stream_bytes": 50_000_000}


def test_soft_cpu_budget_returns_the_pages_read(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter(range(0, 10_000))  # each page costs one "second" of CPU on this fake clock
    monkeypatch.setattr(documents.time, "process_time", lambda: float(next(clock)))
    out = extract_pdf_sync(build_pdf(PAGES), cpu_budget_s=5.0, **LIMITS)
    assert out["stopped_cpu"] and out["truncated"]
    assert 0 < out["pages_read"] < len(PAGES) and out["page_count"] == len(PAGES)
    assert [n for n, _ in out["pages"]] == list(range(1, out["pages_read"] + 1))


def test_without_a_budget_every_page_is_read() -> None:
    out = extract_pdf_sync(build_pdf(PAGES), **LIMITS)
    assert not out["stopped_cpu"] and not out["truncated"]
    assert out["pages_read"] == len(PAGES)


@pytest.mark.anyio
@pytest.mark.skipif(not capabilities().hard_cpu, reason="needs a hard CPU limit")
async def test_worker_returns_partial_pdf_instead_of_cpu_kill(monkeypatch: pytest.MonkeyPatch) -> None:
    """End to end in a worker: a tiny allowance yields a truncated result, not ``cpu_limit``."""
    import base64

    from dre.evidence.extraction import _validate_parts

    pool = WorkerPool(size=1, memory_mb=768)
    big = build_pdf(
        [[f"Line {j} on page {i} with some numbers {i * j}." for j in range(40)] for i in range(600)]
    )
    try:
        t0 = time.perf_counter()
        res, _ = await pool.run(
            "pdf",
            {"data": base64.b64encode(big).decode("ascii"), **LIMITS},
            cpu_s=0.3,
            wall_s=30,
            queue_s=10,
            validate=_validate_parts,
        )
        assert time.perf_counter() - t0 < 10
        assert res["stopped_cpu"] and res["truncated"]
        assert 0 < res["parts_read"] < res["parts_total"] == 600
    finally:
        await pool.aclose()
