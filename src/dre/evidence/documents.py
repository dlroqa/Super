"""Document-format routing and the static PDF extractor (ADR-0022; V04 §22, §24).

Routing is deterministic and never trusts a file name: the declared HTTP content type and the
leading bytes must agree, and only explicitly enabled formats are accepted.

``extract_pdf_sync`` runs **only inside an isolated extraction worker** (ADR-0021). It reads
the text layer page by page with pypdf (BSD-3-Clause, pure Python). It never runs JavaScript,
never opens embedded files, never follows actions or links, never calls external binaries
(``jbig2dec`` is disabled), and caps decompression, page count and output size.
"""

from __future__ import annotations

import io
import re
import time
from datetime import UTC, datetime
from typing import Any

PDF_TYPES = frozenset({"application/pdf"})
# modern, non-macro OOXML only (ADR-0023); macro-enabled and legacy binary types are refused
OOXML_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
}
# declared content type -> worker kind, for every binary document format
BINARY_FORMATS = {**dict.fromkeys(PDF_TYPES, "pdf"), **OOXML_TYPES}
DOCUMENT_TYPES = frozenset(BINARY_FORMATS)
_ZIP_MAGIC = b"PK\x03\x04"
TEXT_TYPES = frozenset({"text/html", "application/xhtml+xml", "text/plain"})
_PDF_MAGIC = b"%PDF-"
# signatures of binary containers that must never be read as text (ZIP/OOXML, OLE2, gzip, PE/ELF)
_BINARY_MAGIC = (b"PK\x03\x04", b"\xd0\xcf\x11\xe0", b"\x1f\x8b", b"MZ", b"\x7fELF")
_WS = re.compile(r"[ \t ]+")


class DocumentRejected(ValueError):
    """A document that is not extracted, for a reason that is a property of the document."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def route(content_type: str, head: bytes, enabled: frozenset[str]) -> str:
    """Return the route ("html", "text", "pdf", "docx", "xlsx", "pptx") or raise :class:`DocumentRejected`.

    ``head`` is the first bytes of the body (at least 1024 when available). PDF readers accept
    the header anywhere in the first 1024 bytes, so the signature is searched there.
    """
    ctype = content_type.split(";", 1)[0].strip().casefold()
    is_pdf_sig = _PDF_MAGIC in head[:1024]
    if ctype in PDF_TYPES:
        if "pdf" not in enabled:
            raise DocumentRejected("format_disabled")
        if not is_pdf_sig:
            raise DocumentRejected("signature_mismatch")
        return "pdf"
    if ctype in OOXML_TYPES:
        fmt = OOXML_TYPES[ctype]
        if fmt not in enabled:
            raise DocumentRejected("format_disabled")
        if not head.startswith(_ZIP_MAGIC):  # e.g. an encrypted (OLE2) or legacy file
            raise DocumentRejected("signature_mismatch")
        return fmt
    if ctype in TEXT_TYPES:
        # contradictory metadata: a binary document served as text is rejected, not guessed
        if is_pdf_sig or head.lstrip()[:8].startswith(_BINARY_MAGIC):
            raise DocumentRejected("signature_mismatch")
        return "text" if ctype == "text/plain" else "html"
    raise DocumentRejected("unsupported_type")


def _norm(text: str) -> str:
    return "\n".join(_WS.sub(" ", ln).strip() for ln in text.splitlines()).strip()


def _pdf_date(value: Any) -> str | None:
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=UTC)
        return dt.isoformat()
    return None


def extract_pdf_sync(
    data: bytes,
    *,
    max_pages: int,
    max_chars: int,
    max_stream_bytes: int,
    cpu_budget_s: float | None = None,
) -> dict[str, Any]:
    """Text layer of a PDF, page by page. Raises :class:`DocumentRejected` or a parser error.

    Returns ``pages`` as ``[[page_number, text], ...]`` (1-based, only pages with text),
    ``page_count``, ``pages_read`` and ``truncated`` (page or character cap reached).

    ``cpu_budget_s`` (REG-043): stop before the next page once this much process CPU has been
    used, and return the pages read so far with ``truncated`` and ``stopped_cpu`` set. It is a
    soft deadline below the worker's hard limit, so a long report yields its first pages instead
    of being killed with none. Which page it stops at depends on CPU speed (disclosed).
    """
    t_cpu = time.process_time()
    stopped_cpu = False
    if _PDF_MAGIC not in data[:1024]:
        raise DocumentRejected("signature_mismatch")
    import pypdf
    from pypdf.errors import DependencyError, FileNotDecryptedError

    with pypdf.apply_configuration(
        jbig2dec_binary=None,  # never start an external decoder
        maximum_declared_stream_length=max_stream_bytes,
        zlib_maximum_output_length=max_stream_bytes,
        lzw_maximum_output_length=max_stream_bytes,
        run_length_maximum_output_length=max_stream_bytes,
        brotli_maximum_output_length=max_stream_bytes,
        array_based_stream_maximum_output_length=max_stream_bytes,
        jbig2_maximum_output_length=max_stream_bytes,
        image_maximum_buffer_size=max_stream_bytes,
        stream_decoding_work_maximum_length=4 * max_stream_bytes,
    ):
        reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            # documents with only an owner password open with the empty user password
            try:
                if not reader.decrypt(""):
                    raise DocumentRejected("encrypted")
            except (FileNotDecryptedError, DependencyError, NotImplementedError) as exc:
                raise DocumentRejected("encrypted") from exc
        try:
            page_count = len(reader.pages)
        except FileNotDecryptedError as exc:
            raise DocumentRejected("encrypted") from exc
        pages: list[list[Any]] = []
        used = 0
        truncated = page_count > max_pages
        read = 0
        for i in range(min(page_count, max_pages)):
            if cpu_budget_s is not None and read and time.process_time() - t_cpu >= cpu_budget_s:
                stopped_cpu = truncated = True
                break
            read += 1
            # plain extraction of the text layer only: no forms, annotations, actions or attachments
            text = _norm(reader.pages[i].extract_text() or "")
            if not text:
                continue
            if used + len(text) > max_chars:
                text = text[: max(0, max_chars - used)].rsplit("\n", 1)[0].strip()
                truncated = True
                if text:
                    pages.append([i + 1, text])
                break
            pages.append([i + 1, text])
            used += len(text) + 2
        if not pages:
            # no text layer in the pages read: image-only (scanned) or empty; no OCR in the baseline
            raise DocumentRejected("no_text_layer")
        title, date = "", None
        try:
            meta = reader.metadata
            if meta is not None:
                title = str(meta.title or "")[:512]
                date = _pdf_date(meta.modification_date) or _pdf_date(meta.creation_date)
        except Exception:  # metadata is optional: a bad info dict must not fail the document
            title, date = "", None
    return {
        "pages": pages,
        "title": title,
        "date": date,
        "page_count": page_count,
        "pages_read": read,
        "truncated": truncated,
        "stopped_cpu": stopped_cpu,
    }
