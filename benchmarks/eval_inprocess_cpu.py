"""Worst-case CPU of the in-process stages at maximum inputs (REQ-BUD-004, ADR-0026, V05 §18).

The strict profile bounds parsing CPU in kernel-supervised workers. The stages that stay in the
service process are only checked cooperatively:

- candidate ranking;
- passage scoring and selection;
- deduplication and syndication;
- coverage assessment;
- compression, finalization and JSON serialization.

This benchmark measures the worst case of those stages, so that a whole-request bound can be
stated.

Worst-case construction (largest inputs the contracts and the deep profile admit):

- deep mode, 3 rounds, 20 page fetches (the source target is raised to 20 so that every
  fetchable page is analysed), ``max_evidence_tokens`` at the admin ceiling, 20 required
  facts, and an objective at the 8192-character contract limit;
- every fetched page yields ``max_parse_chars`` (2,000,000) of text. The text is mostly unique
  sentences that all contain query and fact terms, so scoring cannot skip them. One page in four
  is a near-duplicate of the previous one, to load deduplication and syndication detection.

Extraction is replaced by precomputed documents: that work runs in workers or threads, not in
the service thread. Only CPU of the main (event-loop) thread is measured, with
``time.thread_time``, across ``research()`` plus packet serialization.

    python benchmarks/eval_inprocess_cpu.py --runs 3 --out benchmarks/reports/inprocess_cpu
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from unittest import mock

import anyio
import anyio.lowlevel

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.config.settings import load_settings  # noqa: E402
from dre.evidence.extraction import ExtractedDocument, passage_hash, segment  # noqa: E402
from dre.orchestration import engine as engine_mod  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

N_DOCS = 24  # more candidates than the deep profile's 20 page fetches
FACTS = [f"fact{i} quillon release metric{i}" for i in range(20)]
WORDS = [
    "quillon", "release", "version", "schema", "latency", "throughput", "benchmark", "storage",
    "engine", "migration", "replica", "cluster", "index", "planner", "vacuum", "checkpoint",
]  # fmt: skip


def _objective() -> str:
    base = "When was Quillon 4.2 released and what changed in "
    tail = " ".join(f"{WORDS[i % len(WORDS)]}{i}" for i in range(2000))
    return (base + tail)[:8192]


def _page_text(doc: int, max_chars: int) -> str:
    """Mostly unique sentences, each with query and fact terms; doc % 4 == 1 copies doc - 1."""
    src = doc - 1 if doc % 4 == 1 else doc
    out: list[str] = []
    n = 0
    i = 0
    while n < max_chars:
        f = i % len(FACTS)
        s = (
            f"In {2020 + i % 7} the {WORDS[i % 16]} team of document {src} measured {FACTS[f]} at "
            f"{(src * 7919 + i * 104729) % 100000} units while {WORDS[(i * 5) % 16]}{i} changed "
            f"{WORDS[(i * 3) % 16]} behaviour for quillon release {i}. "
        )
        out.append(s)
        n += len(s)
        i += 1
    return "".join(out)[:max_chars]


def build_corpus(root: Path, max_chars: int) -> dict[str, ExtractedDocument]:
    docs = []
    extracted: dict[str, ExtractedDocument] = {}
    for d in range(N_DOCS):
        url = f"https://site{d % 12}.example/quillon/{d}"
        (root / f"{d}.html").write_text(f"<html><body><p>quillon release {d}</p></body></html>")
        docs.append(
            {
                "url": url,
                "title": f"Quillon 4.2 release notes {d}",
                "file": f"{d}.html",
                "snippet": "Quillon 4.2 release " + " ".join(FACTS[:5]),
                "published_at": f"2025-06-{1 + d % 28:02d}T00:00:00Z",
            }
        )
        text = _page_text(d, max_chars)
        extracted[url] = ExtractedDocument(
            url=url,
            title=f"Quillon 4.2 release notes {d}",
            text=text,
            published_at=None,
            content_hash=passage_hash(text),
            passages=segment(text, min_chars=40, max_chars=1200),
        )
    (root / "index.json").write_text(
        json.dumps({"reference_time": "2026-01-01T00:00:00Z", "documents": docs})
    )
    return extracted


async def measure(runs: int = 3, max_chars: int | None = None) -> dict[str, Any]:
    settings = load_settings(REPO / "config")
    deep = settings.budgets.profiles["deep"]
    # worst case: every page the deep profile may fetch is analysed (shipped target is 12 sources;
    # duplicates and later rounds can bring the analysed count up to page_fetches)
    settings.budgets.profiles["deep"] = deep.model_copy(update={"target_sources_max": deep.page_fetches})
    max_chars = max_chars or settings.security.max_parse_chars
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        extracted = build_corpus(root, max_chars)

        async def fake_extract(raw: str, *, url: str, **_: Any) -> ExtractedDocument:
            base = url.split("#", 1)[0]
            await anyio.lowlevel.checkpoint()
            return extracted[base]

        req = {
            "objective": _objective(),
            "mode": "deep",
            "required_facts": FACTS,
            "max_evidence_tokens": settings.budgets.admin_ceilings.max_evidence_tokens,
        }
        samples: list[dict[str, Any]] = []
        with mock.patch.object(engine_mod, "extract_document", fake_extract):
            for _ in range(runs):
                eng = create_engine(settings, backend="fixture", fixture_dir=root)
                diag: dict[str, int] = {}
                t_cpu, t_wall = time.thread_time(), time.perf_counter()
                packet = await eng.research(req, diagnostics=diag)
                body = packet.model_dump_json()
                cpu_ms = (time.thread_time() - t_cpu) * 1000
                wall_ms = (time.perf_counter() - t_wall) * 1000
                await eng.aclose()
                samples.append(
                    {
                        "main_thread_cpu_ms": round(cpu_ms, 1),
                        "wall_ms": round(wall_ms, 1),
                        "status": packet.status,
                        "pages_fetched": packet.metrics.pages_fetched,
                        "documents": diag.get("documents"),
                        "evidence": len(packet.evidence),
                        "packet_bytes": len(body),
                        "cpu_ms_request": diag.get("cpu_ms_request"),
                    }
                )
    cpu = [s["main_thread_cpu_ms"] for s in samples]
    return {
        "benchmark": "inprocess_cpu",
        "inputs": {
            "mode": "deep",
            "page_fetches": deep.page_fetches,
            "analysed_chars_cap": settings.defaults.max_analyzed_chars_per_document,
            "chars_per_page": max_chars,
            "required_facts": len(FACTS),
            "objective_chars": len(_objective()),
            "passages_per_page": len(next(iter(extracted.values())).passages),
        },
        "runs": samples,
        "max_cpu_ms": max(cpu),
        "median_cpu_ms": statistics.median(cpu),
        "python": sys.version.split()[0],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    rep = anyio.run(measure, args.runs)
    text = json.dumps(rep, indent=2)
    print(text)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "inprocess_cpu.json").write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
