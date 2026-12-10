"""v0.6 Phase 6A reproduction comparison (V06 directive §8).

Compares two ``benchmark-report`` artifacts (for example the historical v0.5-RC run and a
reproduction of the same executable tree) report by report and leaf by leaf. Every differing
leaf is put in exactly one class. Nothing is normalized away; the classes are reported
separately:

- ``semantic``: status, outcomes, recall, coverage, abstention, primary inclusion, contradiction
  retention, citations, evidence counts, limitations and every other field not listed below.
- ``size``: serialized sizes and token estimates. A canonical packet embeds ``elapsed_ms`` and
  timestamps, so its byte count can move by a few digits without any evidence change. These are
  reported on their own, never folded into ``semantic`` or ``telemetry``.
- ``numeric_text``: strings that state a duration and differ only in their digits (for example
  "2.046 s (overshoot +0.046 s)"). Listed in full, separately, because a digit can carry
  meaning. Counts and ratios such as "115/116" stay ``semantic``.
- ``telemetry``: elapsed/wall time, CPU, memory, latency percentiles, platform, commit and other
  run identifiers.

Independence rule (V06 §13): rows of held-out partitions (eval850 ``validation``, realworld_v1
``heldout``, every realworld_v2 row) are summarised in aggregate only: the number of differing
rows and the differing field names, never row ids or values.

Usage:
    python benchmarks/v06/compare_reports.py OLD_DIR NEW_DIR --out DIR
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

TELEMETRY = re.compile(
    r"(^|_)(ms|ns|s|kb|mb|wall|date|timestamp|retrieved_at|request_id|platform|commit|engine_tree|"
    r"seconds|stdev|p50|p95|p99|micro|first|min|max|median|mean)($|_)"
    r"|cpu|rss|heap|latency|elapsed|wall|duration|overshoot|overhead|throughput|startup|time"
)
SIZE = re.compile(r"bytes|token|chars|size|reduction|o200k|cl100k|(^|_)est($|_)")
DIGITS = re.compile(r"\d+(\.\d+)?")
TIMED = re.compile(r"\d(\.\d+)? ?(ms|s)\b")
HELD_OUT = {"validation", "heldout"}
ALL_HELD_OUT_REPORTS = {"realworld_v2"}
ROW_ID_FIELDS = ("id", "topic", "check")


def is_rows(obj: Any) -> bool:
    return isinstance(obj, list) and bool(obj) and all(isinstance(x, dict) for x in obj)


def row_key(row: dict[str, Any], index: int) -> str:
    for f in ROW_ID_FIELDS:
        if f in row:
            return "|".join([str(row[f]), *(str(row[k]) for k in ("mode", "kind") if k in row)])
    return f"#{index}"


def leaves(obj: Any, path: str = "") -> dict[str, Any]:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            out.update(leaves(v, f"{path}.{k}" if path else str(k)))
        return out
    if is_rows(obj):
        out = {}
        for i, x in enumerate(obj):
            out.update(leaves(x, f"{path}[{row_key(x, i)}]"))
        return out
    return {path: obj}


def leaf_class(path: str) -> str:
    """Telemetry if any named key on the path is timing/resource/run metadata, else size, else semantic."""
    names = [n.casefold() for n in re.sub(r"\[[^\]]*\]", ".", path).split(".") if n]
    if any(TELEMETRY.search(n) for n in names):
        return "telemetry"
    if any(SIZE.search(n) for n in names):
        return "size"
    return "semantic"


def held_out_rows(report_name: str, rows: list[dict[str, Any]]) -> set[str]:
    keys = {row_key(r, i): r for i, r in enumerate(rows)}
    if report_name in ALL_HELD_OUT_REPORTS:
        return set(keys)
    return {k for k, r in keys.items() if str(r.get("partition", "")).casefold() in HELD_OUT}


def compare(name: str, old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    hidden: set[str] = set()
    for rep in (old, new):
        for v in rep.values():
            if is_rows(v):
                hidden |= held_out_rows(name, v)
    lo, ln = leaves(old), leaves(new)
    res: dict[str, Any] = {
        "semantic": [],
        "size": [],
        "numeric_text": [],
        "telemetry": 0,
        "missing_or_added": [],
        "held_out": {"rows_differing": set(), "fields": Counter(), "class": Counter()},
    }
    for path in sorted(set(lo) | set(ln)):
        row = re.search(r"\[([^\]]+)\]", path)
        is_hidden = bool(row and row.group(1) in hidden)
        if path not in lo or path not in ln:
            if is_hidden:
                res["held_out"]["rows_differing"].add(row.group(1) if row else "")
                res["held_out"]["fields"]["(missing/added)"] += 1
            else:
                res["missing_or_added"].append(path)
            continue
        a, b = lo[path], ln[path]
        if a == b:
            continue
        cls = leaf_class(path)
        if (
            cls == "semantic"
            and isinstance(a, str)
            and isinstance(b, str)
            and TIMED.search(a)
            and DIGITS.sub("0", a) == DIGITS.sub("0", b)
        ):
            cls = "numeric_text"
        if is_hidden and row:
            res["held_out"]["rows_differing"].add(row.group(1))
            res["held_out"]["fields"][path.rsplit("]", 1)[-1].lstrip(".") or "(row)"] += 1
            res["held_out"]["class"][cls] += 1
        elif cls == "telemetry":
            res["telemetry"] += 1
        else:
            res[cls].append({"path": path, "old": a, "new": b})
    ho = res["held_out"]
    res["held_out"] = {
        "rows": len(hidden),
        "rows_differing": len(ho["rows_differing"]),
        "fields": dict(ho["fields"]),
        "class": dict(ho["class"]),
    }
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    names = sorted(
        {p.parent.relative_to(a.old).as_posix() for p in a.old.rglob("report.json")}
        | {p.parent.relative_to(a.new).as_posix() for p in a.new.rglob("report.json")}
    )
    results: dict[str, Any] = {}
    for n in names:
        po, pn = a.old / n / "report.json", a.new / n / "report.json"
        if not (po.exists() and pn.exists()):
            results[n] = {"error": f"only in {'old' if po.exists() else 'new'}"}
            continue
        results[n] = compare(Path(n).name, json.loads(po.read_text()), json.loads(pn.read_text()))
    md = [
        "| Report | Semantic | Numeric text | Size | Telemetry | Missing/added "
        "| Held-out rows differing (by class) |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for n, r in results.items():
        if "error" in r:
            md.append(f"| {'fixture_v1' if n == '.' else n} | {r['error']} | | | | | |")
            continue
        ho = r["held_out"]
        hcell = f"{ho['rows_differing']}/{ho['rows']} {ho['class'] or ''}" if ho["rows"] else "n/a"
        md.append(
            f"| {'fixture_v1' if n == '.' else n} | {len(r['semantic'])} | {len(r['numeric_text'])} | "
            f"{len(r['size'])} | "
            f"{r['telemetry']} | "
            f"{len(r['missing_or_added'])} | {hcell} |"
        )
    text = "\n".join(md) + "\n"
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "comparison.json").write_text(json.dumps(results, indent=1, default=str) + "\n")
        (a.out / "comparison.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
