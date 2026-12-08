"""Bounded, deterministic fuzzing of every document parser (V05 §20; REG-032).

Every case derives from a fixed seed string, so a failure reproduces exactly. The workload is
bounded: about 3,000 cases in-process, about 10 s in total. Nothing touches the network.

Contracts checked:

- **OOXML** (``extract_office_sync``): a result within its caps, or ``DocumentRejected``. A
  corrupt archive or XML part is a *property of the document*, so no other exception may
  escape. Fuzzing found three that did (REG-032): ``zlib.error`` from a corrupt deflate stream,
  ``NotImplementedError`` from an unsupported ZIP "version needed", and ``LookupError`` from an
  unknown declared XML encoding. In the server these were already contained by the isolated
  worker, but reported as a generic ``parse_error``.
- **PDF** (``extract_pdf_sync``): documented to raise ``DocumentRejected`` or a parser error. The
  isolated worker turns any parser error into ``parse_error``. Checked: bounded time, output
  within caps, and no ``RecursionError``, ``MemoryError`` or ``SystemExit``.
- **HTML** (trafilatura): never raises, returns text.
- **Isolated workers:** a sample of mutated documents of every format ends in an explicit
  outcome, and the same pool still serves a valid document afterwards.

Minimal reproductions of the REG-032 defects are kept as explicit cases below. They are generated
from synthetic fixtures; no third-party documents are stored.
"""

from __future__ import annotations

import contextlib
import io
import random
import time
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable

import pytest

from dre.evidence.documents import DocumentRejected, extract_pdf_sync
from dre.evidence.extraction import ExtractionFailed, PdfLimits, _extract_sync_meta, extract_document
from dre.evidence.office import extract_office_sync
from dre.isolation.pool import WorkerPool
from tests.officegen import docx, package, pptx, xlsx

REPORT = [
    ("title", "Fuzz Report"),
    ("h1", "Results"),
    ("p", "Revenue grew 12% in 2025."),
    ("table", [["Release", "Peak memory"], ["4.1", "512 MiB"]]),
]
SEEDS: dict[str, Callable[[], bytes]] = {
    "docx": lambda: docx(REPORT, title="Fuzz Report", footnotes=["A footnote."]),
    "xlsx": lambda: xlsx([("S", [["a", 1], ["b", ("=", "SUM(B1:B1)", 1)], [2.5, "x"]]), ("S2", [["q"]])]),
    "pptx": lambda: pptx([["Slide one", "value 42"], ["Slide two"]]),
}
OFFICE_LIMITS = {"max_parts": 50, "max_chars": 20_000, "max_cells": 5_000}
HTML_SEED = (
    "<html><head><title>T</title><meta name='date' content='2025-06-01'></head><body><nav>Home</nav>"
    "<article><h1>Heading</h1><p>Revenue grew 12% in 2025, and the report explains why in detail.</p>"
    "<table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>"
    "<p>Second paragraph with <b>bold</b> and <a href='/x'>a link</a>.</p></article></body></html>"
)


def _bytes_mutation(rng: random.Random, data: bytes) -> bytes:
    """Flip, delete, insert or duplicate byte ranges (1-8 operations)."""
    b = bytearray(data)
    for _ in range(rng.randint(1, 8)):
        op, i = rng.random(), rng.randrange(len(b) + 1)
        if op < 0.4 and b:
            b[min(i, len(b) - 1)] = rng.randrange(256)
        elif op < 0.6 and b:
            del b[i : i + rng.randint(1, 64)]
        elif op < 0.8:
            b[i:i] = bytes(rng.randrange(256) for _ in range(rng.randint(1, 32)))
        elif b:
            j = rng.randrange(len(b))
            b[i:i] = b[j : j + rng.randint(1, 256)]
    return bytes(b)


_XML_TOKENS = [
    b"<", b">", b"/>", b'"', b"=", b'r:id="rId99"', b'Target="../../../etc/passwd"', b'Target="/x"',
    b'TargetMode="External"', b"<w:t>", b"</w:t>", b'<c r="ZZZ999999">', b"<v>99999</v>", b"<v>-1</v>",
    b"<v>abc</v>", b't="s"', b"\xff\xfe", b"&amp;", b"&#0;", b"&#xD800;", b'r="A0"', b'encoding="UEF-8"',
]  # fmt: skip
_ATTR_VALUES = [
    "", "-1", "0", "99999999999999999999", "A0", "ZZZZ1", "rId99", "../../../etc/passwd", "/etc/passwd",
    "C:\\x", "http://attacker.example/x", "External", "s", "inlineStr", "NaN", "1e999", "\u202e", "x" * 5000,
]  # fmt: skip


def _xml_token_mutation(rng: random.Random, data: bytes) -> bytes:
    b = bytearray(data)
    for _ in range(rng.randint(1, 6)):
        i, op = rng.randrange(len(b) + 1), rng.random()
        if op < 0.4:
            b[i:i] = rng.choice(_XML_TOKENS)
        elif op < 0.7 and b:
            del b[i : i + rng.randint(1, 40)]
        elif b:
            b[min(i, len(b) - 1)] = rng.randrange(256)
    return bytes(b)


def _xml_tree_mutation(rng: random.Random, data: bytes) -> bytes:
    """Keep the XML well-formed: change attributes and text, drop, clear or deeply nest elements."""
    try:
        root = ET.fromstring(data)  # nosec B314 - our own generated fixture
    except ET.ParseError:
        return data
    els = list(root.iter())
    for _ in range(rng.randint(1, 5)):
        e, op = rng.choice(els), rng.random()
        if op < 0.45 and e.attrib:
            e.set(rng.choice(list(e.attrib)), rng.choice(_ATTR_VALUES))
        elif op < 0.6:
            e.text = rng.choice(_ATTR_VALUES)
        elif op < 0.75 and len(els) > 2:
            child = rng.choice(els[1:])
            for parent in els:
                if child in list(parent):
                    parent.remove(child)
                    break
        elif op < 0.9:
            d = e
            for _ in range(rng.choice([1, 2, 50, 500])):  # duplication and excessive nesting
                d = ET.SubElement(d, e.tag, dict(e.attrib))
        else:
            e.attrib.clear()
    return ET.tostring(root)


def _repack(data: bytes, rng: random.Random, mutate: Callable[[random.Random, bytes], bytes]) -> bytes:
    """Mutate one part of a valid package and write a valid ZIP around it."""
    zin = zipfile.ZipFile(io.BytesIO(data))
    names = zin.namelist()
    target = rng.choice(names)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            part = zin.read(n)
            z.writestr(n, mutate(rng, part) if n == target else part)
    return buf.getvalue()


def _check_office(kind: str, data: bytes) -> str:
    t0 = time.perf_counter()
    try:
        out = extract_office_sync(kind, data, dict(OFFICE_LIMITS))
    except DocumentRejected as exc:
        return exc.kind
    finally:
        assert time.perf_counter() - t0 < 2.0
    parts = out["parts"]
    assert isinstance(parts, list) and len(parts) <= OFFICE_LIMITS["max_parts"]
    assert all(isinstance(loc, str) and isinstance(text, str) for loc, text in parts)
    assert sum(len(t) for _, t in parts) <= OFFICE_LIMITS["max_chars"]
    return "ok"


# ------------------------------------------------------------------------------ OOXML
@pytest.mark.parametrize("kind", sorted(SEEDS))
@pytest.mark.parametrize(
    ("strategy", "n"),
    [("container_bytes", 300), ("xml_tokens", 300), ("xml_tree", 300)],
)
def test_office_fuzz_only_results_or_rejections(kind: str, strategy: str, n: int) -> None:
    rng = random.Random(f"office/{kind}/{strategy}")
    base = SEEDS[kind]()
    outcomes: dict[str, int] = {}
    for i in range(n):
        if strategy == "container_bytes":
            data = _bytes_mutation(rng, base)
        elif strategy == "xml_tokens":
            data = _repack(base, rng, _xml_token_mutation)
        else:
            data = _repack(base, rng, _xml_tree_mutation)
        try:
            k = _check_office(kind, data)
        except Exception as exc:  # report the reproducible case id, not just the exception
            raise AssertionError(f"office/{kind}/{strategy} case {i}: {type(exc).__name__}: {exc}") from exc
        outcomes[k] = outcomes.get(k, 0) + 1
    assert sum(outcomes.values()) == n
    if strategy == "xml_tree":  # well-formed mutations mostly still extract
        assert outcomes.get("ok", 0) > n // 2, outcomes


def _with_part(kind: str, name: str, content: bytes) -> bytes:
    zin = zipfile.ZipFile(io.BytesIO(SEEDS[kind]()))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in zin.namelist():
            z.writestr(n, content if n == name else zin.read(n))
    return buf.getvalue()


def _corrupt_deflate() -> bytes:
    data = bytearray(SEEDS["docx"]())
    i = data.find(b"word/document.xml") + len(b"word/document.xml")  # first local header's data
    data[i + 5 : i + 25] = b"\xff" * 20
    return bytes(data)


def _bad_version_needed() -> bytes:
    data = bytearray(SEEDS["docx"]())
    cd = data.find(b"PK\x01\x02")  # first central-directory header; "version needed" at +6
    data[cd + 6] = 152
    return bytes(data)


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (_corrupt_deflate, "malformed_container"),  # REG-032: zlib.error escaped
        (_bad_version_needed, "malformed_container"),  # REG-032: NotImplementedError escaped
        (  # REG-032: LookupError escaped
            lambda: _with_part("docx", "word/document.xml", b'<?xml version="1.0" encoding="UEF-8"?><x/>'),
            "malformed_container",
        ),
        (
            lambda: _with_part("docx", "word/document.xml", b"<w:document>\xff\xfe\xc3(</w:document>"),
            "malformed_container",
        ),
        (
            lambda: _with_part("docx", "word/document.xml", b"<a>" * 5000 + b"</a>" * 5000),
            "malformed_container",
        ),
    ],
    ids=[
        "corrupt_deflate",
        "zip_version_needed",
        "unknown_xml_encoding",
        "invalid_utf8",
        "deep_nesting_unbound",
    ],
)
def test_reg032_minimal_reproductions(make: Callable[[], bytes], expected: str) -> None:
    with pytest.raises(DocumentRejected) as ei:
        extract_office_sync("docx", make())
    assert ei.value.kind == expected


def test_deeply_nested_well_formed_xml_is_bounded() -> None:
    body = b"<w:p><w:r>" * 2000 + b"<w:t>deep value 42</w:t>" + b"</w:r></w:p>" * 2000
    doc = (
        b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + body
        + b"</w:body></w:document>"
    )
    t0 = time.perf_counter()
    with contextlib.suppress(DocumentRejected):
        extract_office_sync("docx", _with_part("docx", "word/document.xml", doc))
    assert time.perf_counter() - t0 < 2.0


@pytest.mark.parametrize(
    "target",
    ["../../../../etc/passwd", "/etc/passwd", "file:///etc/passwd", "http://attacker.example/x", "C:/x", ""],
)
def test_invalid_relationship_targets_are_never_followed(target: str) -> None:
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
        f'officeDocument" Target="{target}"/></Relationships>'
    )
    data = _with_part("docx", "_rels/.rels", rels.encode())
    try:
        out = extract_office_sync("docx", data)
    except DocumentRejected as exc:
        assert exc.kind in {"malformed_container", "unsafe_path"}
    else:
        assert "root:" not in "\n".join(t for _, t in out["parts"])


def test_xlsx_shared_string_index_out_of_range_is_not_a_crash() -> None:
    sheet = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        b'<row r="1"><c r="A1" t="s"><v>999999</v></c><c r="B1" t="s"><v>-5</v></c>'
        b'<c r="C1" t="s"><v>x</v></c><c r="D1"><v>7</v></c></row></sheetData></worksheet>'
    )
    zin = zipfile.ZipFile(io.BytesIO(SEEDS["xlsx"]()))
    name = next(n for n in zin.namelist() if n.startswith("xl/worksheets/"))
    assert _check_office("xlsx", _with_part("xlsx", name, sheet)) in {"ok", "no_text", "malformed_container"}


def test_unsupported_package_kind_is_rejected() -> None:
    with pytest.raises(DocumentRejected) as ei:
        extract_office_sync("odt", package("docx", {"word/document.xml": "<x/>"}))
    assert ei.value.kind == "unsupported_type"


# ------------------------------------------------------------------------------ PDF
def test_pdf_fuzz_is_bounded_and_never_escapes_with_fatal_errors() -> None:
    pytest.importorskip("pypdf")
    from tests.pdfgen import report_pdf

    rng = random.Random("pdf/bytes")
    base = report_pdf()
    outcomes: dict[str, int] = {}
    for i in range(150):
        data = _bytes_mutation(rng, base)
        t0 = time.perf_counter()
        try:
            out = extract_pdf_sync(data, max_pages=20, max_chars=20_000, max_stream_bytes=2_000_000)
        except DocumentRejected as exc:
            k = exc.kind
        except (RecursionError, MemoryError, SystemExit, KeyboardInterrupt) as exc:  # pragma: no cover
            raise AssertionError(f"pdf case {i}: {type(exc).__name__}") from exc
        except Exception as exc:  # a parser error: the worker reports it as parse_error
            k = "parser_error:" + type(exc).__name__
        else:
            k = "ok"
            assert out["pages_read"] <= 20 and sum(len(t) for _, t in out["pages"]) <= 20_000
        assert time.perf_counter() - t0 < 3.0, f"pdf case {i}"
        outcomes[k] = outcomes.get(k, 0) + 1
    assert outcomes.get("ok", 0) > 0 and sum(outcomes.values()) == 150


# ------------------------------------------------------------------------------ HTML
def test_html_fuzz_never_raises() -> None:
    rng = random.Random("html/bytes")
    base = HTML_SEED.encode()
    for i in range(120):
        raw = _bytes_mutation(rng, base).decode("utf-8", "replace")
        try:
            text, title, _date, _canonical = _extract_sync_meta(raw, "https://fuzz.example/", 50_000)
        except Exception as exc:
            raise AssertionError(f"html case {i}: {type(exc).__name__}: {exc}") from exc
        assert isinstance(text, str) and isinstance(title, str)


@pytest.mark.parametrize(
    "raw",
    [
        "<html><body>" + "<div>" * 100_000 + "deep text 42" + "</div>" * 100_000 + "</body></html>",
        "<html><body>" + "<b><i>" * 100_000 + "unclosed",
        "<html><body>" + "<!--" * 100_000,
        "<html><body><p>a\x00b\x01c\x1bd \udcff caf\u00e9</p></body></html>",
    ],
    ids=["deep_nesting", "unclosed_nesting", "comment_bomb", "invalid_encoding"],
)
def test_hostile_html_shapes_are_bounded(raw: str) -> None:
    t0 = time.perf_counter()
    text, *_ = _extract_sync_meta(raw, "https://fuzz.example/", 50_000)
    assert isinstance(text, str)
    assert time.perf_counter() - t0 < 5.0


# ------------------------------------------------------------------------------ isolated workers
CT = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
    "html": "text/html",
}
_REJECTION_KINDS = {
    "signature_mismatch", "malformed_container", "archive_limits", "unsafe_path", "unsafe_xml", "encrypted",
    "macro_enabled", "unsupported_type", "no_text", "no_text_layer",
}  # fmt: skip


async def _isolated(pool: WorkerPool, kind: str, data: bytes) -> str:
    try:
        doc = await extract_document(
            data.decode("utf-8", "replace") if kind == "html" else "",
            url=f"https://fuzz.example/doc.{kind}",
            content_type=CT[kind],
            max_parse_chars=2_000_000,
            min_passage_chars=10,
            max_passage_chars=1200,
            timeout_s=20,
            pool=pool,
            body=b"" if kind == "html" else data,
            pdf=PdfLimits(),
        )
    except ExtractionFailed as exc:
        return exc.kind
    return "ok" if doc is not None else "empty"


@pytest.mark.anyio
async def test_isolated_workers_give_explicit_outcomes_and_recover() -> None:
    have_pdf = True
    try:
        from tests.pdfgen import report_pdf
    except ImportError:  # pragma: no cover
        have_pdf = False
    pool = WorkerPool(size=1, memory_mb=512)
    try:
        rng = random.Random("isolated")
        bases = {k: make() for k, make in SEEDS.items()} | {"html": HTML_SEED.encode()}
        if have_pdf:
            pytest.importorskip("pypdf")
            bases["pdf"] = report_pdf()
        allowed = _REJECTION_KINDS | {"ok", "empty", "parse_error", "memory_limit", "cpu_limit"}
        for kind, base in bases.items():
            for i in range(8):
                outcome = await _isolated(pool, kind, _bytes_mutation(rng, base))
                assert outcome in allowed, (kind, i, outcome)
            assert await _isolated(pool, kind, base) == "ok", kind  # the pool still serves
        # REG-032 reproductions now carry their precise kind through the worker
        assert await _isolated(pool, "docx", _bad_version_needed()) == "malformed_container"
        assert await _isolated(pool, "docx", _corrupt_deflate()) == "malformed_container"
    finally:
        await pool.aclose()
