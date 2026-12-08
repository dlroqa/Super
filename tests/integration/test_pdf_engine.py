"""Engine with opt-in PDF extraction (ADR-0022; V04 §22, §24, §25, §28).

A generated corpus (no third-party documents) is written to a temporary directory: an HTML
page and a three-page PDF report, plus hostile PDFs. PDF evidence must cite its page as
``url#page=N`` in both the canonical and the compact packet, survive the cache, and every
document that is not extracted must appear as an explicit limitation.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from dre.cache.store import Cache
from dre.config.settings import load_settings
from dre.contracts.compact import to_compact, verify_projection
from dre.orchestration.factory import create_engine
from tests.pdfgen import build_pdf, many_pages_pdf

pytest.importorskip("pypdf")

PDF_URL = "https://marlowe.example/reports/mgr-12.pdf"
REPORT = [
    ["Marlowe Gateway Report MGR-12", "This report covers the Marlowe gateway 3.1 release."],
    [
        "Table 4. Marlowe gateway throughput by release",
        "| Release | Requests per second |",
        "| 3.0 | 7,100 |",
        "| 3.1 | 9,400 |",
        "Marlowe gateway 3.1 reached 9,400 requests per second on the MGR-12 benchmark.",
    ],
    ["Limitations", "Marlowe gateway 3.1 throughput was not measured with TLS enabled."],
]
OBJECTIVE = "What throughput in requests per second did Marlowe gateway 3.1 reach in report MGR-12?"


def _encrypted() -> bytes:
    import pypdf

    w = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(build_pdf(REPORT))))
    w.encrypt(user_password="secret", owner_password="o", algorithm="RC4-128")
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def _corpus(root: Path, extra: list[tuple[dict[str, Any], bytes]] | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "mgr12.pdf").write_bytes(build_pdf(REPORT, title="Marlowe Gateway Report MGR-12"))
    (root / "blog.html").write_text(
        "<html><head><title>Notes on Marlowe gateway</title></head><body><article><p>"
        "The Marlowe gateway 3.1 release was faster than 3.0 according to its maintainers, "
        "who published a benchmark report with the numbers.</p></article></body></html>",
        encoding="utf-8",
    )
    docs: list[dict[str, Any]] = [
        {
            "url": PDF_URL,
            "title": "Marlowe Gateway Report MGR-12 (PDF)",
            "file": "mgr12.pdf",
            "content_type": "application/pdf",
            "snippet": "Marlowe gateway 3.1 throughput report MGR-12, requests per second by release.",
        },
        {
            "url": "https://blog.example/marlowe-3-1",
            "title": "Notes on Marlowe gateway 3.1",
            "file": "blog.html",
            "snippet": "Marlowe gateway 3.1 was faster than 3.0, says a report.",
        },
    ]
    for i, (meta, data) in enumerate(extra or []):
        name = f"extra{i}.bin"
        (root / name).write_bytes(data)
        docs.append({"file": name, **meta})
    (root / "index.json").write_text(
        json.dumps({"reference_time": "2025-07-01T00:00:00Z", "documents": docs}), encoding="utf-8"
    )
    return root


def _engine(corpus: Path, *, pdf: bool = True, cache: Cache | None = None, **over: Any):  # type: ignore[no-untyped-def]
    s = load_settings(
        providers__default="fixture",
        cache__enabled=cache is not None,
        defaults__isolation={"mode": "process"},
        security__documents={"formats": ["pdf"] if pdf else [], **over},
    )
    return create_engine(s, backend="fixture", fixture_dir=corpus, cache=cache)


def _page_sources(p: Any) -> list[str]:
    return [s.url for s in p.sources if "#page=" in s.url]


@pytest.mark.anyio
async def test_pdf_evidence_cites_its_page_in_canonical_and_compact_packets(tmp_path: Path) -> None:
    async with _engine(_corpus(tmp_path / "c")) as eng:
        p = await eng.research({"objective": OBJECTIVE, "mode": "standard"})
    src = {s.id: s for s in p.sources}
    hits = [e for e in p.evidence if "9,400" in e.passage and not e.snippet_only]
    assert hits, [e.passage for e in p.evidence]
    s = src[hits[0].source_id]
    assert s.url == f"{PDF_URL}#page=2"
    assert s.title == "Marlowe Gateway Report MGR-12" and s.content_hash
    # each cited page is its own source, all carrying the same document hash
    pdf_sources = [x for x in p.sources if x.url.startswith(PDF_URL)]
    assert len({x.url for x in pdf_sources}) == len(pdf_sources)
    assert len({x.content_hash for x in pdf_sources}) == 1
    compact = to_compact(p)
    assert not verify_projection(p, compact)
    assert any(cs.url == f"{PDF_URL}#page=2" for cs in compact.sources.values())


@pytest.mark.anyio
async def test_pdf_page_attribution_survives_the_cache(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path / "c")
    cache = Cache(sqlite_path=tmp_path / "cache.sqlite3", l1_max_entries=64)
    async with _engine(corpus, cache=cache) as eng:
        cold = await eng.research({"objective": OBJECTIVE, "mode": "standard"})
        warm = await eng.research({"objective": OBJECTIVE, "mode": "standard"})
    assert _page_sources(cold) and _page_sources(warm) == _page_sources(cold)
    assert [e.passage for e in warm.evidence] == [e.passage for e in cold.evidence]


@pytest.mark.anyio
async def test_pdf_disabled_by_default_means_not_extracted(tmp_path: Path) -> None:
    async with _engine(_corpus(tmp_path / "c"), pdf=False) as eng:
        diag: dict[str, int] = {}
        p = await eng.research({"objective": OBJECTIVE, "mode": "standard"}, diagnostics=diag)
    assert not _page_sources(p)
    assert not any("9,400" in e.passage and not e.snippet_only for e in p.evidence)
    assert diag.get("document_rejected_format_disabled", 0) >= 1


def test_pdf_requires_isolation() -> None:
    # explicit trusted-input compatibility mode: binary document parsing stays refused
    with pytest.raises(ValueError, match="isolation"):
        load_settings(security__documents={"formats": ["pdf"]}, defaults__isolation={"mode": "off"})


def test_pdf_accepted_under_default_process_isolation() -> None:
    # ADR-0030: process is the default, so enabling the format needs no isolation change
    s = load_settings(security__documents={"formats": ["pdf"]})
    assert s.defaults.isolation.mode == "process"
    assert "pdf" in s.security.documents.formats


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("data", "ctype", "note"),
    [
        (_encrypted(), "application/pdf", "could not be extracted (encrypted)"),
        (build_pdf([[], []]), "application/pdf", "no text layer"),
        (b"<html><p>Marlowe gateway 3.1 locked report MGR-12</p></html>", "application/pdf", "did not match"),
        (build_pdf(REPORT), "text/html", "did not match"),
    ],
    ids=["encrypted", "image_only", "html_as_pdf", "pdf_as_html"],
)
async def test_documents_not_extracted_are_disclosed(
    tmp_path: Path, data: bytes, ctype: str, note: str
) -> None:
    meta = {
        "url": "https://marlowe.example/reports/mgr-12-locked.pdf",
        "title": "Marlowe gateway 3.1 report MGR-12 throughput requests per second (locked)",
        "content_type": ctype,
        "snippet": "Marlowe gateway 3.1 report MGR-12 throughput requests per second.",
    }
    async with _engine(_corpus(tmp_path / "c", [(meta, data)])) as eng:
        p = await eng.research({"objective": OBJECTIVE, "mode": "deep"})
        assert meta["url"] in eng.fetcher.fetched  # type: ignore[attr-defined]
    assert any(note in x for x in p.limitations), p.limitations
    assert not any(s.url.startswith(meta["url"]) and "#page=" in s.url for s in p.sources)


@pytest.mark.anyio
async def test_partial_pdf_is_disclosed(tmp_path: Path) -> None:
    meta = {
        "url": "https://marlowe.example/reports/mgr-12-full.pdf",
        "title": "Marlowe gateway 3.1 report MGR-12 throughput requests per second (full)",
        "content_type": "application/pdf",
        "snippet": "Marlowe gateway 3.1 report MGR-12 throughput requests per second, all pages.",
    }
    data = many_pages_pdf(12, "Marlowe gateway 3.1 reached 9,400 requests per second in report MGR-12.")
    async with _engine(_corpus(tmp_path / "c", [(meta, data)]), pdf_max_pages=3) as eng:
        p = await eng.research({"objective": OBJECTIVE, "mode": "deep"})
        assert meta["url"] in eng.fetcher.fetched  # type: ignore[attr-defined]
    assert any("only partly extracted" in x for x in p.limitations), p.limitations
