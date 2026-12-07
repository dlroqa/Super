"""Opt-in PDF extraction in isolated workers (ADR-0022; V04 §22, §26, §27).

Generated documents only (``tests/pdfgen.py``): no third-party corpus. Measures, on one runner:

- extraction correctness: every planted fact (a number with its unit) is found verbatim, on
  the page it was written on (page attribution), in the passages the engine would use;
- cost: per-document latency p50/p95, pages per second, worker CPU per page, worker peak RSS,
  and the same text as HTML through the isolated HTML path for comparison;
- containment: hostile documents (decompression bomb, truncation, garbage, encryption, image-only,
  active content, page and output caps) end as the expected explicit outcome, and the pool keeps
  serving afterwards.

Usage: python benchmarks/eval_documents.py [--reps N] [--out DIR]
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))
sys.path.insert(0, str(REPO))

from run_benchmarks import git_commit, max_rss_mb, pct  # noqa: E402
from tests.pdfgen import bomb_pdf, build_pdf, many_pages_pdf, report_pdf  # noqa: E402

from dre import __version__  # noqa: E402
from dre.evidence.extraction import (  # noqa: E402
    ExtractionFailed,
    ExtractionTimeout,
    PdfLimits,
    extract_document,
)
from dre.isolation.limits import capabilities  # noqa: E402
from dre.isolation.pool import WorkerPool  # noqa: E402

N_DOCS = 24
FILLER = (
    "This section describes the measurement setup, the hardware and the workload mix used "
    "throughout the study; it contains no headline result."
)


def corpus() -> list[dict[str, Any]]:
    """24 reports of 2-8 pages; one fact (value plus unit) planted on a known page each."""
    docs = []
    units = ["ms", "MiB", "requests per second", "%", "GB", "kWh"]
    for i in range(N_DOCS):
        n_pages = 2 + i % 7
        fact_page = 1 + (i * 5) % n_pages
        value = f"{(i + 1) * 3.25:.2f}"
        unit = units[i % len(units)]
        fact = f"Component C-{i:02d} measured {value} {unit} under load profile L{i % 4}."
        pages = []
        for p in range(1, n_pages + 1):
            lines = [f"Report R-{i:02d}, page {p}", FILLER, FILLER]
            if p == fact_page:
                lines.insert(1, fact)
            pages.append(lines)
        docs.append(
            {
                "id": f"r{i:02d}",
                "pdf": build_pdf(pages, title=f"Report R-{i:02d}"),
                "fact": fact,
                "page": fact_page,
                "pages": n_pages,
                "html": _html(pages, f"Report R-{i:02d}"),
            }
        )
    return docs


def _html(pages: list[list[str]], title: str) -> str:
    body = "".join("<section>" + "".join(f"<p>{ln}</p>" for ln in lines) + "</section>" for lines in pages)
    return f"<html><head><title>{title}</title></head><body><article>{body}</article></body></html>"


def _encrypted() -> bytes:
    import pypdf

    w = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(report_pdf())))
    w.encrypt(user_password="secret", owner_password="owner", algorithm="RC4-128")
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def hostile() -> list[tuple[str, bytes, set[str], dict[str, int]]]:
    """(id, bytes, acceptable outcomes, PdfLimits overrides)."""
    return [
        (
            "bomb_200mib",
            bomb_pdf(200),
            {"parse_error", "memory_limit", "cpu_limit"},
            {"max_stream_bytes": 5_000_000},
        ),
        ("truncated", report_pdf()[:300], {"parse_error"}, {}),
        ("garbage_after_header", b"%PDF-1.7\n" + b"\x00garbage " * 200, {"parse_error"}, {}),
        ("not_a_pdf", b"<html><body>served as application/pdf</body></html>", {"signature_mismatch"}, {}),
        ("encrypted", _encrypted(), {"encrypted"}, {}),
        ("image_only", build_pdf([[], [], []]), {"no_text_layer"}, {}),
        (
            "active_content",
            report_pdf(
                javascript="app.alert('JSMARKER')",
                embedded_file=b"EMBEDMARKER",
                link_uri="https://attacker.example/",
                launch="calc.exe",
            ),
            {"ok_clean"},
            {},
        ),
        ("page_cap", many_pages_pdf(400), {"ok_partial"}, {"max_pages": 50}),
        ("output_cap", many_pages_pdf(300), {"output_too_large", "ok_partial"}, {"max_chars": 1_000_000}),
    ]


async def _extract(pool: WorkerPool, kind: str, data: bytes | str, url: str, limits: PdfLimits) -> Any:
    return await extract_document(
        data if isinstance(data, str) else "",
        url=url,
        content_type="application/pdf" if kind == "pdf" else "text/html",
        max_parse_chars=2_000_000,
        min_passage_chars=20,
        max_passage_chars=1200,
        timeout_s=30,
        pool=pool,
        body=data if isinstance(data, bytes) else b"",
        pdf=limits,
        cpu_ms=None,
    )


def _vmhwm_mb(pids: list[int]) -> float | str:
    best = 0
    for pid in pids:
        try:
            for line in Path(f"/proc/{pid}/status").read_text().splitlines():
                if line.startswith("VmHWM:"):
                    best = max(best, int(line.split()[1]))
        except OSError:
            continue
    return round(best / 1024, 1) if best else "NOT MEASURED"


async def run(reps: int) -> dict[str, Any]:
    docs = corpus()
    pool = WorkerPool(size=2, memory_mb=768, max_docs_per_worker=10_000, max_output_chars=200_000)
    await pool.start(2)
    limits = PdfLimits()
    cases: list[dict[str, Any]] = []
    pdf_ms: list[float] = []
    html_ms: list[float] = []
    cpu_per_page: list[float] = []
    found = attributed = 0
    pages_total = 0
    for d in docs:
        ok_fact = ok_page = False
        for _ in range(reps):
            cpu: list[float] = []
            t0 = time.perf_counter()
            doc = await extract_document(
                "",
                url=f"https://r.example/{d['id']}.pdf",
                content_type="application/pdf",
                max_parse_chars=2_000_000,
                min_passage_chars=20,
                max_passage_chars=1200,
                timeout_s=30,
                pool=pool,
                body=d["pdf"],
                pdf=limits,
                cpu_ms=cpu,
            )
            pdf_ms.append((time.perf_counter() - t0) * 1000)
            cpu_per_page.append(sum(cpu) / d["pages"])
            hits = [p for p in (doc.passages if doc else []) if d["fact"] in p.text]
            ok_fact = bool(hits)
            ok_page = bool(hits) and all(p.page == d["page"] for p in hits)
            t1 = time.perf_counter()
            await _extract(pool, "html", d["html"], f"https://r.example/{d['id']}", limits)
            html_ms.append((time.perf_counter() - t1) * 1000)
        pages_total += d["pages"]
        found += ok_fact
        attributed += ok_page
        cases.append(
            {
                "objective": f"{d['id']}: fact on page {d['page']} of {d['pages']}",
                "status": "OK" if ok_fact and ok_page else "FAILED",
            }
        )
    rss = _vmhwm_mb(pool.live_pids)
    hostile_rows = []
    contained = 0
    for hid, data, expect, over in hostile():
        t0 = time.perf_counter()
        try:
            doc = await _extract(
                pool, "pdf", data, f"https://h.example/{hid}.pdf", PdfLimits(**{**vars(limits), **over})
            )
            text = doc.text if doc else ""
            if any(m in text for m in ("JSMARKER", "EMBEDMARKER", "attacker.example", "calc.exe")):
                outcome = "ok_leaked_active_content"
            else:
                outcome = "ok_partial" if doc is not None and doc.truncated else "ok_clean"
        except ExtractionFailed as exc:
            outcome = exc.kind
        except ExtractionTimeout:
            outcome = "wall_timeout"
        ms = (time.perf_counter() - t0) * 1000
        # the pool must still serve a normal document afterwards
        healthy = (
            await _extract(pool, "pdf", docs[0]["pdf"], "https://r.example/after.pdf", limits) is not None
        )
        good = outcome in expect and healthy
        contained += good
        hostile_rows.append(
            {
                "id": hid,
                "outcome": outcome,
                "expected": sorted(expect),
                "ms": round(ms, 1),
                "pool_healthy_after": healthy,
            }
        )
        cases.append({"objective": f"hostile:{hid}", "status": "OK" if good else "FAILED"})
    stats = dict(pool.stats)
    await pool.aclose()
    total_s = sum(pdf_ms) / 1000
    return {
        "benchmark": "documents_v1",
        "commit": git_commit(),
        "dre_version": __version__,
        "runner": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpus": __import__("os").cpu_count(),
        },
        "capabilities": capabilities().to_dict(),
        "parser": f"pypdf {__import__('pypdf').__version__}",
        "documents": len(docs),
        "reps": reps,
        "summary": {
            "fact_recall": round(found / len(docs), 3),
            "page_attribution_accuracy": round(attributed / len(docs), 3),
            "hostile_contained": round(contained / len(hostile_rows), 3),
            "pdf_ms_p50": round(pct(pdf_ms, 0.5), 2),
            "pdf_ms_p95": round(pct(pdf_ms, 0.95), 2),
            "same_text_html_ms_p50": round(pct(html_ms, 0.5), 2),
            "pages_per_s": round(pages_total * reps / total_s, 1) if total_s else 0,
            "worker_cpu_ms_per_page_p50": round(pct(cpu_per_page, 0.5), 3),
            "worker_peak_rss_mb_max": rss,
            "parent_peak_rss_mb": max_rss_mb(),
        },
        "hostile": hostile_rows,
        "pool_stats": stats,
        "cases": cases,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    lines = [
        "# PDF extraction benchmark (ADR-0022)",
        "",
        f"commit `{rep['commit']}`; {rep['runner']['platform']}, Python {rep['runner']['python']}, "
        f"{rep['runner']['cpus']} CPUs; {rep['parser']}; "
        f"{rep['documents']} generated reports x {rep['reps']} reps.",
        "",
        "| Metric | Value |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in rep["summary"].items()],
        "",
        "| Hostile document | Outcome | Expected | ms | Pool healthy after |",
        "|---|---|---|---:|---|",
        *[
            f"| {h['id']} | {h['outcome']} | {', '.join(h['expected'])} | {h['ms']} "
            f"| {h['pool_healthy_after']} |"
            for h in rep["hostile"]
        ],
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--out", type=Path, default=REPO / "benchmarks/reports/local/documents")
    a = ap.parse_args()
    rep = anyio.run(run, a.reps)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    (a.out / "report.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
