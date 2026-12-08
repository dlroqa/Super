"""v1.0 readiness gate (V05 §30): machine-checkable view over traceability.yaml + v1_readiness.yaml.

    python scripts/readiness_gate.py            # print the verdict and write V1_READINESS.md
    python scripts/readiness_gate.py --check    # CI: register consistent with traceability, file fresh

``--check`` fails only on inconsistency (a missing, stale or contradictory register entry, or a
stale generated file). It never fails because the project is not ready: readiness is reported,
not enforced, and technical readiness is kept separate from administrative and blocked items.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "docs/specifications/traceability.yaml"
REGISTER = ROOT / "docs/specifications/v1_readiness.yaml"
OUT = ROOT / "docs/specifications/V1_READINESS.md"
# "activation": nothing remains unless the requirement's activation condition is introduced
# (CONDITIONALLY_SATISFIED, ADR-0029); such entries are reported separately, never as technical work
REMAINING = {
    "implementation",
    "verification",
    "environment",
    "owner_decision",
    "release_authorization",
    "activation",
}
FIELDS = (
    "status",
    "category",
    "critical",
    "remaining",
    "existing",
    "missing_implementation",
    "missing_verification",
    "security",
    "dependencies",
    "closure",
    "acceptance",
    "platforms",
    "ci_method",
    "owner_decisions",
    "blockers",
)


def load() -> tuple[dict[str, Any], dict[str, Any]]:
    trace = yaml.safe_load(TRACE.read_text(encoding="utf-8"))
    reg = yaml.safe_load(REGISTER.read_text(encoding="utf-8"))
    return trace, reg


def consistency(trace: dict[str, Any], reg: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    reqs = {r["id"]: r for r in trace["requirements"]}
    open_mandatory = {i for i, r in reqs.items() if not r.get("optional") and r["status"] != "VERIFIED"}
    entries = reg.get("outstanding") or []
    ids = [e["id"] for e in entries]
    errs += [f"{i}: listed twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    errs += [
        f"{i}: outstanding mandatory requirement missing from register"
        for i in sorted(open_mandatory - set(ids))
    ]
    for e in entries:
        i = e["id"]
        r = reqs.get(i)
        if r is None:
            errs.append(f"{i}: not in traceability.yaml")
            continue
        if r.get("optional"):
            errs.append(f"{i}: optional requirement in the mandatory register")
        if r["status"] == "VERIFIED":
            errs.append(f"{i}: VERIFIED in traceability but still listed as outstanding")
        if e.get("status") != r["status"]:
            errs.append(f"{i}: register status {e.get('status')} != traceability {r['status']}")
        errs += [f"{i}: missing field {f}" for f in FIELDS if f not in e]
        bad = set(e.get("remaining") or []) - REMAINING
        if bad:
            errs.append(f"{i}: unknown remaining kinds {sorted(bad)}")
        if not e.get("remaining"):
            errs.append(f"{i}: outstanding entry must say what remains")
        if r["status"] == "BLOCKED" and not e.get("blockers"):
            errs.append(f"{i}: BLOCKED without blockers")
        conditional = r["status"] == "CONDITIONALLY_SATISFIED"
        if conditional != (set(e.get("remaining") or []) == {"activation"}):
            errs.append(f"{i}: remaining [activation] if and only if CONDITIONALLY_SATISFIED")
    return errs


def verdict(trace: dict[str, Any], reg: dict[str, Any]) -> dict[str, Any]:
    mand = [r for r in trace["requirements"] if not r.get("optional")]
    counts: dict[str, int] = {}
    for r in mand:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    entries = reg.get("outstanding") or []
    # inference evaluation (blocked by authorization) and administrative items are reported
    # separately and never counted as technical work (V05 §30)
    technical = [
        e["id"]
        for e in entries
        if {"implementation", "verification"} & set(e["remaining"])
        and e.get("category") not in ("inference", "administrative")
    ]
    blocked_eval = [e["id"] for e in entries if e.get("category") == "inference"]
    conditional = [e["id"] for e in entries if set(e["remaining"]) == {"activation"}]
    critical = [e["id"] for e in entries if e.get("critical")]
    owner = [e["id"] for e in entries if "owner_decision" in e["remaining"]]
    release = [e["id"] for e in entries if "release_authorization" in e["remaining"]]
    env = [e["id"] for e in entries if "environment" in e["remaining"]]
    admin = [a for a in reg.get("administrative") or [] if a.get("status") != "SATISFIED"]
    return {
        "mandatory_total": len(mand),
        "mandatory_counts": dict(sorted(counts.items())),
        "technical_open": technical,
        "critical_open": critical,
        "owner_decision": owner,
        "release_authorization": release,
        "environment": env,
        "blocked_evaluation": blocked_eval,
        "conditional": conditional,
        "administrative_open": [a["item"] for a in admin],
        "technically_ready": not critical and not technical,
        "administratively_ready": not admin,
    }


HEADERS = (
    "ID",
    "Status",
    "Requirement (src)",
    "Remaining",
    "Critical",
    "Missing implementation",
    "Missing verification",
    "Closure",
    "Acceptance",
    "Platforms",
    "CI method",
    "Owner decisions",
    "Blockers",
)


def render(trace: dict[str, Any], reg: dict[str, Any]) -> str:
    v = verdict(trace, reg)
    text = {r["id"]: (r["text"], r.get("src", "")) for r in trace["requirements"]}

    def cell(x: Any) -> str:
        if isinstance(x, list):
            x = "; ".join(str(i) for i in x) or "-"
        return str(x).replace("|", "\\|").replace("\n", " ") or "-"

    def row(*cells: Any) -> str:
        return "| " + " | ".join(cell(c) for c in cells) + " |"

    ready = "READY" if v["technically_ready"] else "NOT READY"
    admin = "READY" if v["administratively_ready"] else "BLOCKED"
    blocked = sorted(set(v["blocked_evaluation"]) | set(v["environment"]))
    counts = ", ".join(f"{k} {n}" for k, n in v["mandatory_counts"].items())
    lines = [
        "<!-- GENERATED by scripts/readiness_gate.py from v1_readiness.yaml and traceability.yaml"
        " - do not edit by hand -->",
        "# v1.0 readiness register",
        "",
        f"Baseline: {reg.get('baseline', '-')}. This is an engineering register, not a release decision:",
        "technical readiness, administrative readiness and blocked evaluation are reported separately",
        "(V05 §30). Requirement text is quoted from `traceability.yaml`; the authoritative wording is",
        "the cited specification section.",
        "",
        "## Verdict",
        "",
        row("Gate", "Result", "Open items"),
        "|---|---|---|",
        row("Technical readiness", ready, sorted(set(v["technical_open"]) | set(v["critical_open"]))),
        row(
            "Critical (alone blocks technical readiness)",
            f"{len(v['critical_open'])} open",
            v["critical_open"],
        ),
        row("Owner decisions needed", len(v["owner_decision"]), v["owner_decision"]),
        row("Release authorization needed", len(v["release_authorization"]), v["release_authorization"]),
        row("Blocked evaluation (inference authorization, environment)", len(blocked), blocked),
        row("Administrative readiness", admin, v["administrative_open"]),
        row(
            "Conditionally satisfied (condition absent; fail-closed gate verified; not VERIFIED)",
            len(v["conditional"]),
            v["conditional"],
        ),
        "",
        f"Mandatory requirements: {v['mandatory_total']} ({counts}).",
        "",
        "## Outstanding mandatory requirements",
        "",
        row(*HEADERS),
        "|" + "---|" * len(HEADERS),
    ]
    for e in reg.get("outstanding") or []:
        t, src = text.get(e["id"], ("?", "?"))
        lines.append(
            row(
                e["id"],
                e["status"],
                f"{cell(t)} ({cell(src)})",
                e["remaining"],
                "yes" if e.get("critical") else "no",
                e["missing_implementation"],
                e["missing_verification"],
                e["closure"],
                e["acceptance"],
                e["platforms"],
                e["ci_method"],
                e["owner_decisions"],
                e["blockers"],
            )
        )
    lines += ["", "## Administrative items", "", "| Item | Status | Note |", "|---|---|---|"]
    for a in reg.get("administrative") or []:
        lines.append(f"| {a['item']} | {a['status']} | {cell(a.get('note', ''))} |")
    lines += [
        "",
        "Existing implementation, security implications and dependencies per entry are in",
        "[v1_readiness.yaml](v1_readiness.yaml).",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    trace, reg = load()
    errs = consistency(trace, reg)
    body = render(trace, reg)
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != body:
            errs.append("V1_READINESS.md is stale (run scripts/readiness_gate.py)")
    else:
        OUT.write_text(body, encoding="utf-8")
    v = verdict(trace, reg)
    tech = "READY" if v["technically_ready"] else "NOT READY"
    admin = "READY" if v["administratively_ready"] else "BLOCKED"
    print(f"technical: {tech}; critical open: {v['critical_open']}; administrative: {admin}")
    for e in errs:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
