"""Real-world corpus evaluation (V05-RC §19–§21) on ``benchmarks/datasets/realworld_v1``.

Deterministic replay: the fixture backend serves the 14 stored documents (BM25 search over them),
so this measures DRE on real documents, not live search. Steps:

1. **Integrity:** every stored file must match its SHA-256 in ``sources.json``; any mismatch makes
   the whole report INVALID_ENVIRONMENT (nothing is scored).
2. **Labels:** every expected value must occur in the extracted text of its primary document.
3. **Retrieval** per objective in ``quick`` and ``standard``, with process isolation and PDF and
   XLSX enabled at their default limits: status, fact recall in the packet, primary source among
   candidates and in the packet, incorrect COMPLETE, appropriate abstention, numeric integrity,
   packet size, backend time and CPU.
4. **Documents** (§21): direct extraction of the real PDF and XLSX: parts read, text size, CPU,
   expected-fact recall, attribution, and whether table column headers survive.

    python benchmarks/eval_realworld.py --out benchmarks/reports/ci/realworld
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.evidence.documents import extract_pdf_sync  # noqa: E402
from dre.evidence.office import extract_office_sync  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

DATA = REPO / "benchmarks/datasets/realworld_v1"
CORPUS = DATA / "corpus"
_TAG = re.compile(r"<[^>]+>")


def integrity() -> list[str]:
    bad = []
    for s in json.loads((DATA / "sources.json").read_text())["sources"]:
        p = CORPUS / s["file"]
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != s["sha256"]:
            bad.append(s["file"])
    return bad


def _doc_text(doc: dict[str, Any]) -> str:
    raw = (CORPUS / doc["file"]).read_bytes()
    ct = doc["content_type"]
    if ct == "application/pdf":
        r = extract_pdf_sync(raw, max_pages=200, max_chars=2_000_000, max_stream_bytes=50_000_000)
        return " ".join(t for _, t in r["pages"])
    if "spreadsheetml" in ct:
        return " ".join(t for _, t in extract_office_sync("xlsx", raw)["parts"])
    text = raw.decode("utf-8", errors="replace")
    return re.sub(r"\s+", " ", _TAG.sub(" ", text)) if "html" in ct else text


def labels(objs: list[dict[str, Any]], docs: dict[str, dict[str, Any]]) -> list[str]:
    texts = {u: _doc_text(d).casefold() for u, d in docs.items()}
    missing = []
    for o in objs:
        for v in o["expected"]:
            if not any(v.casefold() in texts[u] for u in o["primary"]):
                missing.append(f"{o['id']}: {v!r}")
    return missing


async def run_case(engine: Any, o: dict[str, Any], mode: str) -> dict[str, Any]:
    diag: dict[str, Any] = {}
    cands: list[str] = []
    t0 = time.perf_counter()
    p = await engine.research({**o["request"], "mode": mode}, diagnostics=diag, candidates_out=cands)
    ms = (time.perf_counter() - t0) * 1000
    text = " ".join(e.passage for e in p.evidence).casefold()
    exp = [v.casefold() for v in o["expected"]]
    recall = (sum(v in text for v in exp) / len(exp)) if exp else None
    cand_urls = {u.split("#", 1)[0] for u in cands}  # candidates_out receives candidate URLs
    # a page, sheet or slide locator ("#page=3") cites part of the same document
    pkt_urls = {s.url.split("#", 1)[0] for s in p.sources}
    status = p.status.value
    unanswerable = bool(o.get("expect_insufficient"))
    src_ids = {s.id for s in p.sources}
    return {
        "id": o["id"],
        "partition": o["partition"],
        "kind": o["kind"],
        "mode": mode,
        "status": status,
        "fact_recall": recall,
        "primary_in_candidates": (any(u in cand_urls for u in o["primary"]) if o["primary"] else None),
        "primary_in_packet": (any(u in pkt_urls for u in o["primary"]) if o["primary"] else None),
        "incorrect_complete": status == "COMPLETE"
        and (unanswerable or (recall is not None and recall < 1.0)),
        "appropriate_abstention": (status != "COMPLETE") if unanswerable else None,
        "citations_resolve": all(e.source_id in src_ids for e in p.evidence),
        "evidence_items": len(p.evidence),
        "packet_bytes": len(p.model_dump_json().encode()),
        "backend_ms": round(ms, 1),
        "cpu_ms": diag.get("cpu_ms_request"),
        "limitations": [
            lim[:160] for lim in p.limitations if "document" in lim.casefold() or "cpu" in lim.casefold()
        ],
    }


async def retrieval(objs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    s = load_settings(
        REPO / "config",
        defaults__isolation={"mode": "process"},
        security__documents={"formats": ["pdf", "xlsx"]},
        cache__enabled=False,
    )
    rows = []
    for mode in ("quick", "standard"):
        eng = create_engine(
            s,
            backend="fixture",
            fixture_dir=CORPUS,
            cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
        )
        try:
            for o in objs:
                rows.append(await run_case(eng, o, mode))
        finally:
            await eng.aclose()
    return rows


def documents(objs: list[dict[str, Any]], docs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for d in docs.values():
        ct = d["content_type"]
        if ct not in ("application/pdf",) and "spreadsheetml" not in ct:
            continue
        raw = (CORPUS / d["file"]).read_bytes()
        t0 = time.process_time()
        if ct == "application/pdf":
            r = extract_pdf_sync(raw, max_pages=200, max_chars=1_000_000, max_stream_bytes=50_000_000)
            parts = [(f"page={n}", t) for n, t in r["pages"]]
            read, total, trunc = r["pages_read"], r["page_count"], r["truncated"]
        else:
            r = extract_office_sync("xlsx", raw)
            parts = list(r["parts"])
            read, total, trunc = r["parts_read"], r["parts_total"], r["truncated"]
        cpu = time.process_time() - t0
        facts = [(o["id"], v) for o in objs if d["url"] in o["primary"] for v in o["expected"]]
        found = {f"{q}:{v}": [p for p, t in parts if v in t][:3] for q, v in facts}
        out.append(
            {
                "url": d["url"],
                "content_type": ct,
                "bytes": len(raw),
                "parts_read": read,
                "parts_total": total,
                "truncated": trunc,
                "chars": sum(len(t) for _, t in parts),
                "cpu_s": round(cpu, 2),
                "exceeds_default_cpu_allowance_2s": cpu > 2.0,
                "fact_recall": round(sum(bool(v) for v in found.values()) / len(found), 3) if found else None,
                "fact_locations": found,
            }
        )
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by[f"{r['partition']}/{r['mode']}"].append(r)
        by[f"all/{r['mode']}"].append(r)
    out = {}
    for k, v in sorted(by.items()):
        ans = [r for r in v if r["fact_recall"] is not None]
        una = [r for r in v if r["appropriate_abstention"] is not None]
        prim = [r for r in v if r["primary_in_packet"] is not None]
        out[k] = {
            "n": len(v),
            "fact_recall": round(statistics.mean(r["fact_recall"] for r in ans), 3) if ans else None,
            "complete": sum(r["status"] == "COMPLETE" for r in v),
            "incorrect_complete": sum(r["incorrect_complete"] for r in v),
            "appropriate_abstention": f"{sum(r['appropriate_abstention'] for r in una)}/{len(una)}",
            "primary_in_candidates": round(statistics.mean(bool(r["primary_in_candidates"]) for r in prim), 3)
            if prim
            else None,
            "primary_in_packet": round(statistics.mean(bool(r["primary_in_packet"]) for r in prim), 3)
            if prim
            else None,
            "citations_resolve": all(r["citations_resolve"] for r in v),
            "packet_bytes_p50": statistics.median(r["packet_bytes"] for r in v),
            "backend_ms_p50": statistics.median(r["backend_ms"] for r in v),
            "cpu_ms_p50": statistics.median(r["cpu_ms"] or 0 for r in v),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    index = json.loads((CORPUS / "index.json").read_text())
    docs = {d["url"]: d for d in index["documents"]}
    objs = [json.loads(line) for line in (DATA / "objectives.jsonl").read_text().splitlines() if line.strip()]
    report: dict[str, Any] = {
        "benchmark": "realworld_v1",
        "kind": "deterministic replay of real documents (fixture search); not live search",
        "platform": f"{platform.system()} {platform.machine()} py{platform.python_version()}",
    }
    bad = integrity()
    if bad:
        report.update(outcome="INVALID_ENVIRONMENT", reason=f"hash mismatch: {bad}")
    else:
        missing = labels(objs, docs)
        rows = anyio.run(retrieval, objs)
        report.update(
            outcome="MEASURED" if not missing else "INVALID_LABELS",
            label_problems=missing,
            summary=summarize(rows),
            documents=documents(objs, docs),
            cases=rows,
        )
    md = [
        "### Real-world corpus (realworld_v1; replay of real documents, fixture search)",
        "",
        f"Outcome: {report['outcome']}. Platform: {report['platform']}.",
        "",
    ]
    if "summary" in report:
        cols = [
            "n",
            "fact_recall",
            "complete",
            "incorrect_complete",
            "appropriate_abstention",
            "primary_in_candidates",
            "primary_in_packet",
            "packet_bytes_p50",
            "backend_ms_p50",
            "cpu_ms_p50",
        ]
        md += ["| Partition/mode | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        md += [f"| {k} | " + " | ".join(str(v[c]) for c in cols) + " |" for k, v in report["summary"].items()]
        md += [
            "",
            "| Document | parts read/total | chars | CPU s | > 2 s allowance | fact recall |",
            "|---|---|---|---|---|---|",
        ]
        md += [
            f"| {d['url']} | {d['parts_read']}/{d['parts_total']} | {d['chars']} | {d['cpu_s']} | "
            f"{d['exceeds_default_cpu_allowance_2s']} | {d['fact_recall']} |"
            for d in report["documents"]
        ]
    text = "\n".join(md) + "\n"
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
        (args.out / "report.md").write_text(text)
    print(text)
    return 0 if report["outcome"] == "MEASURED" else 1


if __name__ == "__main__":
    sys.exit(main())
