"""Format routing and the static PDF extractor (ADR-0022, V04 §22, §24, §26).

The extractor is exercised in-process here (it is pure Python); in the server it only ever runs
inside an isolated worker, which ``tests/security/test_pdf_isolation.py`` covers.
"""

from __future__ import annotations

import io
import time

import pytest

from dre.evidence.documents import DocumentRejected, extract_pdf_sync, route
from tests.pdfgen import bomb_pdf, build_pdf, many_pages_pdf, report_pdf

ON = frozenset({"pdf"})
OFF: frozenset[str] = frozenset()
ALL = frozenset({"pdf", "docx", "xlsx", "pptx"})


def _x(data: bytes, **kw: int) -> dict:
    lim = {"max_pages": 200, "max_chars": 1_000_000, "max_stream_bytes": 50_000_000, **kw}
    return extract_pdf_sync(data, **lim)


def _rejected(data: bytes, **kw: int) -> str:
    with pytest.raises(DocumentRejected) as ei:
        _x(data, **kw)
    return ei.value.kind


# ------------------------------------------------------------------ routing (V04 §24)
@pytest.mark.parametrize(
    ("ctype", "head", "enabled", "expected"),
    [
        ("text/html", b"<!doctype html><p>x", OFF, "html"),
        ("application/xhtml+xml", b"<?xml version='1.0'?><html>", OFF, "html"),
        ("text/plain; charset=utf-8", b"plain words", OFF, "text"),
        ("application/pdf", b"%PDF-1.7\n", ON, "pdf"),
        ("Application/PDF", b"\n\n%PDF-1.4", ON, "pdf"),  # header within the first 1024 bytes
        (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"PK\x03\x04",
            ALL,
            "docx",
        ),
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK\x03\x04", ALL, "xlsx"),
        (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            b"PK\x03\x04",
            ALL,
            "pptx",
        ),
    ],
)
def test_route_accepts_consistent_types(
    ctype: str, head: bytes, enabled: frozenset[str], expected: str
) -> None:
    assert route(ctype, head, enabled) == expected


@pytest.mark.parametrize(
    ("ctype", "head", "enabled", "kind"),
    [
        ("application/pdf", b"%PDF-1.7\n", OFF, "format_disabled"),  # opt-in only
        ("application/pdf", b"<html>not a pdf</html>", ON, "signature_mismatch"),
        ("text/html", b"%PDF-1.7\n", ON, "signature_mismatch"),  # contradictory metadata
        ("text/html", b"PK\x03\x04docx-or-zip", ON, "signature_mismatch"),
        ("text/plain", b"\xd0\xcf\x11\xe0legacy office", ON, "signature_mismatch"),
        ("text/html", b"\x7fELF\x02\x01", ON, "signature_mismatch"),  # executables are never text
        ("application/zip", b"PK\x03\x04", ON, "unsupported_type"),  # archives are not unpacked
        ("application/octet-stream", b"%PDF-1.7", ON, "unsupported_type"),  # no sniffing of generic types
        (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"PK\x03\x04",
            ON,
            "format_disabled",  # Office is a separate opt-in (ADR-0023)
        ),
        ("application/vnd.ms-word.document.macroEnabled.12", b"PK\x03\x04", ALL, "unsupported_type"),
        ("application/msword", b"\xd0\xcf\x11\xe0", ALL, "unsupported_type"),  # legacy binary Office
        (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"\xd0\xcf\x11\xe0",  # encrypted OOXML is an OLE2 container
            ALL,
            "signature_mismatch",
        ),
        ("", b"<html>", ON, "unsupported_type"),
    ],
)
def test_route_rejects_unsupported_ambiguous_or_disabled(
    ctype: str, head: bytes, enabled: frozenset[str], kind: str
) -> None:
    with pytest.raises(DocumentRejected) as ei:
        route(ctype, head, enabled)
    assert ei.value.kind == kind


def test_route_does_not_trust_a_file_name() -> None:
    # the URL is not an input to routing at all: only the declared type and the bytes count
    assert route("text/html", b"<p>report.pdf</p>", ON) == "html"


# ------------------------------------------------------------------ PDF extraction (V04 §22)
def test_pdf_pages_numbers_units_footnote_negation_and_metadata() -> None:
    out = _x(report_pdf())
    pages = dict((n, t) for n, t in out["pages"])
    assert list(pages) == [1, 2, 3] and out["page_count"] == 3 and not out["truncated"]
    assert "published on 3 June 2025" in pages[1]
    assert "| 4.2 | 420 MiB | -18% |" in pages[2]  # numeric table row, value and unit intact
    assert "[1] Measured on the reference workload only" in pages[2]  # footnote kept
    assert "does not support the legacy v1 on-disk format" in pages[3]  # negation kept
    assert "has not been released" in pages[3]
    assert out["title"] == "Quillon Technical Report QTR-7"
    assert out["date"] == "2025-06-03T12:00:00+00:00"


def test_active_content_is_not_executed_or_extracted() -> None:
    data = report_pdf(
        javascript="app.alert('JSMARKER')",
        embedded_file=b"EMBEDMARKER attached secret",
        link_uri="https://attacker.example/beacon",
        launch="calc.exe",
    )
    out = _x(data)
    text = "\n".join(t for _, t in out["pages"])
    assert "Release 4.2" in text
    for marker in ("JSMARKER", "EMBEDMARKER", "attacker.example", "calc.exe"):
        assert marker not in text


def test_image_only_pdf_is_an_explicit_rejection() -> None:
    assert _rejected(build_pdf([[], []])) == "no_text_layer"


def test_encrypted_pdf_is_rejected_unless_the_user_password_is_empty() -> None:
    pypdf = pytest.importorskip("pypdf")

    def enc(user: str) -> bytes:
        w = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(report_pdf())))
        w.encrypt(user_password=user, owner_password="owner", algorithm="RC4-128")
        b = io.BytesIO()
        w.write(b)
        return b.getvalue()

    assert _rejected(enc("secret")) == "encrypted"
    assert "Release 4.2" in _x(enc(""))["pages"][0][1]  # owner-only restrictions: readable


@pytest.mark.parametrize("data", [report_pdf()[:300], b"%PDF-1.7\n" + b"garbage " * 50, b"%PDF-"])
def test_malformed_pdf_raises_instead_of_returning_text(data: bytes) -> None:
    with pytest.raises(Exception) as ei:
        _x(data)
    assert not isinstance(ei.value, DocumentRejected) or ei.value.kind in {"no_text_layer"}


def test_not_a_pdf_is_rejected_before_parsing() -> None:
    assert _rejected(b"<html>hello</html>") == "signature_mismatch"


def test_decompression_bomb_hits_the_stream_cap_quickly() -> None:
    data = bomb_pdf(200)  # 200 MiB of content from about 200 KB
    assert len(data) < 1_000_000
    t0 = time.perf_counter()
    with pytest.raises(Exception) as ei:
        _x(data, max_stream_bytes=5_000_000)
    assert "Limit" in type(ei.value).__name__ or "limit" in str(ei.value).lower()
    assert time.perf_counter() - t0 < 10


def test_page_cap_gives_a_disclosed_partial_extraction() -> None:
    out = _x(many_pages_pdf(30), max_pages=10)
    assert out["page_count"] == 30 and out["pages_read"] == 10 and out["truncated"]
    assert [n for n, _ in out["pages"]] == list(range(1, 11))


def test_character_cap_gives_a_disclosed_partial_extraction() -> None:
    out = _x(many_pages_pdf(40), max_chars=600)
    assert out["truncated"]
    assert sum(len(t) for _, t in out["pages"]) <= 600
    assert out["pages"][-1][0] < 40
