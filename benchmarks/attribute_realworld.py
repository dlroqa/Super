"""Per-objective failure attribution for ``realworld_v1`` (corrective directive §5).

For every objective, mode and expected value, follows the value through the pipeline and names
the first stage that loses it:

1. ``download``: the primary document was not fetched (not in ``run.docs``).
2. ``extraction``: fetched, but the value is not in the extracted text (or the extraction was
   stopped: CPU, wall-clock or memory kill, disclosed in the packet limitations).
3. ``analysis_truncation``: extracted, but beyond ``max_analyzed_chars_per_document`` (REG-030).
4. ``segmentation``: inside the analysed text, but no single passage contains it.
5. ``ranking``: a passage contains it but the passage was not lexically relevant (not pooled).
6. ``selection``: pooled, but not selected into the packet (rank, per-source cap, sizing, tokens).
7. ``recovered``: the value is in the packet.

Independently, ``association`` flags COMPLETE packets that miss a value (a fact slot was satisfied
by another value) and ``classification`` records the status against the label.

Read-only instrumentation: wraps ``ResearchEngine._bounded`` and ``_extract_evidence`` to observe,
never to change, the pipeline. The same engine settings as ``eval_realworld.py``.

    python benchmarks/attribute_realworld.py --out benchmarks/reports/local/realworld_attribution
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration import engine as engine_mod  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

DATA = REPO / "benchmarks/datasets/realworld_v1"
CORPUS = DATA / "corpus"

STAGES = (
    "download",
    "resource_exhaustion",
    "extraction",
    "analysis_truncation",
    "segmentation",
    "ranking",
    "selection",
    "recovered",
)


class Probe:
    """Captures, per request, the full and analysed passages and the scored pool."""

    def __init__(self) -> None:
        self.full: dict[str, list[str]] = {}
        self.kept: dict[str, list[str]] = {}
        self.full_text: dict[str, str] = {}
        self.pool: list[tuple[str, str, float]] = []
        self.fetch: dict[str, str] = {}  # canonical url -> outcome of the fetch+extract attempt

    def reset(self) -> None:
        self.__init__()  # type: ignore[misc]


PROBE = Probe()
_orig_bounded = engine_mod.ResearchEngine._bounded
_orig_extract = engine_mod.ResearchEngine._extract_evidence
_orig_attempt = engine_mod.ResearchEngine._attempt_fetch


async def _attempt(self: Any, run: Any, c: Any, *a: Any, **k: Any) -> Any:
    out = await _orig_attempt(self, run, c, *a, **k)
    PROBE.fetch[c.canonical_url] = "doc" if out is not None and not isinstance(out, str) else str(out)
    return out


def _bounded(self: Any, run: Any, d: Any) -> Any:
    url = d.candidate.canonical_url
    PROBE.full[url] = [p.text for p in d.extracted.passages]
    PROBE.full_text[url] = d.extracted.text
    out = _orig_bounded(self, run, d)
    PROBE.kept[url] = [p.text for p in out.extracted.passages]
    return out


async def _extract(self: Any, run: Any) -> None:
    # _extract_evidence is a coroutine since ADR-0034 (PR #38). The probe used to call it without
    # awaiting, so evidence extraction never ran in this diagnostic (final consolidation §13).
    await _orig_extract(self, run)
    PROBE.pool = [(e.key, e.passage.text, e.score) for e in run.pool]


engine_mod.ResearchEngine._bounded = _bounded  # type: ignore[method-assign]
engine_mod.ResearchEngine._extract_evidence = _extract  # type: ignore[method-assign]
engine_mod.ResearchEngine._attempt_fetch = _attempt  # type: ignore[method-assign]


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def stage_of(value: str, primary: list[str], evidence_text: str, resource: list[str]) -> dict[str, Any]:
    v = _norm(value)
    if v in evidence_text:
        return {"stage": "recovered"}
    attempted = [u for u in primary if u in PROBE.fetch]
    if not attempted:
        return {"stage": "download", "why": "primary not fetched (rank or fetch budget)"}
    extracted = [u for u in attempted if u in PROBE.full]
    if not extracted:
        why = [PROBE.fetch[u] for u in attempted]
        if resource:
            return {"stage": "resource_exhaustion", "why": resource[0][:120]}
        return {"stage": "extraction", "why": why}
    best: dict[str, Any] = {}
    for u in extracted:
        full_text = _norm(PROBE.full_text.get(u, ""))
        if v not in full_text:
            best = best or {"stage": "extraction", "why": "value not in extracted text"}
            continue
        full_p = [p for p in PROBE.full[u] if v in _norm(p)]
        if not full_p:
            best = best or {"stage": "segmentation", "why": "in text, in no passage"}
            continue
        kept_p = [p for p in PROBE.kept.get(u, []) if v in _norm(p)]
        if not kept_p:
            best = {
                "stage": "analysis_truncation",
                "passages_with_value_before_cap": len(full_p),
                "analysed_chars": sum(len(p) for p in PROBE.kept.get(u, [])),
                "document_chars": len(PROBE.full_text.get(u, "")),
            }
            continue
        ranked = [i for i, (k, t, _) in enumerate(PROBE.pool) if k == u and v in _norm(t)]
        if not ranked:
            return {"stage": "ranking", "passages_with_value": len(kept_p)}
        return {"stage": "selection", "best_pool_rank": ranked[0], "pool_size": len(PROBE.pool)}
    return best


async def run(objs: list[dict[str, Any]], modes: list[str]) -> list[dict[str, Any]]:
    s = load_settings(
        REPO / "config",
        defaults__isolation={"mode": "process"},
        security__documents={"formats": ["pdf", "xlsx"]},
        cache__enabled=False,
    )
    rows = []
    for mode in modes:
        eng = create_engine(
            s,
            backend="fixture",
            fixture_dir=CORPUS,
            cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
        )
        try:
            for o in objs:
                PROBE.reset()
                diag: dict[str, Any] = {}
                p = await eng.research({**o["request"], "mode": mode}, diagnostics=diag)
                ev = _norm(" ".join(e.passage for e in p.evidence))
                stopped = [
                    lim[:200]
                    for lim in p.limitations
                    if any(k in lim.casefold() for k in ("cpu", "killed", "time limit", "memory", "skipped"))
                ]
                values = [{"value": v, **stage_of(v, o["primary"], ev, stopped)} for v in o["expected"]]
                status = p.status.value
                unanswerable = bool(o.get("expect_insufficient"))
                missing = [x for x in values if x["stage"] != "recovered"]
                rows.append(
                    {
                        "id": o["id"],
                        "partition": o["partition"],
                        "mode": mode,
                        "status": status,
                        "expect_insufficient": unanswerable,
                        "values": values,
                        "false_complete": status == "COMPLETE" and (unanswerable or bool(missing)),
                        "association_failure": status == "COMPLETE" and bool(missing),
                        "resource_limitations": stopped,
                        "unresolved_facts": [str(u) for u in getattr(p, "unresolved_facts", []) or []],
                        "diag": {
                            k: diag[k]
                            for k in sorted(diag)
                            if k.startswith(("documents_", "extraction", "document_", "cpu_ms"))
                        },
                    }
                )
        finally:
            await eng.aclose()
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--modes", default="quick,standard")
    ap.add_argument("--dataset", type=Path, default=DATA)
    args = ap.parse_args()
    global CORPUS
    CORPUS = args.dataset / "corpus"
    objs = [json.loads(x) for x in (args.dataset / "objectives.jsonl").read_text().splitlines() if x.strip()]
    rows = anyio.run(run, objs, args.modes.split(","))
    counts: Counter[str] = Counter()
    for r in rows:
        for v in r["values"]:
            counts[f"{r['mode']}:{v['stage']}"] += 1
    md = [
        "| id | part | mode | status | value | first losing stage | detail |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        for v in r["values"] or [{"value": "(unanswerable)", "stage": "-"}]:
            det = {k: x for k, x in v.items() if k not in ("value", "stage")}
            md.append(
                f"| {r['id']} | {r['partition']} | {r['mode']} | {r['status']}"
                f"{' **FALSE COMPLETE**' if r['false_complete'] else ''} | {v['value']} | {v['stage']} | "
                f"{json.dumps(det) if det else ''} |"
            )
    text = "\n".join(md) + "\n\n" + json.dumps(dict(sorted(counts.items())), indent=1) + "\n"
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "attribution.json").write_text(
            json.dumps({"rows": rows, "counts": counts}, indent=1) + "\n"
        )
        (args.out / "attribution.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
