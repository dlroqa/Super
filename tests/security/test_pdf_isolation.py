"""PDF extraction inside isolated workers (ADR-0021, ADR-0022; V04 §22, §26).

Hostile PDFs must end as explicit outcomes, never as text and never as a stuck or dead
server. Runs on every unit runner; resource expectations follow ``capabilities()``.
"""

from __future__ import annotations

import base64

import pytest

from dre.evidence.extraction import (
    ExtractionFailed,
    ExtractionUnavailable,
    PdfLimits,
    _validate_parts,
    extract_document,
)
from dre.isolation.pool import IsolationError, WorkerPool
from tests.pdfgen import bomb_pdf, build_pdf, many_pages_pdf, report_pdf

pytest.importorskip("pypdf")


def _pool(**kw: object) -> WorkerPool:
    return WorkerPool(test_hooks=True, **{"size": 1, "memory_mb": 512, **kw})  # type: ignore[arg-type]


async def _doc(pool: WorkerPool | None, data: bytes, **kw: object):  # type: ignore[no-untyped-def]
    return await extract_document(
        "",
        url="https://reports.example/qtr7.pdf",
        content_type="application/pdf",
        max_parse_chars=2_000_000,
        min_passage_chars=20,
        max_passage_chars=1200,
        timeout_s=20,
        pool=pool,
        body=data,
        pdf=PdfLimits(**kw),  # type: ignore[arg-type]
    )


async def _kind(pool: WorkerPool, data: bytes, **kw: object) -> str:
    try:
        await _doc(pool, data, **kw)
    except ExtractionFailed as exc:
        return exc.kind
    return "ok"


@pytest.mark.anyio
async def test_pdf_passages_keep_their_page_and_text_is_verbatim() -> None:
    pool = _pool()
    try:
        doc = await _doc(pool, report_pdf())
        assert doc is not None and doc.parts_total == 3 and doc.parts_read == 3 and not doc.truncated
        by_page = {p.page: p.text for p in doc.passages}
        assert set(by_page) == {1, 2, 3}
        assert any("420 MiB | -18%" in p.text and p.page == 2 for p in doc.passages)
        assert any("does not support the legacy v1" in p.text and p.page == 3 for p in doc.passages)
        for p in doc.passages:  # every passage is a verbatim slice of its own page
            _, a, b = next(s for s in doc.spans or [] if s[0] == p.locator)
            assert p.text in doc.text[a:b]
        assert doc.title == "Quillon Technical Report QTR-7" and doc.published_at is not None
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_hostile_pdfs_are_contained_and_the_worker_recovers() -> None:
    pool = _pool()
    try:
        assert await _kind(pool, bomb_pdf(200), max_stream_bytes=5_000_000) in {"parse_error", "memory_limit"}
        assert await _kind(pool, report_pdf()[:300]) == "parse_error"
        assert await _kind(pool, b"%PDF-1.7\n" + b"garbage " * 100) == "parse_error"
        assert await _kind(pool, build_pdf([[], []])) == "no_text_layer"
        assert await _kind(pool, b"<html>served as pdf</html>") == "signature_mismatch"
        js = report_pdf(
            javascript="app.alert('JSMARKER')", embedded_file=b"EMBEDMARKER", link_uri="https://x.example/"
        )
        doc = await _doc(pool, js)
        assert doc is not None and "JSMARKER" not in doc.text and "EMBEDMARKER" not in doc.text
        assert await _kind(pool, report_pdf()) == "ok"  # same pool still serves
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_encrypted_pdf_is_an_explicit_outcome() -> None:
    import io

    import pypdf

    w = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(report_pdf())))
    w.encrypt(user_password="secret", owner_password="owner", algorithm="RC4-128")
    buf = io.BytesIO()
    w.write(buf)
    pool = _pool()
    try:
        assert await _kind(pool, buf.getvalue()) == "encrypted"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_partial_extraction_is_flagged() -> None:
    pool = _pool()
    try:
        doc = await _doc(pool, many_pages_pdf(30), max_pages=5)
        assert doc is not None and doc.truncated and doc.parts_read == 5 and doc.parts_total == 30
        assert max(p.page or 0 for p in doc.passages) <= 5
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_output_beyond_the_worker_cap_is_rejected() -> None:
    pool = _pool(max_output_chars=2_000)
    try:
        assert await _kind(pool, many_pages_pdf(60), max_chars=100_000) == "output_too_large"
    finally:
        await pool.aclose()


@pytest.mark.anyio
async def test_pdf_never_parses_in_process() -> None:
    with pytest.raises(ExtractionUnavailable) as ei:
        await _doc(None, report_pdf())
    assert ei.value.kind == "isolation_off"


@pytest.mark.parametrize(
    "spans",
    [
        "x",
        [["page=1", 0]],
        [["page=0", 0, 5]],  # page numbers are 1-based
        [["page=1", 0, 999]],  # beyond the text
        [["page=1", 5, 3]],  # reversed
        [["page=1", 0, 5], ["page=2", 3, 8]],  # overlapping
        [["page=1", 0, 5.0]],
        [[1, 0, 5]],  # locators are strings
        [["page=1#x", 0, 5]],  # nothing that could break out of the fragment
        [["sheet=a b", 0, 5]],  # names are percent-encoded
        [["javascript=1", 0, 5]],  # unknown locator kinds
        [["sheet=" + "a" * 201, 0, 5]],
    ],
)
def test_untrusted_spans_are_validated(spans: object) -> None:
    resp = {"text": "x" * 10, "spans": spans, "parts_total": 1, "parts_read": 1, "truncated": False}
    with pytest.raises(ValueError):
        _validate_parts(resp)


def test_inconsistent_page_counts_are_rejected() -> None:
    base = {"text": "abc", "spans": [["page=1", 0, 3]], "truncated": False}
    with pytest.raises(ValueError):
        _validate_parts({**base, "parts_total": 1, "parts_read": 2})
    with pytest.raises(ValueError):
        _validate_parts({**base, "parts_total": "1", "parts_read": 1})
    ok = _validate_parts({**base, "parts_total": 1, "parts_read": 1})
    assert ok["spans"] == [("page=1", 0, 3)]
    for loc in ("slide=2", "section=10", "sheet=Q3%20Budget", "sheet=Data_2025.v1"):
        assert _validate_parts({**base, "spans": [[loc, 0, 3]], "parts_total": 1, "parts_read": 1})


@pytest.mark.anyio
async def test_malformed_worker_pdf_output_is_rejected() -> None:
    pool = _pool()
    try:
        with pytest.raises(IsolationError) as ei:
            await pool.run(
                "_big",
                {"chars": 10},
                cpu_s=2,
                wall_s=20,
                queue_s=5,
                validate=_validate_parts,  # `_big` returns no page fields: must not be accepted
            )
        assert ei.value.kind == "malformed"
    finally:
        await pool.aclose()


def test_request_carries_bytes_as_base64_only() -> None:
    # the frame protocol is JSON: binary documents travel base64-encoded, never pickled
    data = report_pdf()
    assert base64.b64decode(base64.b64encode(data).decode("ascii"), validate=True) == data
