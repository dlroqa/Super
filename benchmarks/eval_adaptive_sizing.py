"""Evaluate adaptive evidence sizing (ADR-0012) on separate calibration and held-out sets.

Calibration set: ``benchmarks/datasets/fixture_v1.jsonl`` (the fixture benchmark cases).
Held-out sets, never used to choose the floors:

* ``pilot-requests``: the exact ``dre_web_research`` requests Claude Code issued in the
  model-driven pilot (its own phrasing, queries and required facts), replayed on the fixture
  corpus, graded with the pilot's expected answers;
* ``reg015``: the REG-015 recall fixture.

The live suite is the third, independent check: ``run_live_benchmark.py`` in CI.

For each floor setting the script reports the result size (whole serialized packet, estimated
tokens), expected-answer recall in the passages, and status changes against sizing off.
Everything runs on recorded fixtures, so the numbers are reproducible.

    python benchmarks/eval_adaptive_sizing.py [--out benchmarks/reports/sizing]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

CORPUS = REPO / "tests/fixtures/corpus"
VARIANTS: dict[str, dict[str, Any]] = {
    "off": {"enabled": False},
    "floor-0.2": {"enabled": True, "relative_floor": 0.2},
    "floor-0.3": {"enabled": True, "relative_floor": 0.3},
    "floor-0.4": {"enabled": True, "relative_floor": 0.4},
    "floor-0.5": {"enabled": True, "relative_floor": 0.5},
}


def calibration_cases() -> list[dict[str, Any]]:
    rows = (REPO / "benchmarks/datasets/fixture_v1.jsonl").read_text().splitlines()
    return [
        {"id": c["id"], "corpus": CORPUS, "request": c["request"], "expected": c.get("expected", [])}
        for c in map(json.loads, filter(None, rows))
    ]


def pilot_cases() -> list[dict[str, Any]]:
    """The model's own fixture requests from the pilot's sanitized raw records."""
    objectives = json.loads((REPO / "benchmarks/host_pilot/objectives.json").read_text())
    expected = {o["id"]: o for k in ("pilot", "expansion") for o in objectives[k]}
    out = []
    raw = REPO / "benchmarks/reports/host_pilot/raw"
    for oid, obj in expected.items():
        path = raw / f"{oid}-B.jsonl"
        if not path.exists():
            continue
        n = 0
        for line in path.read_text().splitlines():
            rec = json.loads(line)
            if rec.get("type") != "assistant":
                continue
            for c in rec.get("message", {}).get("content", []):
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    n += 1
                    out.append(
                        {
                            "id": f"{oid}#{n}",
                            "corpus": CORPUS,
                            "request": c["input"],
                            "expected": obj.get("expected", []),
                        }
                    )
    return out


def reg015_cases() -> list[dict[str, Any]]:
    corpus = REPO / "tests/fixtures/corpus_reg015"
    req = {"objective": "Who created the Lattice Sync Protocol?"}
    return [
        {"id": f"reg015-{m}", "corpus": corpus, "request": {**req, "mode": m}, "expected": ["Northwind"]}
        for m in ("quick", "standard")
    ]


async def run_case(case: dict[str, Any], variant: dict[str, Any]) -> dict[str, Any]:
    base = load_settings(REPO / "config").defaults.adaptive_sizing.model_dump()
    s = load_settings(REPO / "config", cache__enabled=False, defaults__adaptive_sizing={**base, **variant})
    async with create_engine(s, backend="fixture", fixture_dir=case["corpus"]) as e:
        p = await e.research(case["request"])
    passages = " ".join(x.passage for x in p.evidence).lower()
    exp = case["expected"]
    return {
        "tokens": p.metrics.evidence_tokens,
        "items": len(p.evidence),
        "sources": len(p.sources),
        "status": p.status.value,
        "recall": (sum(x.lower() in passages for x in exp) / len(exp)) if exp else None,
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    sets = {"calibration": calibration_cases(), "pilot-requests": pilot_cases(), "reg015": reg015_cases()}
    report: dict[str, Any] = {}
    for name, cases in sets.items():
        report[name] = {}
        for vname, v in VARIANTS.items():
            report[name][vname] = {c["id"]: await run_case(c, v) for c in cases}
    lines = [
        "| Set | Variant | Cases | Tokens median | Tokens sum | Recall (mean) | Recall misses "
        "| Status changed vs off |"
    ]
    lines.append("|---|---|---|---|---|---|---|---|")
    for name, by_v in report.items():
        base = by_v["off"]
        for vname, rows in by_v.items():
            toks = [r["tokens"] for r in rows.values()]
            rec = [r["recall"] for r in rows.values() if r["recall"] is not None]
            misses = [k for k, r in rows.items() if r["recall"] is not None and r["recall"] < 1]
            changed = [
                f"{k}:{base[k]['status']}->{r['status']}"
                for k, r in rows.items()
                if r["status"] != base[k]["status"]
            ]
            lines.append(
                f"| {name} | {vname} | {len(rows)} | {statistics.median(toks)} | {sum(toks)} | "
                f"{statistics.mean(rec):.3f} | {', '.join(misses) or '-'} | {', '.join(changed) or '-'} |"
            )
    print("\n".join(lines))
    if args.out:
        write(Path(args.out), report, lines)


def write(out: Path, report: dict[str, Any], lines: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "sizing.json").write_text(json.dumps(report, indent=1))
    head = (
        "# Adaptive sizing evaluation (ADR-0012)\n\n"
        "Recorded fixtures; estimated tokens of the whole result.\n\n"
    )
    (out / "sizing.md").write_text(head + "\n".join(lines) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
