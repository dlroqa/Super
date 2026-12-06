"""Full versus compact representation on identical canonical evidence (ADR-0015, V03 §12-13).

No model inference. For each objective, the engine runs once with adaptive sizing off and once
with it on. Each canonical packet is then serialized twice: canonical ``full`` and
``dre-compact/1``. This gives four variants:

* B1 - full, sizing off (pre-ADR-0012 packing)
* B1c - compact, sizing off
* B2 - full, sizing on (v0.2 default)
* B3 - compact, sizing on

B2 -> B3 and B1 -> B1c isolate the encoding, because the canonical evidence is identical.
B1 -> B2 isolates adaptive selection. Ranking, cache and retrieval are held fixed (same
config, cache disabled, same backend). On the live backend, the two sizing runs may retrieve
different pages; that difference is reported, not attributed.

Measured per packet: serialized bytes, the conservative token estimate, tiktoken ``o200k_base``
and ``cl100k_base`` counts (``--group bench``; Claude's tokenizer is not available offline),
structural overhead (tokens that are not passage text), projection verification, citation
reconstruction, numeric and status preservation, encode and decode latency, and the peak heap
during encoding.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import statistics
import sys
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import CORPUS, DATASET, git_commit, max_rss_mb, pct  # noqa: E402
from run_live_benchmark import WORKLOAD  # noqa: E402

from dre import __version__  # noqa: E402
from dre.compression.extractive import estimate_tokens  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.compact import CompactPacket, citations, render, to_compact, verify_projection  # noqa: E402
from dre.contracts.models import EvidencePacket  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _encoders() -> dict[str, Any]:
    try:
        import tiktoken
    except ImportError:
        return {}
    return {name: tiktoken.get_encoding(name) for name in ("o200k_base", "cl100k_base")}


ENC = _encoders()


def count(text: str) -> dict[str, int]:
    out = {"bytes": len(text.encode("utf-8")), "est": estimate_tokens(text)}
    for name, enc in ENC.items():
        out[name] = len(enc.encode(text))
    return out


def passage_tokens(packet: EvidencePacket) -> dict[str, int]:
    text = "".join(e.passage for e in packet.evidence)
    return count(text)


def workload(backend: str) -> list[dict[str, Any]]:
    if backend == "searxng":
        return [{"objective": o, "mode": "standard"} for o, _ in WORKLOAD]
    rows = [json.loads(x) for x in DATASET.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r["request"] for r in rows]


def measure_encoding(packet: EvidencePacket, reps: int) -> dict[str, Any]:
    full_text = packet.to_compact_json()
    t_enc: list[float] = []
    t_full: list[float] = []
    t_dec: list[float] = []
    rendered = render(packet, "compact")
    for _ in range(reps):
        t0 = time.perf_counter()
        render(packet, "compact")
        t_enc.append((time.perf_counter() - t0) * 1e6)
        t0 = time.perf_counter()
        packet.to_compact_json()
        t_full.append((time.perf_counter() - t0) * 1e6)
        t0 = time.perf_counter()
        CompactPacket.model_validate_json(rendered.text)
        t_dec.append((time.perf_counter() - t0) * 1e6)
    tracemalloc.start()
    render(packet, "compact")
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    compact = to_compact(packet)
    canon_nums = sorted(NUM.findall(" ".join(e.passage for e in packet.evidence)))
    compact_nums = sorted(NUM.findall(" ".join(e.text for e in compact.evidence)))
    urls = {s.id: s.url for s in packet.sources}
    full_c, compact_c, pass_c = count(full_text), count(rendered.text), passage_tokens(packet)
    return {
        "representation_served": rendered.representation,
        "fallback_reason": rendered.fallback_reason,
        "full": full_c,
        "compact": compact_c,
        "passages": pass_c,
        "structural_overhead_full": {k: full_c[k] - pass_c[k] for k in full_c},
        "structural_overhead_compact": {k: compact_c[k] - pass_c[k] for k in compact_c},
        "reduction": {k: round(1 - compact_c[k] / full_c[k], 4) if full_c[k] else None for k in full_c},
        "projection_errors": verify_projection(packet, compact),
        "citations_reconstructed": citations(rendered.data)
        == {e.id: urls[e.source_id] for e in packet.evidence},
        "numbers_preserved": canon_nums == compact_nums,
        "status_preserved": compact.status == packet.status,
        "limitations_kept": f"{len(compact.limitations or [])}/{len(packet.limitations)}",
        "unresolved_preserved": (compact.unresolved_facts or []) == packet.coverage.unresolved_facts,
        "encode_us_p50": round(pct(t_enc, 0.5), 1),
        "full_serialize_us_p50": round(pct(t_full, 0.5), 1),
        "decode_us_p50": round(pct(t_dec, 0.5), 1),
        "encode_peak_heap_kb": round(peak / 1024, 1),
    }


async def run(backend: str, reps: int) -> dict[str, Any]:
    base = load_settings(REPO / "config", cache__enabled=False)
    sizing_cfg = base.defaults.adaptive_sizing.model_dump()
    kw: dict[str, Any] = {"fixture_dir": CORPUS} if backend == "fixture" else {}
    rows: list[dict[str, Any]] = []
    for req in workload(backend):
        per: dict[str, Any] = {"objective": req["objective"]}
        for sizing in (False, True):
            settings = load_settings(
                REPO / "config",
                cache__enabled=False,
                defaults__adaptive_sizing={**sizing_cfg, "enabled": sizing},
            )
            diag: dict[str, int] = {}
            async with create_engine(settings, backend=backend, **kw) as engine:
                t0 = time.perf_counter()
                packet = await engine.research(req, diagnostics=diag)
                backend_ms = (time.perf_counter() - t0) * 1000
            m = measure_encoding(packet, reps)
            m.update(
                status=packet.status.value,
                evidence_items=len(packet.evidence),
                sources=len(packet.sources),
                backend_ms=round(backend_ms, 1),
                searches=diag.get("search_attempts", 0),
                search_failures=diag.get("search_failures", 0),
                search_results=diag.get("search_results", 0),
                pages_fetched=packet.metrics.pages_fetched,
            )
            per["sizing_on" if sizing else "sizing_off"] = m
        on, off = per["sizing_on"], per["sizing_off"]
        # flat fields used by the validity gate (ADR-0014)
        per.update(
            status=on["status"],
            searches=on["searches"],
            search_failures=on["search_failures"],
            search_results=on["search_results"],
            pages_fetched=on["pages_fetched"],
            evidence_items=on["evidence_items"],
            evidence_items_sizing_off=off["evidence_items"],
        )
        rows.append(per)
    tok = "o200k_base" if ENC else "est"

    def med(path: list[str]) -> float | None:
        vals: list[float] = []
        for r in rows:
            cur: Any = r
            for p in path:
                cur = cur[p]
            if cur is not None:
                vals.append(float(cur))
        return round(statistics.median(vals), 4) if vals else None

    def total(variant: str, key: str) -> int:
        s, f = variant.split(":")
        return sum(int(r[s][f][key]) for r in rows)

    def frac(key: str) -> str:  # over both sizing variants (every canonical packet measured)
        vals = [bool(r[s][key]) for r in rows for s in ("sizing_on", "sizing_off")]
        return f"{sum(vals)}/{len(vals)}"

    variants = {
        "B1 full, sizing off": "sizing_off:full",
        "B1c compact, sizing off": "sizing_off:compact",
        "B2 full, sizing on": "sizing_on:full",
        "B3 compact, sizing on": "sizing_on:compact",
    }
    summary: dict[str, Any] = {
        "cases": len(rows),
        "tokenizer_for_reduction": tok,
        "median_reduction_B2_to_B3": med(["sizing_on", "reduction", tok]),
        "median_reduction_B1_to_B1c": med(["sizing_off", "reduction", tok]),
        "median_reduction_B2_to_B3_est": med(["sizing_on", "reduction", "est"]),
        "median_reduction_B2_to_B3_bytes": med(["sizing_on", "reduction", "bytes"]),
        "projection_errors": sum(
            bool(r[s]["projection_errors"]) for r in rows for s in ("sizing_on", "sizing_off")
        ),
        "fallbacks": sum(
            r[s]["representation_served"] != "compact" for r in rows for s in ("sizing_on", "sizing_off")
        ),
        "citation_reconstruction": frac("citations_reconstructed"),
        "numbers_preserved": frac("numbers_preserved"),
        "status_preserved": frac("status_preserved"),
        "unresolved_preserved": frac("unresolved_preserved"),
        "encode_us_p50": med(["sizing_on", "encode_us_p50"]),
        "decode_us_p50": med(["sizing_on", "decode_us_p50"]),
        "encode_peak_heap_kb_p50": med(["sizing_on", "encode_peak_heap_kb"]),
        "backend_ms_p50": med(["sizing_on", "backend_ms"]),
        "encode_share_of_backend_p50": None,
        "totals": {
            name: {"bytes": total(v, "bytes"), "est": total(v, "est"), tok: total(v, tok)}
            for name, v in variants.items()
        },
        "structural_overhead_share_B2": med(["sizing_on", "structural_overhead_full", tok]),
    }
    if summary["encode_us_p50"] and summary["backend_ms_p50"]:
        summary["encode_share_of_backend_p50"] = round(
            summary["encode_us_p50"] / 1000 / summary["backend_ms_p50"], 5
        )
    b2 = summary["totals"]["B2 full, sizing on"][tok]
    summary["structural_overhead_share_B2"] = (
        round(sum(r["sizing_on"]["structural_overhead_full"][tok] for r in rows) / b2, 4) if b2 else None
    )
    b3 = summary["totals"]["B3 compact, sizing on"][tok]
    summary["structural_overhead_share_B3"] = (
        round(sum(r["sizing_on"]["structural_overhead_compact"][tok] for r in rows) / b3, 4) if b3 else None
    )
    return {
        "benchmark": f"representation_{backend}",
        "kind": "deterministic encoding comparison on identical canonical evidence; no model inference",
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        "dre_version": __version__,
        "backend": backend,
        "tokenizers": ["bytes/3 estimate", *ENC] if ENC else ["bytes/3 estimate (tiktoken unavailable)"],
        "runner": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
        },
        "process_max_rss_mb": max_rss_mb(),
        "not_measured": [
            "Claude tokenizer counts (not available offline); provider-reported tokens come only "
            "from the host pilot",
            "model behaviour with either representation (see docs/benchmarks/HOST_PILOT.md)",
        ],
        "summary": summary,
        "cases": rows,
    }


def to_markdown(rep: dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# Representation comparison ({rep['backend']})",
        "",
        f"Commit `{rep['commit']}`, {rep['date']}, {rep['runner']['platform']}. {rep['kind']}.",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in s.items() if k != "totals"]
    lines += [
        "",
        "| Variant | bytes | est tokens | " + s["tokenizer_for_reduction"] + " |",
        "|---|---|---|---|",
    ]
    for name, t in s["totals"].items():
        lines.append(f"| {name} | {t['bytes']} | {t['est']} | {t[s['tokenizer_for_reduction']]} |")
    lines += ["", "Not measured: " + "; ".join(rep["not_measured"]) + "."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["fixture", "searxng"], default="fixture")
    ap.add_argument("--reps", type=int, default=50, help="encode/decode timing repetitions per packet")
    ap.add_argument("--out", default="benchmarks/reports/representation")
    args = ap.parse_args()
    if args.backend == "searxng" and not os.environ.get("DRE_SEARXNG_URL"):
        raise SystemExit("DRE_SEARXNG_URL is required")
    rep = anyio.run(run, args.backend, args.reps)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
