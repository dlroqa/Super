"""Deterministic generator of test OOXML documents: DOCX, XLSX, PPTX (ADR-0023, V04 §26).

Minimal but valid packages written with ``zipfile``. There are no templates, no third-party files
and no Office installation. Hostile variants:

- active content: a macro project, an external remote template, external links and field codes;
- containers: a ZIP bomb, too many entries, path traversal, an encrypted entry and a nested
  archive;
- XML: entity expansion and an external entity.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterable, Sequence
from xml.sax.saxutils import escape

CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
R_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MAIN_CT = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
}
MAIN_PART = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml", "pptx": "ppt/presentation.xml"}


def _rels(items: Iterable[tuple[str, str, str, bool]]) -> str:
    body = "".join(
        f'<Relationship Id="{rid}" Type="{R_BASE}/{typ}" Target="{escape(target)}"'
        + (' TargetMode="External"' if external else "")
        + "/>"
        for rid, typ, target, external in items
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{REL_NS}">{body}</Relationships>'


def _core(title: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{escape(title)}</dc:title>"
        '<dcterms:modified xsi:type="dcterms:W3CDTF">2025-06-03T12:00:00Z</dcterms:modified>'
        "</cp:coreProperties>"
    )


def package(
    kind: str,
    parts: dict[str, str | bytes],
    *,
    title: str = "",
    extra_ct: str = "",
    zip_entries: Sequence[tuple[str, bytes]] = (),
    main_ct: str | None = None,
) -> bytes:
    """Write an OOXML package: content types, root rels, core properties and ``parts``."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="{CT_NS}">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'<Override PartName="/{MAIN_PART[kind]}" ContentType="{main_ct or MAIN_CT[kind]}"/>'
            f"{extra_ct}</Types>",
        )
        z.writestr(
            "_rels/.rels",
            _rels(
                [
                    ("rId1", "officeDocument", MAIN_PART[kind], False),
                    ("rId2", "metadata/core-properties", "docProps/core.xml", False),
                ]
            ).replace(
                f"{R_BASE}/metadata/core-properties",
                "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties",
            ),
        )
        z.writestr("docProps/core.xml", _core(title))
        for name, data in parts.items():
            z.writestr(name, data)
        for name, data in zip_entries:
            z.writestr(name, data)
    return buf.getvalue()


# ------------------------------------------------------------------ DOCX
def _wp(text: str, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def docx(
    blocks: Sequence[tuple[str, object]],
    *,
    title: str = "Test document",
    footnotes: Sequence[str] = (),
    remote_template: str | None = None,
    external_link: str | None = None,
    field_code: str | None = None,
    deleted_text: str | None = None,
    **kw: object,
) -> bytes:
    """``blocks``: ("h1"|"h2"|"title", text), ("p", text) or ("table", rows)."""
    body: list[str] = []
    for kind, val in blocks:
        if kind in ("h1", "h2", "title"):
            body.append(_wp(str(val), {"h1": "Heading1", "h2": "Heading2", "title": "Title"}[kind]))
        elif kind == "p":
            body.append(_wp(str(val)))
        elif kind == "table":
            rows = "".join(
                "<w:tr>" + "".join(f"<w:tc>{_wp(str(c))}</w:tc>" for c in row) + "</w:tr>"
                for row in val  # type: ignore[attr-defined]
            )
            body.append(f"<w:tbl>{rows}</w:tbl>")
    if field_code is not None:  # a field instruction (e.g. INCLUDETEXT) is never read or run
        body.append(
            '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve">{escape(field_code)}</w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
        )
    if deleted_text is not None:  # tracked deletion: not current text
        body.append(f"<w:p><w:del><w:r><w:delText>{escape(deleted_text)}</w:delText></w:r></w:del></w:p>")
    doc = (
        f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
        f"<w:body>{''.join(body)}</w:body></w:document>"
    )
    rels: list[tuple[str, str, str, bool]] = []
    parts: dict[str, str | bytes] = {"word/document.xml": doc}
    extra_ct = ""
    if footnotes:
        fn = "".join(f'<w:footnote w:id="{i + 1}">{_wp(t)}</w:footnote>' for i, t in enumerate(footnotes))
        parts["word/footnotes.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><w:footnotes xmlns:w="{W_NS}">'
            '<w:footnote w:id="-1"><w:p/></w:footnote><w:footnote w:id="0"><w:p/></w:footnote>'
            f"{fn}</w:footnotes>"
        )
        rels.append(("rIdFn", "footnotes", "footnotes.xml", False))
    if external_link is not None:
        rels.append(("rIdLink", "hyperlink", external_link, True))
    if remote_template is not None:  # attached template on a remote server: never fetched
        parts["word/settings.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><w:settings xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
            '<w:attachedTemplate r:id="rIdT"/></w:settings>'
        )
        parts["word/_rels/settings.xml.rels"] = _rels([("rIdT", "attachedTemplate", remote_template, True)])
        rels.append(("rIdS", "settings", "settings.xml", False))
    parts["word/_rels/document.xml.rels"] = _rels(rels)
    return package("docx", parts, title=title, extra_ct=extra_ct, **kw)  # type: ignore[arg-type]


# ------------------------------------------------------------------ XLSX
def xlsx(
    sheets: Sequence[tuple[str, Sequence[Sequence[object]]]], *, title: str = "Workbook", **kw: object
) -> bytes:
    """Cells: str (shared string), int/float (number), bool, ("=", formula, cached) or None."""
    shared: list[str] = []
    parts: dict[str, str | bytes] = {}
    sheet_entries = []
    rels = []
    for si, (name, rows) in enumerate(sheets, start=1):
        xrows = []
        for ri, row in enumerate(rows, start=1):
            cells = []
            for ci, val in enumerate(row):
                ref = f"{chr(65 + ci)}{ri}"
                if val is None:
                    continue
                if isinstance(val, tuple) and val and val[0] == "=":
                    cached = "" if val[2] is None else f"<v>{val[2]}</v>"
                    cells.append(f'<c r="{ref}"><f>{escape(str(val[1]))}</f>{cached}</c>')
                elif isinstance(val, bool):
                    cells.append(f'<c r="{ref}" t="b"><v>{int(val)}</v></c>')
                elif isinstance(val, (int, float)):
                    cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                else:
                    shared.append(str(val))
                    cells.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
            xrows.append(f'<row r="{ri}">{"".join(cells)}</row>')
        parts[f"xl/worksheets/sheet{si}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{S_NS}"><sheetData>'
            f"{''.join(xrows)}</sheetData></worksheet>"
        )
        sheet_entries.append(f'<sheet name="{escape(name)}" sheetId="{si}" r:id="rId{si}"/>')
        rels.append((f"rId{si}", "worksheet", f"worksheets/sheet{si}.xml", False))
    parts["xl/sharedStrings.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{S_NS}">'
        + "".join(f"<si><t>{escape(s)}</t></si>" for s in shared)
        + "</sst>"
    )
    rels.append(("rIdSS", "sharedStrings", "sharedStrings.xml", False))
    parts["xl/workbook.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{S_NS}" xmlns:r="{R_NS}">'
        f"<sheets>{''.join(sheet_entries)}</sheets></workbook>"
    )
    parts["xl/_rels/workbook.xml.rels"] = _rels(rels)
    return package("xlsx", parts, title=title, **kw)  # type: ignore[arg-type]


# ------------------------------------------------------------------ PPTX
def pptx(slides: Sequence[Sequence[str]], *, title: str = "Deck", **kw: object) -> bytes:
    parts: dict[str, str | bytes] = {}
    ids = []
    rels = []
    for i, lines in enumerate(slides, start=1):
        paras = "".join(f"<a:p><a:r><a:t>{escape(t)}</a:t></a:r></a:p>" for t in lines)
        parts[f"ppt/slides/slide{i}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><p:sld xmlns:p="{P_NS}" xmlns:a="{A_NS}">'
            f"<p:cSld><p:spTree><p:sp><p:txBody>{paras}</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
        )
        ids.append(f'<p:sldId id="{255 + i}" r:id="rId{i}"/>')
        rels.append((f"rId{i}", "slide", f"slides/slide{i}.xml", False))
    parts["ppt/presentation.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><p:presentation xmlns:p="{P_NS}" xmlns:r="{R_NS}">'
        f"<p:sldIdLst>{''.join(ids)}</p:sldIdLst></p:presentation>"
    )
    parts["ppt/_rels/presentation.xml.rels"] = _rels(rels)
    return package("pptx", parts, title=title, **kw)  # type: ignore[arg-type]


# ------------------------------------------------------------------ hostile containers
def zip_bomb_docx(mb: int = 200) -> bytes:
    """A DOCX whose document part inflates to ``mb`` MiB of spaces (ratio of about 1000:1)."""
    big = b'<?xml version="1.0"?><w:document xmlns:w="' + W_NS.encode() + b'"><w:body>' + b" " * (mb << 20)
    return package("docx", {"word/document.xml": big + b"</w:body></w:document>"})


def billion_laughs_docx() -> bytes:
    doc = (
        '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">'
        '<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;">]>'
        f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>&lol3;</w:t></w:r></w:p></w:body></w:document>'
    )
    return package("docx", {"word/document.xml": doc})


def external_entity_docx() -> bytes:
    doc = (
        '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>&xxe;</w:t></w:r></w:p></w:body></w:document>'
    )
    return package("docx", {"word/document.xml": doc})


def raw_zip(entries: Sequence[tuple[str, bytes]], *, encrypt_flag: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    data = bytearray(buf.getvalue())
    if encrypt_flag:  # set the "encrypted" general-purpose flag on every header
        for sig in (b"PK\x03\x04", b"PK\x01\x02"):
            i = data.find(sig)
            while i != -1:
                off = 6 if sig == b"PK\x03\x04" else 8
                data[i + off] |= 0x01
                i = data.find(sig, i + 4)
    return bytes(data)
