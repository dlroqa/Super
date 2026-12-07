"""DOCX, XLSX and PPTX inside isolated workers (ADR-0021, ADR-0023; V04 §23, §26)."""

from __future__ import annotations

import pytest

from dre.evidence.extraction import ExtractionFailed, PdfLimits, extract_document
from dre.isolation.pool import WorkerPool
from tests.officegen import billion_laughs_docx, docx, pptx, raw_zip, xlsx, zip_bomb_docx

CT = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


async def _doc(pool: WorkerPool, kind: str, data: bytes, **office: int):  # type: ignore[no-untyped-def]
    return await extract_document(
        "",
        url=f"https://office.example/file.{kind}",
        content_type=CT[kind],
        max_parse_chars=2_000_000,
        min_passage_chars=10,
        max_passage_chars=1200,
        timeout_s=20,
        pool=pool,
        body=data,
        pdf=PdfLimits(office=office),
    )


async def _kind(pool: WorkerPool, kind: str, data: bytes) -> str:
    try:
        await _doc(pool, kind, data)
    except ExtractionFailed as exc:
        return exc.kind
    return "ok"


@pytest.mark.anyio
async def test_office_parts_keep_their_locators() -> None:
    pool = WorkerPool(size=1, memory_mb=512)
    try:
        d = await _doc(pool, "docx", docx([("h1", "Memory"), ("p", "Release 4.2 cut peak memory by 18%.")]))
        assert d is not None and {p.locator for p in d.passages} == {"section=1"}
        x = await _doc(
            pool, "xlsx", xlsx([("Q3 Budget", [["Item", "Cost"], ["Total", ("=", "SUM(B1:B2)", 1500)]])])
        )
        assert x is not None and all(p.locator == "sheet=Q3%20Budget" for p in x.passages)
        assert any("cached result of =SUM(B1:B2); not recalculated" in p.text for p in x.passages)
        s = await _doc(
            pool, "pptx", pptx([["Roadmap", "Release 4.3 is planned."], ["Risks", "No v1 support at all."]])
        )
        assert s is not None and [p.locator for p in s.passages] == ["slide=1", "slide=2"]
        for doc in (d, x, s):  # each passage is a verbatim slice of its part
            for p in doc.passages:
                _, a, b = next(sp for sp in doc.spans or [] if sp[0] == p.locator)
                assert p.text in doc.text[a:b]
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_hostile_office_files_are_contained_and_the_worker_recovers() -> None:
    pool = WorkerPool(size=1, memory_mb=512)
    try:
        assert await _kind(pool, "docx", zip_bomb_docx(200)) == "archive_limits"
        assert await _kind(pool, "docx", billion_laughs_docx()) == "unsafe_xml"
        assert (
            await _kind(pool, "docx", raw_zip([("[Content_Types].xml", b"<x/>"), ("../x", b"x")]))
            == "unsafe_path"
        )
        assert await _kind(pool, "xlsx", docx([("p", "a docx served as xlsx")])) == "signature_mismatch"
        assert await _kind(pool, "pptx", b"PK\x03\x04broken") == "malformed_container"
        assert await _kind(pool, "docx", docx([("p", "Still serving after hostile input.")])) == "ok"
    finally:
        await pool.aclose()
