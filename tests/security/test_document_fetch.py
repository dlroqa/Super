"""Fetching opt-in binary documents (ADR-0022, V04 §22, §24): ceilings, types and body handling."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from dre.retrieval.http import FetchError, FetchLimits, HttpFetcher
from dre.security.ssrf import NetworkPolicy
from tests.pdfgen import report_pdf

POLICY = NetworkPolicy()
PDF = report_pdf()


def _fetcher(handler: Any, **limits: Any) -> HttpFetcher:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    return HttpFetcher(POLICY, FetchLimits(**limits), client=client)


def _pdf_response(req: httpx.Request, body: bytes = PDF, **headers: str) -> httpx.Response:
    return httpx.Response(200, headers={"content-type": "application/pdf", **headers}, content=body)


@pytest.mark.anyio
async def test_pdf_refused_unless_enabled() -> None:
    with pytest.raises(FetchError) as ei:
        await _fetcher(_pdf_response).fetch("https://public.example/a.pdf", timeout_s=2)
    assert ei.value.kind == "content_type"


@pytest.mark.anyio
async def test_enabled_pdf_keeps_raw_bytes_and_asks_for_it() -> None:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.headers.get("accept", ""))
        return _pdf_response(req)

    f = _fetcher(handler, document_types=frozenset({"application/pdf"}))
    r = await f.fetch("https://public.example/a.pdf", timeout_s=2)
    assert r.body == PDF and r.text == "" and r.head == PDF[:1024] and r.content_type == "application/pdf"
    assert "application/pdf" in seen[0]


@pytest.mark.anyio
async def test_html_accept_header_unchanged_without_documents() -> None:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.headers.get("accept", ""))
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<p>hi</p>")

    r = await _fetcher(handler).fetch("https://public.example/", timeout_s=2)
    assert "pdf" not in seen[0] and r.head == b"<p>hi</p>" and r.body == b""


@pytest.mark.anyio
async def test_document_ceiling_applies_to_declared_and_streamed_size() -> None:
    lim = {"document_types": frozenset({"application/pdf"}), "max_document_bytes": 4096}
    big = PDF + b"%" + b"x" * 10_000

    def declared(req: httpx.Request) -> httpx.Response:
        return _pdf_response(req, big)

    with pytest.raises(FetchError) as ei:
        await _fetcher(declared, **lim).fetch("https://public.example/a.pdf", timeout_s=2)
    assert ei.value.kind == "too_large"

    async def chunks() -> AsyncIterator[bytes]:
        yield big[:3000]
        yield big[3000:]

    def streamed(req: httpx.Request) -> httpx.Response:  # no content-length: counted while reading
        return httpx.Response(200, headers={"content-type": "application/pdf"}, content=chunks())

    with pytest.raises(FetchError) as ei:
        await _fetcher(streamed, **lim).fetch("https://public.example/a.pdf", timeout_s=2)
    assert ei.value.kind == "too_large"


@pytest.mark.anyio
async def test_html_keeps_its_own_ceiling_when_documents_are_larger() -> None:
    lim = {
        "document_types": frozenset({"application/pdf"}),
        "max_document_bytes": 10_000_000,
        "max_download_bytes": 2048,
        "max_decompressed_bytes": 2048,
    }

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<p>" + b"x" * 5000)

    with pytest.raises(FetchError) as ei:
        await _fetcher(handler, **lim).fetch("https://public.example/", timeout_s=2)
    assert ei.value.kind == "too_large"


@pytest.mark.anyio
async def test_other_binary_types_stay_refused_with_pdf_enabled() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "application/zip"}, content=b"PK\x03\x04")

    with pytest.raises(FetchError) as ei:
        await _fetcher(handler, document_types=frozenset({"application/pdf"})).fetch(
            "https://public.example/a.zip", timeout_s=2
        )
    assert ei.value.kind == "content_type"
