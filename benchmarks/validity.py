"""Benchmark validity classification and verification gate (ADR-0014).

A workflow that finishes is not a measurement. This module decides, from the report files a
benchmark wrote, whether they hold a valid measurement, and keeps that question separate from
whether the measurement met its performance targets:

* ``VALID_PASS``          - required data present, enough valid samples, every target met.
* ``VALID_TARGET_MISS``   - valid measurement that misses one or more targets. Kept and reported;
                            it is a real result, not a failure of the environment.
* ``INVALID_ENVIRONMENT`` - the environment could not produce a measurement (search provider
                            unreachable, or it answered with no results).
* ``INCOMPLETE``          - required objectives missing, or too few valid samples for other reasons
                            (for example the job was cut short).
* ``EXECUTION_FAILURE``   - no report, unreadable report, or missing/malformed metrics.

Only ``VALID_PASS`` and ``VALID_TARGET_MISS`` pass the gate (exit status 0). The other outcomes
keep their diagnostic artifacts, but the gate exits 1, so that run cannot be recorded as
verification evidence (``scripts/gen_traceability.py`` also requires a recorded VALID_* outcome
for benchmark jobs).

Standard library only, on purpose: it must still classify when the benchmark itself crashed
before importing the package.

    python benchmarks/validity.py probe --url http://127.0.0.1:8888 --out probe.json
    python benchmarks/validity.py gate --kind live --report r/report.json --probe probe.json \
        --out r/validity.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

VALID_PASS = "VALID_PASS"
VALID_TARGET_MISS = "VALID_TARGET_MISS"
INVALID_ENVIRONMENT = "INVALID_ENVIRONMENT"
INCOMPLETE = "INCOMPLETE"
EXECUTION_FAILURE = "EXECUTION_FAILURE"
OUTCOMES = (VALID_PASS, VALID_TARGET_MISS, INVALID_ENVIRONMENT, INCOMPLETE, EXECUTION_FAILURE)
GATE_PASSING = (VALID_PASS, VALID_TARGET_MISS)
VALIDITY_VERSION = "2"

SPEC_PATH = Path(__file__).with_name("validity_spec.json")


@dataclass
class Assessment:
    kind: str
    outcome: str
    reasons: list[str] = field(default_factory=list)
    target_misses: list[str] = field(default_factory=list)
    samples_total: int = 0
    samples_valid: int = 0
    samples_required: int = 0
    case_classes: dict[str, int] = field(default_factory=dict)
    validity_version: str = VALIDITY_VERSION

    @property
    def gate_passes(self) -> bool:
        return self.outcome in GATE_PASSING

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "gate_passes": self.gate_passes}


def load_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    spec: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return spec


def _num(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def _get(d: dict[str, Any], dotted: str) -> Any:
    cur: Any = d
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _ratio(v: Any) -> float | None:
    """Accept a number or an "a/b" string (as some summaries record counts)."""
    if _num(v):
        return float(v)
    if isinstance(v, str) and "/" in v:
        a, _, b = v.partition("/")
        try:
            return int(a) / int(b) if int(b) else None
        except ValueError:
            return None
    return None


def _check_targets(report: dict[str, Any], targets: dict[str, list[Any]]) -> tuple[list[str], list[str]]:
    """Return (misses, malformed). A target whose metric is missing is malformed, not a miss."""
    misses: list[str] = []
    malformed: list[str] = []
    for key, (op, limit) in targets.items():
        val = _ratio(_get(report, key))
        if val is None:
            malformed.append(f"target metric {key} missing or not numeric")
            continue
        ok = val >= limit if op == ">=" else val <= limit if op == "<=" else val == limit
        if not ok:
            misses.append(f"{key} = {val:g} (target {op} {limit:g})")
    return misses, malformed


# ------------------------------------------------------------------ per-case classification
def classify_search_case(case: dict[str, Any], *, searches_key: str = "searches") -> str:
    """Classify one case of a report that ran a live or fixture search.

    Returns ``ok``, ``deadline`` (valid sample that hit its deadline or budget), ``provider_empty``,
    ``provider_error``, ``not_executed`` or ``failed``.
    """
    searches = case.get(searches_key)
    failures = case.get("search_failures", 0) or 0
    results = case.get("search_results")
    if not _num(searches) or searches == 0:
        return "not_executed"
    if failures >= searches:
        return "provider_error"
    if results is None:
        # pre-v0.3 reports did not record result counts: no fetched page and no evidence at all
        # is the signature of an empty result set (benchmarks run 47600079635)
        legacy = ("pages_fetched", "evidence_items", "documents", "pages_with_text", "fetch_attempts")
        if not any(case.get(k) for k in legacy):
            return "provider_empty"
    elif results == 0:
        return "provider_empty"
    status = case.get("status")
    if status == "FAILED":
        return "failed"
    outcomes = case.get("cold_fetch_outcomes") or {}
    if status in ("BUDGET_EXHAUSTED", "CANCELLED") or outcomes.get("fetches_cut_by_deadline"):
        return "deadline"
    return "ok"


VALID_CASE_CLASSES = ("ok", "deadline")
ENV_CASE_CLASSES = ("provider_empty", "provider_error")


def _count(classes: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in classes:
        out[c] = out.get(c, 0) + 1
    return out


def _decide(
    a: Assessment,
    classes: list[str],
    *,
    min_valid: int,
    probe: dict[str, Any] | None,
) -> None:
    a.case_classes = _count(classes)
    a.samples_total = len(classes)
    a.samples_valid = sum(c in VALID_CASE_CLASSES for c in classes)
    a.samples_required = min_valid
    env_bad = sum(c in ENV_CASE_CLASSES for c in classes)
    if probe is not None and not probe.get("usable", False):
        a.outcome = INVALID_ENVIRONMENT
        a.reasons.append(f"provider probe not usable: {probe.get('reason', 'unknown')}")
        return
    if a.samples_valid < min_valid:
        if env_bad and env_bad >= a.samples_total - a.samples_valid - classes.count("not_executed"):
            a.outcome = INVALID_ENVIRONMENT
            a.reasons.append(
                f"{env_bad}/{a.samples_total} cases had no usable search results "
                f"({a.case_classes}); {a.samples_valid} valid < {min_valid} required"
            )
        else:
            a.outcome = INCOMPLETE
            a.reasons.append(f"{a.samples_valid} valid samples < {min_valid} required ({a.case_classes})")
        return
    if env_bad:
        a.reasons.append(f"{env_bad} case(s) without usable search results (excluded from valid samples)")


def _environment_first(a: Assessment, classes: list[str]) -> None:
    """An incomplete report whose every executed case lacked search results is an environment failure."""
    if classes and all(c in ENV_CASE_CLASSES for c in classes):
        a.outcome = INVALID_ENVIRONMENT
        a.reasons.append(f"all {len(classes)} executed cases had no usable search results")


# ------------------------------------------------------------------ report kinds
def assess(
    kind: str,
    report: dict[str, Any] | None,
    *,
    spec: dict[str, Any] | None = None,
    probe: dict[str, Any] | None = None,
    expected_objectives: list[str] | None = None,
) -> Assessment:
    spec = (spec or load_spec())[kind]
    a = Assessment(kind=kind, outcome=VALID_PASS)
    if report is None:
        a.outcome = EXECUTION_FAILURE
        a.reasons.append("report missing or unreadable")
        return a
    missing_keys = [k for k in spec.get("required_keys", []) if _get(report, k) is None]
    cases = report.get("cases")
    if missing_keys or not isinstance(cases, list):
        a.outcome = EXECUTION_FAILURE
        a.reasons.append(f"malformed report: missing {missing_keys or ['cases']}")
        return a
    bad_metrics = [k for k in spec.get("numeric_keys", []) if _ratio(_get(report, k)) is None]
    if bad_metrics:
        a.outcome = EXECUTION_FAILURE
        a.reasons.append(f"malformed metrics: {bad_metrics}")
        return a

    expected = expected_objectives if expected_objectives is not None else spec.get("objectives")
    if "variants" in spec:
        variants = spec["variants"]
        seen = {(c.get("objective"), c.get("variant")) for c in cases}
        if expected is not None:
            want = {(o, v) for o in expected for v in variants}
            absent = sorted(want - seen)
            if absent:
                a.outcome = INCOMPLETE
                a.reasons.append(f"{len(absent)} required objective/variant pair(s) not executed")
        classes: list[str] = []
        for c in cases:
            if spec.get("search_backed", True):
                classes.append(classify_search_case(c))
            else:
                classes.append("ok")
        if a.outcome == INCOMPLETE:
            a.case_classes, a.samples_total = _count(classes), len(classes)
            _environment_first(a, classes)
            return a
        per_variant_min = spec["min_valid_cases_per_variant"]
        a.samples_required = per_variant_min * len(variants)
        _decide(a, classes, min_valid=0, probe=probe)
        for v in variants:
            vc = [cl for c, cl in zip(cases, classes, strict=True) if c.get("variant") == v]
            ok = sum(cl in VALID_CASE_CLASSES for cl in vc)
            if a.outcome in GATE_PASSING and ok < per_variant_min:
                env = sum(cl in ENV_CASE_CLASSES for cl in vc)
                a.outcome = INVALID_ENVIRONMENT if env else INCOMPLETE
                a.reasons.append(f"variant {v}: {ok} valid < {per_variant_min} required")
        a.samples_required = per_variant_min * len(variants)
    else:
        objectives = [c.get("objective") for c in cases]
        if expected is not None:
            absent = [o for o in expected if o not in objectives]
            if absent:
                a.outcome = INCOMPLETE
                a.reasons.append(f"{len(absent)} required objective(s) not executed: {absent[:3]}")
        if len(cases) < spec.get("min_cases", 1):
            a.outcome = INCOMPLETE
            a.reasons.append(f"{len(cases)} case(s) < {spec.get('min_cases', 1)} required")
        if spec.get("search_backed", False):
            classes = [classify_search_case(c) for c in cases]
        else:
            classes = ["failed" if c.get("status") == "FAILED" else "ok" for c in cases]
        if a.outcome == INCOMPLETE:
            a.case_classes, a.samples_total = _count(classes), len(classes)
            a.samples_valid = sum(cl in VALID_CASE_CLASSES for cl in classes)
            _environment_first(a, classes)
            return a
        _decide(a, classes, min_valid=spec.get("min_valid_cases", len(cases)), probe=probe)

    if a.outcome not in GATE_PASSING:
        return a
    misses, malformed = _check_targets(report, spec.get("targets", {}))
    if malformed:
        a.outcome = EXECUTION_FAILURE
        a.reasons += malformed
        return a
    if misses:
        a.outcome = VALID_TARGET_MISS
        a.target_misses = misses
    return a


# ------------------------------------------------------------------ provider probe
def probe_searxng(url: str, query: str = "test", timeout_s: float = 10.0) -> dict[str, Any]:
    """One JSON search against a local SearXNG; usable only if it returns at least one result."""
    q = urllib.parse.urlencode({"q": query, "format": "json"})
    target = f"{url.rstrip('/')}/search?{q}"
    if urllib.parse.urlsplit(target).scheme not in ("http", "https"):
        return {"usable": False, "reason": "probe URL must be http(s)", "results": 0}
    try:
        with urllib.request.urlopen(target, timeout=timeout_s) as resp:
            body = json.loads(resp.read(5_000_000).decode("utf-8"))
    except Exception as exc:  # any failure is an unusable environment, recorded with its type
        return {"usable": False, "reason": f"{type(exc).__name__}: {exc}"[:300], "results": 0}
    results = body.get("results") if isinstance(body, dict) else None
    n = len(results) if isinstance(results, list) else 0
    unresponsive = body.get("unresponsive_engines", []) if isinstance(body, dict) else []
    return {
        "usable": n > 0,
        "reason": "ok" if n > 0 else "provider returned no results",
        "results": n,
        "unresponsive_engines": [str(e[0]) if isinstance(e, list) and e else str(e) for e in unresponsive][
            :20
        ],
    }


def _read_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def to_markdown(a: Assessment, label: str) -> str:
    lines = [
        f"### Benchmark validity: {label}",
        "",
        f"- Outcome: **{a.outcome}** (gate {'passes' if a.gate_passes else 'FAILS'})",
        f"- Valid samples: {a.samples_valid}/{a.samples_total} (required {a.samples_required})",
        f"- Case classes: {a.case_classes}",
    ]
    lines += [f"- Reason: {r}" for r in a.reasons]
    lines += [f"- Target missed: {m}" for m in a.target_misses]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True, type=Path)
    g = sub.add_parser("gate")
    g.add_argument(
        "--kind",
        required=True,
        choices=[
            "live",
            "fixture",
            "baseline",
            "baseline_live",
            "representation",
            "representation_live",
            "load",
            "telemetry_overhead",
            "source_discovery",
            "isolation",
            "documents",
            "ranking",
        ],
    )
    g.add_argument("--report", required=True, type=Path)
    g.add_argument("--probe", type=Path)
    g.add_argument("--out", required=True, type=Path)
    g.add_argument("--label", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "probe":
        res = probe_searxng(args.url)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(res, indent=2))
        print(json.dumps(res))
        return 0  # the gate, not the probe, fails the job: later steps still collect diagnostics
    probe = _read_json(args.probe) if args.probe else None
    if args.probe and probe is None:
        probe = {"usable": False, "reason": "probe file missing"}
    a = assess(args.kind, _read_json(args.report), probe=probe)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(a.to_dict(), indent=2))
    print(to_markdown(a, args.label or str(args.report)))
    if a.outcome == VALID_TARGET_MISS:
        print(f"::warning::{args.label or args.report}: VALID_TARGET_MISS: {'; '.join(a.target_misses)}")
    elif not a.gate_passes:
        print(f"::error::{args.label or args.report}: {a.outcome}: {'; '.join(a.reasons)}")
    return 0 if a.gate_passes else 1


if __name__ == "__main__":
    sys.exit(main())
