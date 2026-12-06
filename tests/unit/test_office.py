"""Static OOXML extraction: DOCX, XLSX, PPTX (ADR-0023, V04 §23, §26).

In-process here (standard library only). In the server it runs only in isolated workers;
``tests/security/test_office_isolation.py`` covers that path.
"""

from __future__ import annotations

import time

import pytest

from dre.evidence.documents import DocumentRejected
from dre.evidence.office import extract_office_sync
from tests.officegen import (
    billion_laughs_docx,
    docx,
    external_entity_docx,
    package,
    pptx,
    raw_zip,
    xlsx,
    zip_bomb_docx,
)

REPORT = [
    ("title", "Quillon Annual Report"),
    ("p", "Revenue grew 12% in 2025."),
    ("h1", "Memory"),
    ("p", "Release 4.2 cut peak memory by 18% compared with 4.1.[1]"),
    ("table", [["Release", "Peak memory"], ["4.1", "512 MiB"], ["4.2", "420 MiB"]]),
    ("h1", "Compatibility"),
    ("p", "Release 4.2 does not support the v1 on-disk format."),
]


def _rej(kind: str, data: bytes, **lim: int) -> str:
    with pytest.raises(DocumentRejected) as ei:
        extract_office_sync(kind, data, lim or None)
    return ei.value.kind


def test_docx_sections_tables_footnotes_and_metadata() -> None:
    out = extract_office_sync(
        "docx", docx(REPORT, title="Quillon Annual Report", footnotes=["Reference workload only."])
    )
    parts = dict(out["parts"])
    assert list(parts) == ["section=1", "section=2", "section=3", "section=4"]
    assert "Revenue grew 12% in 2025." in parts["section=1"]
    assert "| 4.2 | 420 MiB |" in parts["section=2"]  # table row with value and unit
    assert "does not support the v1 on-disk format" in parts["section=3"]  # negation kept
    assert "[footnote 1] Reference workload only." in parts["section=4"]
    assert out["title"] == "Quillon Annual Report" and out["date"].startswith("2025-06-03")
    assert not out["truncated"] and out["parts_total"] == 4


def test_docx_active_content_is_not_read_followed_or_run() -> None:
    data = docx(
        REPORT,
        remote_template="https://attacker.example/template.dotm",
        external_link="https://attacker.example/link",
        field_code='INCLUDETEXT "https://attacker.example/FIELDMARK"',
        deleted_text="DELETEDMARK",
    )
    text = "\n".join(t for _, t in extract_office_sync("docx", data)["parts"])
    assert "Release 4.2" in text
    for marker in ("attacker.example", "FIELDMARK", "DELETEDMARK", "template"):
        assert marker not in text


def test_xlsx_values_cells_sheets_and_formulas_are_distinguished() -> None:
    data = xlsx(
        [
            (
                "Q3 Budget",
                [
                    ["Item", "Cost (EUR)"],
                    ["Servers", 1200],
                    ["Licences", 300.5],
                    ["Total", ("=", "SUM(B2:B3)", 1500.5)],
                    ["Forecast", ("=", "B4*1.1", None)],
                    ["Approved", True],
                ],
            ),
            ("Notes", [["Figures exclude VAT."]]),
        ]
    )
    parts = dict(extract_office_sync("xlsx", data)["parts"])
    assert list(parts) == ["sheet=Q3%20Budget", "sheet=Notes"]  # sheet locators, percent-encoded
    budget = parts["sheet=Q3%20Budget"]
    assert "| A2 Servers | B2 1200 |" in budget and "B3 300.5" in budget  # cell references kept
    # a stored formula result is labelled as cached, never presented as recalculated
    assert "B4 1500.5 (cached result of =SUM(B2:B3); not recalculated)" in budget
    assert "B5 (formula =B4*1.1; no stored value)" in budget
    assert "B6 TRUE" in budget
    assert "Figures exclude VAT." in parts["sheet=Notes"]


def test_pptx_slides_in_presentation_order() -> None:
    out = extract_office_sync(
        "pptx", pptx([["Roadmap", "Release 4.3 is planned for Q4 2025."], ["Risks", "No v1 support."]])
    )
    assert out["parts"] == [
        ("slide=1", "Roadmap\nRelease 4.3 is planned for Q4 2025."),
        ("slide=2", "Risks\nNo v1 support."),
    ]


@pytest.mark.parametrize(
    ("kind", "make", "expected"),
    [
        ("docx", lambda: zip_bomb_docx(200), "archive_limits"),  # ratio and size checked before inflating
        ("docx", billion_laughs_docx, "unsafe_xml"),
        ("docx", external_entity_docx, "unsafe_xml"),
        ("docx", lambda: raw_zip([("[Content_Types].xml", b"<x/>"), ("../../evil", b"x")]), "unsafe_path"),
        ("docx", lambda: raw_zip([("[Content_Types].xml", b"<x/>"), ("C:/evil", b"x")]), "unsafe_path"),
        ("docx", lambda: raw_zip([("[Content_Types].xml", b"<x/>"), ("a\\..\\evil", b"x")]), "unsafe_path"),
        (
            "docx",
            lambda: raw_zip([("[Content_Types].xml", b"<x/>"), ("a.xml", b"x")], encrypt_flag=True),
            "encrypted",
        ),
        ("docx", lambda: raw_zip([(f"f{i}.xml", b"x") for i in range(2100)]), "archive_limits"),
        (
            "docx",
            lambda: raw_zip([("word/document.xml", b"<x/>")]),
            "malformed_container",
        ),  # no content types
        (
            "docx",
            lambda: package(
                "docx", {"word/document.xml": "<x/>"}, zip_entries=[("word/vbaProject.bin", b"\0")]
            ),
            "macro_enabled",
        ),
        (
            "docx",
            lambda: package(
                "docx",
                {"word/document.xml": "<x/>"},
                main_ct="application/vnd.ms-word.document.macroEnabled.main+xml",
            ),
            "macro_enabled",
        ),
        ("xlsx", lambda: docx(REPORT), "signature_mismatch"),  # a DOCX served as XLSX
        ("docx", lambda: b"PK\x03\x04truncated", "malformed_container"),
        ("docx", lambda: b"\xd0\xcf\x11\xe0legacy", "signature_mismatch"),
        ("pptx", lambda: pptx([[], []]), "no_text"),
        ("docm", lambda: docx(REPORT), "unsupported_type"),
    ],
    ids=[
        "zip_bomb",
        "billion_laughs",
        "external_entity",
        "traversal",
        "drive_path",
        "backslash",
        "encrypted_entry",
        "too_many_entries",
        "no_content_types",
        "vba_project",
        "macro_content_type",
        "docx_as_xlsx",
        "truncated_zip",
        "ole2",
        "empty_slides",
        "unknown_kind",
    ],
)
def test_hostile_or_unsupported_containers_are_rejected(kind: str, make: object, expected: str) -> None:
    t0 = time.perf_counter()
    assert _rej(kind, make()) == expected  # type: ignore[operator]
    assert time.perf_counter() - t0 < 5


def test_nested_archives_and_embeddings_are_never_opened() -> None:
    inner = docx([("p", "NESTEDMARK inside an embedded document")])
    data = docx(REPORT, zip_entries=[("word/embeddings/oleObject1.bin", inner), ("word/media/x.zip", inner)])
    text = "\n".join(t for _, t in extract_office_sync("docx", data)["parts"])
    assert "Release 4.2" in text and "NESTEDMARK" not in text


def test_caps_give_disclosed_partial_extraction() -> None:
    deck = pptx([[f"Slide {i} text with the value {i} units."] for i in range(1, 31)])
    out = extract_office_sync("pptx", deck, {"max_parts": 5})
    assert out["truncated"] and len(out["parts"]) == 5 and out["parts_total"] == 30
    out = extract_office_sync("pptx", deck, {"max_chars": 200})
    assert out["truncated"] and sum(len(t) for _, t in out["parts"]) <= 200
    sheet = xlsx([("Big", [[f"r{r}c{c}" for c in range(10)] for r in range(100)])])
    out = extract_office_sync("xlsx", sheet, {"max_cells": 150})
    assert out["truncated"]
    assert "r20c0" not in out["parts"][0][1]


def test_per_entry_size_is_enforced_on_actual_bytes() -> None:
    big = docx([("p", "x" * 300_000)])
    assert _rej("docx", big, max_entry_bytes=100_000) == "archive_limits"
