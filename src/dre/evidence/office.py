"""Static text from modern Office documents: DOCX, XLSX, PPTX (ADR-0023; V04 §23).

Runs **only inside an isolated extraction worker** (ADR-0021) and uses the standard library
only (``zipfile``, expat via ``xml.etree``).

The ZIP container is checked **before anything is decompressed**:

- entry count, per-entry and total uncompressed size, and compression ratio;
- path traversal, duplicate names and encrypted entries;
- that it is an OOXML package, with no macro project.

Each member is then read with its actual size bounded. XML with a DTD or entity declaration is
refused, so entity expansion and external entities cannot happen.

Nothing in the document is executed, evaluated or followed:

- no macros or VBA (macro-enabled packages are refused);
- no embedded objects or nested archives (never opened);
- no external relationships or remote templates (never resolved);
- no field codes (not read);
- no formulas: the stored cell value is reported, labelled as a cached formula result that DRE
  has not recalculated.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
import zlib
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree as ET  # nosec B405

from dre.evidence.documents import DocumentRejected

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_REL_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_DC_TITLE = "{http://purl.org/dc/elements/1.1/}title"
_DC_MODIFIED = "{http://purl.org/dc/terms/}modified"
_MAIN_SUFFIX = {"docx": "document.main+xml", "xlsx": "sheet.main+xml", "pptx": "presentation.main+xml"}
_WS = re.compile(r"[ \t ]+")

DEFAULT_LIMITS = {
    "max_chars": 1_000_000,
    "max_entries": 2000,
    "max_total_bytes": 50_000_000,
    "max_entry_bytes": 20_000_000,
    "max_ratio": 100,
    "max_parts": 500,
    "max_cells": 200_000,
}


def _clean(s: str) -> str:
    return _WS.sub(" ", s).strip()


class _Package:
    """A pre-checked OOXML package. Every read is bounded by actual (not declared) size."""

    def __init__(self, data: bytes, lim: dict[str, int]) -> None:
        if not data.startswith(b"PK\x03\x04"):
            raise DocumentRejected("signature_mismatch")
        try:
            self.zf = zipfile.ZipFile(io.BytesIO(data))
            infos = self.zf.infolist()
        except (zipfile.BadZipFile, ValueError, OSError, NotImplementedError) as exc:
            # NotImplementedError: an unsupported "version needed" in the directory (REG-032)
            raise DocumentRejected("malformed_container") from exc
        self.lim = lim
        if len(infos) > lim["max_entries"]:
            raise DocumentRejected("archive_limits")
        self.names: dict[str, zipfile.ZipInfo] = {}
        total = 0
        for i in infos:
            n = i.filename
            parts = n.split("/")
            if (
                n.startswith("/")
                or "\\" in n
                or ".." in parts
                or ":" in n
                or "\x00" in n
                or n in self.names  # duplicate names are ambiguous
            ):
                raise DocumentRejected("unsafe_path")
            if i.flag_bits & 0x1:
                raise DocumentRejected("encrypted")
            if i.file_size > lim["max_entry_bytes"]:
                raise DocumentRejected("archive_limits")
            if i.file_size > 1_000_000 and i.file_size > lim["max_ratio"] * max(1, i.compress_size):
                raise DocumentRejected("archive_limits")  # compression-ratio (zip bomb) guard
            total += i.file_size
            self.names[n] = i
        if total > lim["max_total_bytes"]:
            raise DocumentRejected("archive_limits")
        if "[Content_Types].xml" not in self.names:
            raise DocumentRejected("malformed_container")
        if any(n.casefold().endswith("vbaproject.bin") for n in self.names):
            raise DocumentRejected("macro_enabled")
        self.read_total = 0

    def read(self, name: str) -> bytes | None:
        info = self.names.get(name)
        if info is None:
            return None
        cap = self.lim["max_entry_bytes"]
        try:
            with self.zf.open(info) as fh:
                data = fh.read(cap + 1)
        except (
            zipfile.BadZipFile,
            ValueError,
            OSError,
            EOFError,
            RuntimeError,  # includes NotImplementedError: unsupported ZIP version or method
            zlib.error,  # corrupt deflate stream (REG-032)
        ) as exc:
            raise DocumentRejected("malformed_container") from exc
        self.read_total += len(data)
        if len(data) > cap or self.read_total > self.lim["max_total_bytes"]:
            raise DocumentRejected("archive_limits")
        return data

    def xml(self, name: str) -> ET.Element | None:
        data = self.read(name)
        if data is None:
            return None
        head = data[:4096].upper()
        if b"<!DOCTYPE" in head or b"<!ENTITY" in data.upper():
            raise DocumentRejected("unsafe_xml")
        try:
            # no DTD or entity declarations (checked above), so no expansion or external entities
            return ET.fromstring(data)  # noqa: S314  # nosec B314
        except (
            ET.ParseError,
            LookupError,
            ValueError,
        ) as exc:  # LookupError: unknown declared encoding (REG-032)
            raise DocumentRejected("malformed_container") from exc

    def rels(self, part: str) -> dict[str, tuple[str, str]]:
        """Internal relationships of ``part``: id -> (type suffix, package path). External
        targets (``TargetMode="External"``: links, remote templates, images) are dropped."""
        d, _, base = part.rpartition("/")
        root = self.xml(f"{d}/_rels/{base}.rels" if d else f"_rels/{base}.rels")
        out: dict[str, tuple[str, str]] = {}
        if root is None:
            return out
        for r in root.iter(f"{_PR}Relationship"):
            if (r.get("TargetMode") or "").casefold() == "external":
                continue
            target = r.get("Target") or ""
            path = target[1:] if target.startswith("/") else posixpath.normpath(posixpath.join(d, target))
            if path.startswith("../") or path == "..":
                continue
            rtype = (r.get("Type") or "").rsplit("/", 1)[-1]
            out[r.get("Id") or ""] = (rtype, path)
        return out

    def main_part(self, kind: str) -> str:
        ct = self.xml("[Content_Types].xml")
        types = " ".join((o.get("ContentType") or "") for o in (ct.iter() if ct is not None else []))
        if "macroEnabled" in types:
            raise DocumentRejected("macro_enabled")
        for _rid, (rtype, path) in self.rels("").items():
            if rtype == "officeDocument" and path in self.names:
                if _MAIN_SUFFIX[kind] not in types:
                    raise DocumentRejected("signature_mismatch")  # e.g. an XLSX served as DOCX
                return path
        raise DocumentRejected("malformed_container")

    def core(self) -> tuple[str, str | None]:
        for _rid, (rtype, path) in self.rels("").items():
            if rtype == "core-properties":
                root = self.xml(path)
                if root is None:
                    break
                title = _clean("".join(root.findtext(_DC_TITLE) or ""))[:512]
                modified = (root.findtext(_DC_MODIFIED) or "").strip()[:64] or None
                return title, modified
        return "", None


class _Out:
    def __init__(self, lim: dict[str, int]) -> None:
        self.lim = lim
        self.parts: list[tuple[str, str]] = []
        self.used = 0
        self.truncated = False

    def add(self, loc: str, lines: list[str]) -> bool:
        """Add one part; False once the character cap is reached (the part is cut at a line)."""
        text = "\n".join(ln for ln in lines if ln)
        if not text:
            return True
        room = self.lim["max_chars"] - self.used
        if len(text) > room:
            self.truncated = True
            text = text[: max(0, room)].rsplit("\n", 1)[0]
            if text:
                self.parts.append((loc, text))
            return False
        self.parts.append((loc, text))
        self.used += len(text) + 2
        return True


def _wtext(el: ET.Element) -> str:
    """Visible run text of a Word element: deleted text and field instructions are skipped."""
    out: list[str] = []
    for node in el.iter():
        if node.tag == f"{_W}t" and node.text:
            out.append(node.text)
        elif node.tag in (f"{_W}tab", f"{_W}br", f"{_W}cr"):
            out.append(" ")
    return _clean("".join(out))


def _docx(pkg: _Package, main: str, out: _Out) -> int:
    root = pkg.xml(main)
    body = root.find(f"{_W}body") if root is not None else None
    if body is None:
        raise DocumentRejected("malformed_container")
    sections: list[list[str]] = [[]]
    for el in body:
        if el.tag == f"{_W}p":
            style = el.find(f"{_W}pPr/{_W}pStyle")
            sval = (style.get(f"{_W}val") or "").casefold() if style is not None else ""
            text = _wtext(el)
            if (sval.startswith("heading") or sval == "title") and sections[-1]:
                sections.append([])
            if text:
                sections[-1].append(text)
        elif el.tag == f"{_W}tbl":
            for tr in el.iter(f"{_W}tr"):
                cells = [_wtext(tc) for tc in tr.findall(f"{_W}tc")]
                if any(cells):
                    sections[-1].append("| " + " | ".join(cells) + " |")
    notes: list[str] = []
    for _rid, (rtype, path) in pkg.rels(main).items():
        if rtype in ("footnotes", "endnotes"):
            froot = pkg.xml(path)
            for fn in froot.iter() if froot is not None else []:
                if fn.tag in (f"{_W}footnote", f"{_W}endnote"):
                    fid = fn.get(f"{_W}id") or ""
                    if fid.lstrip("-").isdigit() and int(fid) > 0:
                        t = _wtext(fn)
                        if t:
                            notes.append(f"[{rtype[:-1]} {fid}] {t}")
    if notes:
        sections.append(["Notes", *notes])
    sections = [s for s in sections if s]
    for i, lines in enumerate(sections[: pkg.lim["max_parts"]]):
        if not out.add(f"section={i + 1}", lines):
            return len(sections)
    out.truncated |= len(sections) > pkg.lim["max_parts"]
    return len(sections)


def _xlsx(pkg: _Package, main: str, out: _Out) -> int:
    wb = pkg.xml(main)
    rels = pkg.rels(main)
    shared: list[str] = []
    for _rid, (rtype, path) in rels.items():
        if rtype == "sharedStrings":
            sst = pkg.xml(path)
            for si in sst.iter(f"{_S}si") if sst is not None else []:
                shared.append(_clean("".join(t.text or "" for t in si.iter(f"{_S}t"))))
    sheets_el = wb.find(f"{_S}sheets") if wb is not None else None
    sheets = list(sheets_el) if sheets_el is not None else []
    cells_used = 0
    for sh in sheets[: pkg.lim["max_parts"]]:
        name = (sh.get("name") or "Sheet")[:100]
        target = rels.get(sh.get(f"{_R}id") or "")
        if target is None or target[0] != "worksheet":
            continue  # chart sheets and dialog sheets carry no cell values
        root = pkg.xml(target[1])
        lines = [f"Sheet: {name}"]
        for row in root.iter(f"{_S}row") if root is not None else []:
            cells: list[str] = []
            for c in row.findall(f"{_S}c"):
                cells_used += 1
                if cells_used > pkg.lim["max_cells"]:
                    out.truncated = True
                    break
                ref = c.get("r") or ""
                t = c.get("t")
                v = c.findtext(f"{_S}v")
                if t == "s" and v is not None and v.strip().isdigit() and int(v) < len(shared):
                    value = shared[int(v)]
                elif t == "inlineStr":
                    is_ = c.find(f"{_S}is")
                    value = (
                        _clean("".join(x.text or "" for x in is_.iter(f"{_S}t"))) if is_ is not None else ""
                    )
                elif t == "b":
                    value = "TRUE" if (v or "").strip() == "1" else "FALSE"
                else:
                    value = _clean(v or "")
                f = c.find(f"{_S}f")
                if f is not None:
                    formula = _clean(f.text or "") or "(shared formula)"
                    if value:
                        cells.append(f"{ref} {value} (cached result of ={formula}; not recalculated)")
                    else:
                        cells.append(f"{ref} (formula ={formula}; no stored value)")
                elif value:
                    cells.append(f"{ref} {value}")
            if cells:
                lines.append("| " + " | ".join(cells) + " |")
            if cells_used > pkg.lim["max_cells"]:
                break
        if len(lines) > 1 and not out.add("sheet=" + quote(name, safe="")[:200], lines):
            break
        if cells_used > pkg.lim["max_cells"]:
            break
    out.truncated |= len(sheets) > pkg.lim["max_parts"]
    return len(sheets)


def _pptx(pkg: _Package, main: str, out: _Out) -> int:
    pres = pkg.xml(main)
    rels = pkg.rels(main)
    lst = pres.find(f"{_P}sldIdLst") if pres is not None else None
    slides = list(lst) if lst is not None else []
    for i, sld in enumerate(slides[: pkg.lim["max_parts"]]):
        target = rels.get(sld.get(f"{_R}id") or "")
        if target is None:
            continue
        root = pkg.xml(target[1])
        lines = [
            _clean("".join(t.text or "" for t in para.iter(f"{_A}t")))
            for para in (root.iter(f"{_A}p") if root is not None else [])
        ]
        if not out.add(f"slide={i + 1}", lines):
            break
    out.truncated |= len(slides) > pkg.lim["max_parts"]
    return len(slides)


def extract_office_sync(kind: str, data: bytes, limits: dict[str, int] | None = None) -> dict[str, Any]:
    """Text of a DOCX, XLSX or PPTX, by part. Raises :class:`DocumentRejected` for documents
    that are not extracted (unsafe, malformed, encrypted, macro-enabled, over limits, no text)."""
    if kind not in _MAIN_SUFFIX:
        raise DocumentRejected("unsupported_type")
    lim = {**DEFAULT_LIMITS, **(limits or {})}
    pkg = _Package(data, lim)
    main = pkg.main_part(kind)
    out = _Out(lim)
    total = {"docx": _docx, "xlsx": _xlsx, "pptx": _pptx}[kind](pkg, main, out)
    if not out.parts:
        raise DocumentRejected("no_text")
    title, modified = pkg.core()
    return {
        "parts": out.parts,
        "title": title,
        "date": modified,
        "parts_total": total,
        "parts_read": min(total, len(out.parts)) if out.truncated else total,
        "truncated": out.truncated,
    }
