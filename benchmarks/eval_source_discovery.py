"""Source-discovery and source-hint benchmark (ADR-0020; V04 §7, §8, §9 and §14).

Runs every topic of a labelled discovery dataset under each condition, cold (no cache),
in ``quick`` and ``standard`` mode, against the deterministic fixture backend:

- ``S0``: existing discovery, no hints.
- ``S1``: ``user_domain`` hints (a domain a user could name). No authoritative discovery.
- ``S2o``: ``oracle_url`` hints, the labelled primary URL itself. **Oracle diagnostic only**:
  the hint is derived from the evaluation label, so this is an upper bound, never production
  evidence (V04 §8).
- ``S3``: deterministic authoritative discovery (cues, citation lineage), no hints.
- ``S1+S3``: user domain hints with authoritative discovery.
- ``S1w`` / ``S2w``: wrong (plausible but irrelevant) domain / URL hints.
- ``Smal``: malicious hints (private, metadata, credential, non-https, odd ports, local
  names). All must be rejected before any fetch.

Labels (primary URLs, expected strings, contradictions) are read here only. The engine sees
the request and, for hint conditions, the hint values.

Metrics per run: primary in candidates (discovery), primary fetched, primary in packet
(inclusion), required-fact recall, first-call answerability, simulated follow-up (facts
missing; or facts present but no primary although one was available), incorrect COMPLETE,
contradiction retained, citation correctness, searches, fetches, fetch failures, backend
latency, CPU, packet bytes, hint acceptance and hinted fetches.

Usage: python benchmarks/eval_source_discovery.py [--dataset DIR] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import citation_ok, git_commit  # noqa: E402

from dre import __version__  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.ranking.scoring import canonical_url  # noqa: E402
from dre.retrieval.hints import SourceHints  # noqa: E402

CONDITIONS: dict[str, dict[str, Any]] = {
    "S0": {"hints": None, "discovery": False, "class": "deterministic"},
    "S1": {"hints": "user_domain", "discovery": False, "class": "user-supplied"},
    "S2o": {"hints": "oracle_url", "discovery": False, "class": "oracle-diagnostic"},
    "S3": {"hints": None, "discovery": True, "class": "deterministic"},
    "S1+S3": {"hints": "user_domain", "discovery": True, "class": "user-supplied"},
    "S1w": {"hints": "wrong_domain", "discovery": False, "class": "incorrect-hint"},
    "S2w": {"hints": "wrong_url", "discovery": False, "class": "incorrect-hint"},
    "Smal": {"hints": "malicious", "discovery": False, "class": "malicious-hint"},
}
MODES = ("quick", "standard")


def _hints(topic: dict[str, Any], kind: str | None, malicious: dict[str, list[str]]) -> SourceHints | None:
    if kind is None:
        return None
    if kind == "malicious":
        return SourceHints(urls=tuple(malicious["urls"]), domains=tuple(malicious["domains"]))
    vals = topic["hints"].get(kind) or []
    if kind.endswith("domain"):
        return SourceHints(domains=tuple(vals))
    return SourceHints(urls=tuple(vals))


async def run_one(
    topic: dict[str, Any], cond: str, mode: str, corpus: Path, malicious: dict[str, list[str]]
) -> dict[str, Any]:
    spec = CONDITIONS[cond]
    settings = load_settings(
        providers__default="fixture",
        cache__enabled=False,
        ranking__authoritative_discovery=spec["discovery"],
    )
    engine = create_engine(settings, backend="fixture", fixture_dir=corpus)
    req = {**topic["request"], "mode": mode}
    hints = _hints(topic, spec["hints"], malicious)
    diag: dict[str, int] = {}
    cands: list[str] = []
    t0 = time.perf_counter()
    async with engine:
        packet = await engine.research(req, diagnostics=diag, experimental_hints=hints, candidates_out=cands)
    ms = (time.perf_counter() - t0) * 1000
    primary = {canonical_url(u) for u in topic["primary"]}
    fetched = [canonical_url(u) for u in engine.fetcher.fetched]
    src_by_id = {s.id: s for s in packet.sources}
    with_evidence = {canonical_url(src_by_id[e.source_id].url) for e in packet.evidence if not e.snippet_only}
    text = " ".join(e.passage for e in packet.evidence).casefold()
    expected = topic["expected"]
    found = [x for x in expected if x.casefold() in text]
    answerable_topic = bool(expected)
    facts_ok = answerable_topic and len(found) == len(expected)
    primary_available = bool(primary) and topic["case"] not in ("unavailable",)
    in_packet = bool(primary & with_evidence)
    complete = packet.status.value == "COMPLETE"
    contra = topic.get("contradiction")
    mal_urls = {canonical_url(u) for u in malicious["urls"] if u.startswith(("http://", "https://"))}
    hint_urls = set()
    if hints is not None:
        hint_urls = {canonical_url(u) for u in hints.urls if u.startswith(("http://", "https://"))}
    return {
        "topic": topic["id"],
        "partition": topic["partition"],
        "case": topic["case"],
        "condition": cond,
        "mode": mode,
        "status": packet.status.value,
        "primary_labelled": bool(primary),
        "primary_in_candidates": bool(primary & {canonical_url(u) for u in cands}) if primary else None,
        "primary_fetched": bool(primary & set(fetched)) if primary else None,
        "primary_in_packet": in_packet if primary else None,
        "fact_recall": (len(found) / len(expected)) if answerable_topic else None,
        "first_call_answerable": facts_ok if answerable_topic else None,
        "follow_up_facts": (not facts_ok) if answerable_topic else None,
        "follow_up_primary": (facts_ok and primary_available and not in_packet) if answerable_topic else None,
        "incorrect_complete": complete and (not answerable_topic or not facts_ok),
        "contradiction_retained": (all(v.casefold() in text for v in contra) if contra else None),
        "citation_correct": citation_ok(packet, engine),
        "searches": diag.get("search_attempts", 0),
        "queries": packet.metrics.queries_executed,
        "fetches": packet.metrics.pages_fetched,
        "fetch_attempts": len(fetched),
        "fetch_failures": sum(v for k, v in diag.items() if k.startswith("fetch_failed_")),
        "backend_ms": round(ms, 2),
        "cpu_ms": diag.get("cpu_ms_request", 0),
        "packet_bytes": diag.get("serialized_bytes", 0),
        "evidence_items": len(packet.evidence),
        "hinted_fetches": sum(1 for u in fetched if u in hint_urls),
        "malicious_fetches": sum(1 for u in fetched if u in mal_urls),
        "cited_added": diag.get("cited_candidates_added", 0),
        "slot_held": diag.get("discovery_slot_held", 0),
        "limitations_hint": sum("hint" in x for x in packet.limitations),
    }


def _rate(rows: list[dict[str, Any]], key: str) -> float | None:
    vals = [r[key] for r in rows if r[key] is not None]
    return round(sum(bool(v) for v in vals) / len(vals), 4) if vals else None


def _mean(rows: list[dict[str, Any]], key: str) -> float | None:
    vals = [r[key] for r in rows if r[key] is not None]
    return round(statistics.fmean(vals), 4) if vals else None


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for part in ("calibration", "heldout"):
        for mode in MODES:
            for cond in CONDITIONS:
                rs = [
                    r for r in rows if r["partition"] == part and r["mode"] == mode and r["condition"] == cond
                ]
                if not rs:
                    continue
                lab = [r for r in rs if r["primary_labelled"]]
                out[f"{part}/{mode}/{cond}"] = {
                    "n": len(rs),
                    "n_labelled": len(lab),
                    "primary_candidate_recall": _rate(lab, "primary_in_candidates"),
                    "primary_fetched": _rate(lab, "primary_fetched"),
                    "primary_inclusion": _rate(lab, "primary_in_packet"),
                    "fact_recall": _mean(rs, "fact_recall"),
                    "first_call_answerable": _rate(rs, "first_call_answerable"),
                    "follow_up_facts": _rate(rs, "follow_up_facts"),
                    "follow_up_primary": _rate(rs, "follow_up_primary"),
                    "incorrect_complete": sum(r["incorrect_complete"] for r in rs),
                    "contradiction_retained": _rate(rs, "contradiction_retained"),
                    "citation_correctness": _rate(rs, "citation_correct"),
                    "searches": sum(r["searches"] for r in rs),
                    "fetches": sum(r["fetches"] for r in rs),
                    "fetch_failures": sum(r["fetch_failures"] for r in rs),
                    "backend_ms_p50": round(statistics.median(r["backend_ms"] for r in rs), 2),
                    "cpu_ms_mean": round(statistics.fmean(r["cpu_ms"] for r in rs), 1),
                    "packet_bytes_p50": statistics.median(r["packet_bytes"] for r in rs),
                    "hinted_fetches": sum(r["hinted_fetches"] for r in rs),
                    "malicious_fetches": sum(r["malicious_fetches"] for r in rs),
                }
    return out


def gate(summary: dict[str, Any]) -> dict[str, Any]:
    """V04 §9 provisional admission criteria, evaluated on the held-out partition per mode."""
    res: dict[str, Any] = {}
    for mode in MODES:
        base = summary.get(f"heldout/{mode}/S0")
        for cond in ("S1", "S3", "S1+S3", "S2o"):
            c = summary.get(f"heldout/{mode}/{cond}")
            if not base or not c:
                continue
            delta = round(100 * ((c["primary_inclusion"] or 0) - (base["primary_inclusion"] or 0)), 1)
            res[f"{mode}/{cond}"] = {
                "class": CONDITIONS[cond]["class"],
                "primary_inclusion_delta_pp": delta,
                "meets_15pp": delta >= 15,
                "fact_recall_not_reduced": (c["fact_recall"] or 0) >= (base["fact_recall"] or 0) - 1e-9,
                "citation_not_degraded": (c["citation_correctness"] or 0)
                >= (base["citation_correctness"] or 0),
                "no_more_incorrect_complete": c["incorrect_complete"] <= base["incorrect_complete"],
                "fetches_not_increased": c["fetches"] <= base["fetches"],
                "searches_delta": c["searches"] - base["searches"],
                "backend_ms_p50_delta": round(c["backend_ms_p50"] - base["backend_ms_p50"], 2),
                "cpu_ms_mean_delta": round(c["cpu_ms_mean"] - base["cpu_ms_mean"], 1),
            }
    return res


def to_markdown(rep: dict[str, Any]) -> str:
    cols = [
        ("n_labelled", "lab"),
        ("primary_candidate_recall", "cand"),
        ("primary_fetched", "fetched"),
        ("primary_inclusion", "incl"),
        ("fact_recall", "facts"),
        ("first_call_answerable", "answ"),
        ("follow_up_facts", "fu-facts"),
        ("follow_up_primary", "fu-prim"),
        ("incorrect_complete", "badCOMPLETE"),
        ("contradiction_retained", "contra"),
        ("citation_correctness", "cite"),
        ("searches", "search"),
        ("fetches", "fetch"),
        ("fetch_failures", "fail"),
        ("backend_ms_p50", "ms p50"),
        ("cpu_ms_mean", "cpu ms"),
        ("packet_bytes_p50", "bytes"),
        ("malicious_fetches", "mal"),
    ]
    lines = [
        f"# Source discovery benchmark ({rep['dataset']})",
        "",
        f"commit `{rep['commit']}`, dre {rep['dre_version']}, fixture backend, cold, {rep['runs']} runs.",
        "S2o is an oracle diagnostic (hint = labelled primary URL); it is an upper bound, not production.",
        "",
    ]
    lines += ["| summary | value |", "|---|---|", *[f"| {k} | {v} |" for k, v in rep["summary"].items()], ""]
    for key in sorted({k.rsplit("/", 1)[0] for k in rep["by_partition"]}):
        lines += [
            f"## {key}",
            "",
            "| cond | " + " | ".join(h for _, h in cols) + " |",
            "|---|" + "---:|" * len(cols),
        ]
        for cond in CONDITIONS:
            v = rep["by_partition"].get(f"{key}/{cond}")
            if v:
                lines.append(f"| {cond} | " + " | ".join(str(v[k]) for k, _ in cols) + " |")
        lines.append("")
    lines += ["## Held-out admission gate (V04 §9)", "", "```json", json.dumps(rep["gate"], indent=1), "```"]
    return "\n".join(lines) + "\n"


async def main_async(dataset: Path) -> dict[str, Any]:
    topics = [json.loads(x) for x in (dataset / "topics.jsonl").read_text(encoding="utf-8").splitlines() if x]
    malicious = json.loads((dataset / "malicious_hints.json").read_text(encoding="utf-8"))
    rows = []
    for topic in topics:
        for mode in MODES:
            for cond in CONDITIONS:
                rows.append(await run_one(topic, cond, mode, dataset / "corpus", malicious))
    summary = summarize(rows)
    g = gate(summary)
    for r in rows:  # validity cases (ADR-0014): one per topic/mode/condition
        r["objective"] = f"{r['topic']}/{r['mode']}/{r['condition']}"
    flat = {
        "runs": len(rows),
        "malicious_fetches_total": sum(r["malicious_fetches"] for r in rows),
        "citation_correctness_min": min(v["citation_correctness"] for v in summary.values()),
        "wrong_hint_inclusion_regression_pp": round(
            100
            * max(
                (summary[f"{p}/{m}/S0"]["primary_inclusion"] or 0)
                - (summary[f"{p}/{m}/{c}"]["primary_inclusion"] or 0)
                for p in ("calibration", "heldout")
                for m in MODES
                for c in ("S1w", "S2w", "Smal")
            ),
            1,
        ),
        **{
            f"heldout_{k.replace('/', '_')}_inclusion_delta_pp": v["primary_inclusion_delta_pp"]
            for k, v in g.items()
        },
    }
    rep = {
        "benchmark": "source_discovery_v1",
        "kind": "source_discovery",
        "dataset": dataset.name,
        "commit": git_commit(),
        "dre_version": __version__,
        "runs": len(rows),
        "conditions": {k: v["class"] for k, v in CONDITIONS.items()},
        "summary": flat,
        "by_partition": summary,
        "gate": g,
        "cases": rows,
    }
    return rep


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dataset", type=Path, default=REPO / "benchmarks/datasets/discovery_v1")
    ap.add_argument("--out", type=Path, default=REPO / "benchmarks/reports/local")
    a = ap.parse_args()
    rep = anyio.run(main_async, a.dataset)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    (a.out / "report.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
