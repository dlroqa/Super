"""Deterministic generator of test PDFs (ADR-0022, V04 §26). No external tools, no corpora.

Every document is written from scratch with the standard Helvetica font, so the content is
known exactly and is free of third-party copyright. Hostile variants are built the same way:
active content (JavaScript, embedded file, launch and link actions), a decompression bomb,
truncation, an image-only page, and many pages.
"""

from __future__ import annotations

import zlib
from collections.abc import Sequence


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _content(lines: Sequence[str]) -> bytes:
    ops = ["BT", "/F1 11 Tf", "14 TL", "72 760 Td"]
    for ln in lines:
        ops.append(f"({_esc(ln)}) Tj T*")
    ops.append("ET")
    return "\n".join(ops).encode("latin-1")


def build_pdf(
    pages: Sequence[Sequence[str]],
    *,
    title: str = "",
    created: str = "D:20250603120000Z",
    compress: bool = True,
    javascript: str | None = None,
    embedded_file: bytes | None = None,
    link_uri: str | None = None,
    launch: str | None = None,
    raw_streams: Sequence[bytes] | None = None,
) -> bytes:
    """A valid PDF with one text page per entry of ``pages`` (lines of text).

    ``raw_streams`` replaces the generated content streams (already Flate-compressed), e.g. a
    decompression bomb. Image-only pages are modelled by an empty line list plus a filled
    rectangle (no text operators).
    """
    objs: list[bytes] = []

    def add(body: bytes) -> int:
        objs.append(body)
        return len(objs)

    def stream(data: bytes, already: bool = False) -> int:
        if compress or already:
            enc = data if already else zlib.compress(data, 9)
            return add(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(enc) + enc + b"\nendstream")
        return add(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream")

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    pages_id = len(objs) + 1 + 0  # placeholder index; fixed below
    objs.append(b"")  # reserve pages tree
    page_ids: list[int] = []
    for i, lines in enumerate(pages):
        if raw_streams is not None:
            content = stream(raw_streams[i % len(raw_streams)], already=True)
        elif lines:
            content = stream(_content(lines))
        else:  # image-only stand-in: graphics, no text
            content = stream(b"0.5 g 72 72 400 600 re f")
        annots = b""
        if link_uri is not None:
            a = add(
                b"<< /Type /Annot /Subtype /Link /Rect [72 700 300 720] /A << /S /URI /URI (%s) >> >>"
                % _esc(link_uri).encode("latin-1")
            )
            annots = b" /Annots [%d 0 R]" % a
        page_ids.append(
            add(
                b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
                b"/Resources << /Font << /F1 %d 0 R >> >>%s >>" % (pages_id, content, font, annots)
            )
        )
    objs[pages_id - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % p for p in page_ids),
        len(page_ids),
    )
    extra = b""
    if javascript is not None:
        js = add(b"<< /S /JavaScript /JS (%s) >>" % _esc(javascript).encode("latin-1"))
        extra += b" /OpenAction %d 0 R" % js
    if launch is not None:
        la = add(b"<< /S /Launch /F (%s) >>" % _esc(launch).encode("latin-1"))
        extra += b" /AA << /O %d 0 R >>" % la
    if embedded_file is not None:
        ef = stream(embedded_file)
        spec = add(b"<< /Type /Filespec /F (note.txt) /EF << /F %d 0 R >> >>" % ef)
        extra += b" /Names << /EmbeddedFiles << /Names [(note.txt) %d 0 R] >> >>" % spec
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R%s >>" % (pages_id, extra))
    info = add(
        b"<< /Title (%s) /CreationDate (%s) /Producer (dre-test-pdfgen) >>"
        % (_esc(title).encode("latin-1"), created.encode("latin-1"))
    )
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objs) + 1,
        catalog,
        info,
        xref,
    )
    return bytes(out)


REPORT_PAGES: list[list[str]] = [
    [
        "Quillon Technical Report QTR-7",
        "Release 4.2 of the Quillon storage engine was published on 3 June 2025.",
        "This report states the measured effects of that release.",
    ],
    [
        "Table 2. Peak memory by release (MiB)",
        "| Release | Peak memory | Change |",
        "| 4.1 | 512 MiB | - |",
        "| 4.2 | 420 MiB | -18% |",
        "Release 4.2 reduced peak memory by 18 percent compared with release 4.1.[1]",
        "[1] Measured on the reference workload only; other workloads were not tested.",
    ],
    [
        "Compatibility",
        "Release 4.2 does not support the legacy v1 on-disk format.",
        "Version 4.3 is planned but has not been released.",
    ],
]


def report_pdf(**kw: object) -> bytes:
    """A three-page technical report: dates, a numeric table, a footnote, a negation."""
    return build_pdf(REPORT_PAGES, title="Quillon Technical Report QTR-7", **kw)  # type: ignore[arg-type]


def bomb_pdf(decompressed_mb: int = 200) -> bytes:
    """One page whose content stream inflates to ``decompressed_mb`` MiB (about 0.1% ratio)."""
    comp = zlib.compressobj(9)
    chunk = b" " * (1024 * 1024)
    data = b"".join(comp.compress(chunk) for _ in range(decompressed_mb)) + comp.flush()
    return build_pdf([["x"]], raw_streams=[data])


def many_pages_pdf(n: int, line: str = "Page filler text with the value 42 units.") -> bytes:
    return build_pdf([[f"Page {i + 1}.", line] for i in range(n)], title="Many pages")
