"""Fireworks bounded inference pilot: command line (FIREWORKS_BENCHMARK_DIRECTIVE.md).

    python benchmarks/fireworks_pilot/run_pilot.py status
    python benchmarks/fireworks_pilot/run_pilot.py init
    python benchmarks/fireworks_pilot/run_pilot.py run --stage smoke --owner-billing-confirmed
    python benchmarks/fireworks_pilot/run_pilot.py export
    python benchmarks/fireworks_pilot/run_pilot.py write-off --id N --evidence "..."
    python benchmarks/fireworks_pilot/run_pilot.py clear-halt --reason "..."

``run`` is the only command that sends paid requests. It refuses unless:

- the environment check passes (a Codespace, not CI, with the credential set);
- ``--owner-billing-confirmed`` is given (the owner confirmed the account, balance, no auto
  reload and a provider spending limit; directive §5);
- no halt is active;
- the ledger has room for the whole objective at the worst case before each objective starts.

Sessions run one at a time. Records go to ``--out`` (sanitized: no credential, no headers).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from harness import CONDITIONS, SENSITIVITY, Harness, Limits, summarize  # noqa: E402
from ledger import BenchmarkLock, BudgetRefused, Halted, Ledger, LedgerError, Rates, usd  # noqa: E402
from provider import FireworksClient, PaidExecutionRefused, check_environment  # noqa: E402

REPO = HERE.parents[1]
# GPT-OSS 120B (the directive's suggestion) is not deployed on serverless (HTTP 404, 2026-12-08);
# the owner selected GLM 5.3 Flash. The model comes from pricing.json "default_model".
MODEL = json.loads((Path(__file__).resolve().parent / "pricing.json").read_text())["default_model"]
DEFAULT_LEDGER = REPO / "benchmarks/reports/fireworks_pilot/ledger.sqlite3"
DEFAULT_OUT = REPO / "benchmarks/reports/fireworks_pilot"
SEED = 20261208
MAX_OBJECTIVES = 30
MAX_SESSIONS = 90


def load_pricing() -> dict[str, Any]:
    return json.loads((HERE / "pricing.json").read_text())


def objectives(stage: str) -> list[dict[str, Any]]:
    spec = json.loads((HERE / "objectives.json").read_text())["stages"]
    order = ["smoke", "pilot", "broad"]
    if stage not in order:
        raise SystemExit(f"unknown stage {stage}")
    return list(spec[stage])


def sessions_done(
    ledger: Ledger, model: str = "", conditions: tuple[str, ...] = CONDITIONS
) -> tuple[set[str], int]:
    """Objectives already run with ``model`` under any of ``conditions`` (no repeated trials), and
    sessions of any model (all count toward the 90-session scope)."""
    rows = ledger.rows()
    done = {r["objective"] for r in rows if r["model"] == (model or MODEL) and r["condition"] in conditions}
    return done, len({r["session"] for r in rows if r["condition"] != "DEBIT"})  # debits are not sessions


def cmd_run(args: argparse.Namespace) -> int:
    if not args.owner_billing_confirmed:
        raise SystemExit(
            "refused: pass --owner-billing-confirmed only after the owner confirmed the Fireworks "
            "account, balance, auto-reload off and a provider spending limit (directive section 5)"
        )
    check_environment()
    pricing = load_pricing()
    rates = Rates.from_pricing(pricing, MODEL)
    out = Path(args.out)
    (out / "sessions").mkdir(parents=True, exist_ok=True)
    with BenchmarkLock(args.ledger):
        ledger = Ledger(args.ledger)
        stale = ledger.recover_stale()
        if stale:
            print(f"recovered stale requests {stale}; check status before continuing", file=sys.stderr)
        if ledger.active_halt():
            raise SystemExit(f"halted: {ledger.active_halt()}")
        client = FireworksClient(timeout_s=Limits().request_timeout_s)
        conditions = tuple(args.conditions.split(",")) if args.conditions else CONDITIONS
        rounds = {c: SENSITIVITY[c][1] for c in conditions if c in SENSITIVITY}
        harness = Harness(ledger=ledger, rates=rates, send=client.send)
        done_objectives, n_sessions = sessions_done(ledger, MODEL, conditions)
        rng = random.Random(f"{SEED}-{args.stage}")
        rows: list[dict[str, Any]] = []
        try:
            for item in objectives(args.stage):
                if item["id"] in done_objectives:
                    print(f"skip {item['id']}: already run (no repeated trials)")
                    continue
                if n_sessions + len(conditions) > MAX_SESSIONS:
                    print("authorized session scope exhausted")
                    break
                if not harness.can_start_objective(len(conditions)):
                    print(f"stop: remaining {usd(ledger.remaining())} below the worst case for 3 sessions")
                    break
                conds = list(conditions)
                rng.shuffle(conds)
                for order, cond in enumerate(conds):
                    harness.limits = Limits(max_rounds=rounds.get(cond, Limits().max_rounds))
                    sid = f"{item['id']}-{cond}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
                    try:
                        res = harness.run_session(item, cond, session_id=sid)
                    finally:
                        n_sessions += 1
                    row = summarize(item, res) | {"order": order, "session": sid, "stage": args.stage}
                    rows.append(row)
                    rec = {
                        "summary": row,
                        "requests": res.requests,
                        "tool_calls": res.tool_calls,
                        "transcript": res.transcript,
                    }
                    (out / "sessions" / f"{sid}.json").write_text(json.dumps(rec, indent=1, default=str))
                    print(
                        json.dumps(
                            {
                                k: row[k]
                                for k in (
                                    "objective",
                                    "condition",
                                    "outcome",
                                    "answer_correct",
                                    "prompt_tokens",
                                    "completion_tokens",
                                    "tool_calls",
                                )
                            }
                        )
                    )
                done_objectives.add(item["id"])
        except (Halted, BudgetRefused, PaidExecutionRefused, LedgerError) as exc:
            print(f"STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr)
        finally:
            client.close()
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            (out / f"run-{args.stage}-{stamp}.json").write_text(
                json.dumps(
                    {
                        "stage": args.stage,
                        "model": MODEL,
                        "seed": SEED,
                        "limits": Limits().__dict__,
                        "rows": rows,
                        "ledger_totals": ledger.totals(),
                    },
                    indent=1,
                    default=str,
                )
            )
            (out / "ledger_export.json").write_text(json.dumps(ledger.export(), indent=1, default=str))
            print(json.dumps(ledger.totals()))
            ledger.close()
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    pricing = load_pricing()
    Rates.from_pricing(pricing, MODEL)  # refuse unknown or inexact pricing before creating anything
    export = Path(args.out) / "ledger_export.json"
    if export.exists():
        raise SystemExit(f"{export} exists: a ledger was used before; it is never re-created")
    lg = Ledger.init_ledger(Path(args.ledger), model=MODEL, pricing_ref=pricing)
    # the committed export anchors the ledger: once it exists, init is refused (no budget reset)
    export.parent.mkdir(parents=True, exist_ok=True)
    export.write_text(json.dumps(lg.export(), indent=1, default=str))
    lg.close()
    print(f"created {args.ledger} and {export}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["status", "init", "run", "export", "write-off", "clear-halt"])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--stage", default="smoke")
    ap.add_argument("--conditions", default="", help="default A,B,Bc; A8 = sensitivity condition")
    ap.add_argument("--owner-billing-confirmed", action="store_true")
    ap.add_argument("--id", type=int)
    ap.add_argument("--evidence", default="")
    ap.add_argument("--reason", default="")
    args = ap.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "run":
        return cmd_run(args)
    ledger = Ledger(Path(args.ledger))
    try:
        if args.command == "write-off":
            ledger.write_off(int(args.id), args.evidence)
        elif args.command == "clear-halt":
            ledger.clear_halt(args.reason)
        elif args.command == "export":
            (Path(args.out) / "ledger_export.json").write_text(
                json.dumps(ledger.export(), indent=1, default=str)
            )
        print(json.dumps(ledger.totals(), indent=1))
    finally:
        ledger.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
