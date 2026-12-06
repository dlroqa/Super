"""Model-driven host pilot: Claude Code with DRE (Baseline B) vs conventional tools (Baseline A).

Runs the real Claude Code CLI non-interactively (``claude -p``) once per objective and condition,
in a clean, empty temporary directory with:

* no session persistence, no built-in tools (``--tools ""``), only the MCP server given here
  (``--strict-mcp-config``), only that server's tools allowed, a turn cap and a timeout;
* the same model, prompt, provider/corpus and citation requirement in both conditions;
* condition order alternated per objective (seeded) to reduce order bias.

It uses the Claude Code login that already exists on the machine (no API key is read or set,
nothing is sent to CI). Every metric in the report is labelled:

* MEASURED   - reported by Claude Code (usage, turns, durations) or observed in the stream
* COMPUTED   - derived deterministically from captured data (answer grading, result sizes)
* ESTIMATED  - Claude Code's ``total_cost_usd`` (an API-price estimate, not a bill)
* UNAVAILABLE - not exposed by the CLI (e.g. reasoning tokens when not reported)

Raw stream records are kept per run, with the local user, paths and session ids removed.

Conditions: ``A`` conventional ``web_search``/``web_fetch``; ``B`` DRE, canonical packet;
``Bc`` DRE, ``dre-compact/1`` (ADR-0015; same pipeline, ``DRE_REPRESENTATION=compact``);
``Bcs`` the same as ``Bc`` with authoritative discovery on (ADR-0020; a per-session copy of
``config/`` with ``ranking.authoritative_discovery: true``, passed as ``DRE_CONFIG_DIR``). Bc vs
Bcs is the V04 §31 comparison. An objective may name its own fixture ``corpus``.
For B and Bc the DRE backend time comes from the server's per-session audit log
(``DRE_AUDIT_LOG``), which also records the representation served.

Authorization guard (V03 §14): a session whose init event reports an ``apiKeySource`` other than
``none`` (i.e. API-key billing rather than the existing subscription login) stops the run.
Existing raw records are never overwritten.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from dre.compression.extractive import estimate_tokens  # noqa: E402

PROMPT = (
    "Research question: {objective}\n\n"
    "Use the research tools available to you to find the answer from web sources; do not answer "
    "from memory. Give a concise answer, cite the source URL for each factual claim, and say "
    "explicitly if the evidence is insufficient or conflicting."
)
# Child sessions must not inherit this session's identity or IPC channels.
STRIP_ENV = re.compile(r"^(CLAUDECODE|CLAUDE_CODE_.*|CLAUDE_AGENT_SDK_.*|CLAUDE_PID|CLAUDE_EFFORT)$")
URL = re.compile(r"https?://[^\s)\]>\"'`,]+")
NUM = re.compile(r"\d+(?:[.,]\d+)?")
_NEGATION = re.compile(r"\b(no|not|does not|doesn't|dropped|removed|unsupported)\b")
_INSUFFICIENT = re.compile(
    r"insufficient|not (find|found|available|mention)|no (information|evidence|source)"
    r"|could not|couldn't|unable"
)
_INPUT_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
_PROGRESS = ("id", "condition", "answer_correct", "tool_invocations", "inference_rounds",
             "total_input_tokens", "output_tokens", "duration_ms", "is_error")  # fmt: skip


DRE_CONDITIONS = ("B", "Bc", "Bcs")


def discovery_config(dest: Path) -> Path:
    """A copy of ``config/`` with authoritative discovery switched on (condition Bcs)."""
    shutil.copytree(REPO / "config", dest)
    rk = dest / "ranking.yaml"
    text = rk.read_text(encoding="utf-8")
    if "authoritative_discovery: false" not in text:
        raise SystemExit("config/ranking.yaml no longer has 'authoritative_discovery: false'")
    rk.write_text(
        text.replace("authoritative_discovery: false", "authoritative_discovery: true"), encoding="utf-8"
    )
    return dest


def mcp_config(
    condition: str,
    backend: str,
    audit_log: str | None = None,
    *,
    corpus_dir: str | None = None,
    config_dir: str | None = None,
) -> dict[str, Any]:
    py = sys.executable
    env = {"PYTHONPATH": str(REPO / "src"), "DRE_CACHE_ENABLED": "0"}
    if backend == "searxng":
        env["DRE_SEARXNG_URL"] = os.environ.get("DRE_SEARXNG_URL", "http://127.0.0.1:8888")
    if os.environ.get("PILOT_TOOL_LOG"):
        env["PILOT_TOOL_LOG"] = os.environ["PILOT_TOOL_LOG"]
    fixture_dir = str(REPO / (corpus_dir or "tests/fixtures/corpus"))
    corpus = ["--fixture-dir", fixture_dir] if backend == "fixture" else []
    if condition in DRE_CONDITIONS:
        args = ["-m", "dre.transports.mcp_server", "--transport", "stdio", "--backend", backend,
                "--no-cache", *corpus]  # fmt: skip
        env["DRE_MCP_TEXT_CONTENT"] = os.environ.get("PILOT_DRE_TEXT_CONTENT", "json")
        env["DRE_REPRESENTATION"] = "compact" if condition in ("Bc", "Bcs") else "full"
        if condition == "Bcs":
            if not config_dir:
                raise ValueError("condition Bcs needs a config_dir with authoritative discovery on")
            env["DRE_CONFIG_DIR"] = config_dir
        if audit_log:
            env["DRE_AUDIT_LOG"] = audit_log
    else:
        server = str(REPO / "benchmarks/host_pilot/conventional_tools_server.py")
        args = [server, "--backend", backend, *corpus]
    return {"mcpServers": {"research": {"command": py, "args": args, "env": env}}}


def allowed(condition: str) -> str:
    if condition in DRE_CONDITIONS:
        return "mcp__research__dre_web_research"
    return "mcp__research__web_search,mcp__research__web_fetch"


def sanitize(text: str, cwd: str) -> str:
    for secret in {cwd, str(Path.home()), str(REPO), os.environ.get("USER", "") or "\0"}:
        text = text.replace(secret, "<redacted>")
    return re.sub(r'"(session_id|uuid|email|account[^"]*)":\s*"[^"]*"', r'"\1":"<redacted>"', text)


def run_one(claude: str, model: str, item: dict[str, Any], condition: str, raw_dir: Path,
            max_turns: int, timeout_s: int) -> dict[str, Any]:  # fmt: skip
    cwd = tempfile.mkdtemp(prefix="dre-pilot-")
    cfg = Path(cwd) / "mcp.json"
    audit_log = str(Path(cwd) / "audit.jsonl")
    config_dir = str(discovery_config(Path(cwd) / "config")) if condition == "Bcs" else None
    cfg.write_text(
        json.dumps(
            mcp_config(
                condition, item["backend"], audit_log, corpus_dir=item.get("corpus"), config_dir=config_dir
            )
        )
    )
    env = {k: v for k, v in os.environ.items() if not STRIP_ENV.match(k)}
    cmd = [claude, "-p", PROMPT.format(objective=item["objective"]), "--model", model,
           "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--strict-mcp-config", "--mcp-config", str(cfg), "--tools", "",
           "--allowedTools", allowed(condition), "--max-turns", str(max_turns),
           "--setting-sources", "project"]  # fmt: skip
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout_s)
        out, err, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err, rc = "timeout", -1
    wall_ms = (time.perf_counter() - t0) * 1000
    raw = raw_dir / f"{item['id']}-{condition}.jsonl"
    if raw.exists():
        raise SystemExit(f"refusing to overwrite existing raw record {raw}")
    raw.write_text(sanitize(out, cwd))
    audit = []
    if Path(audit_log).is_file():
        for line in Path(audit_log).read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("event") == "research":
                audit.append({k: rec.get(k) for k in ("status", "duration_ms", "representation")})
    shutil.rmtree(cwd, ignore_errors=True)
    row = parse(out, item, condition)
    row.update(wall_ms=round(wall_ms, 1), exit_code=rc, stderr_tail=sanitize(err[-400:], cwd))
    if condition in DRE_CONDITIONS:
        # MEASURED (DRE audit log): backend duration of each research call and the form served
        row["dre_calls_audited"] = audit
        row["dre_backend_ms_audit"] = sum(int(a["duration_ms"] or 0) for a in audit) if audit else None
    return row


def parse(stream: str, item: dict[str, Any], condition: str) -> dict[str, Any]:
    events = []
    for line in stream.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    rounds: dict[str, dict[str, Any]] = {}
    tool_calls: list[dict[str, Any]] = []
    tool_results: list[str] = []
    for e in events:
        msg = e.get("message") or {}
        if e.get("type") == "assistant":
            mid = msg.get("id") or f"anon{len(rounds)}"
            rounds[mid] = msg.get("usage") or rounds.get(mid, {})
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    tool_calls.append({"name": block.get("name"), "input": block.get("input")})
        elif e.get("type") == "user":
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    c = block.get("content")
                    text = (
                        c
                        if isinstance(c, str)
                        else "".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))
                    )
                    tool_results.append(text)
    answer = str(result.get("result") or "")
    fetched = {_base(str(c["input"].get("url", ""))) for c in tool_calls if isinstance(c.get("input"), dict)}
    usage = result.get("usage") or {}
    seen = "\n".join(tool_results)
    cited = sorted({u.rstrip(".") for u in URL.findall(answer)})
    low = answer.casefold()
    expected = item.get("expected", [])
    correct = all(x.casefold() in low for x in expected)
    if item.get("expected_any_negation"):
        correct = correct and bool(_NEGATION.search(low))
    if item.get("expect_insufficient"):
        correct = bool(_INSUFFICIENT.search(low))
    nums = [n for n in NUM.findall(URL.sub(" ", answer)) if len(n) > 1 or n not in "0123456789"]
    dre_ms = None
    if condition in DRE_CONDITIONS:
        for t in tool_results:
            m = re.search(r'"elapsed_ms":\s*(\d+)', t)
            if m:
                dre_ms = (dre_ms or 0) + int(m.group(1))
    return {
        "id": item["id"],
        "backend": item["backend"],
        "condition": condition,
        # MEASURED (Claude Code)
        "model": init.get("model"),
        "tools_offered": [t for t in init.get("tools", []) if t.startswith("mcp__")],
        "mcp_status": [s.get("status") for s in init.get("mcp_servers", [])],
        "num_turns": result.get("num_turns"),
        "duration_ms": result.get("duration_ms"),
        "duration_api_ms": result.get("duration_api_ms"),
        "input_tokens": usage.get("input_tokens"),
        "cache_creation_input_tokens": usage.get("cache_creation_input_tokens"),
        "cache_read_input_tokens": usage.get("cache_read_input_tokens"),
        "output_tokens": usage.get("output_tokens"),
        "reasoning_tokens": usage.get("reasoning_tokens", "UNAVAILABLE"),
        "is_error": result.get("is_error"),
        "stop_reason": result.get("subtype"),
        # MEASURED (stream)
        "inference_rounds": len(rounds),
        "tool_invocations": len(tool_calls),
        "tool_calls": [c["name"] for c in tool_calls],
        "tool_inputs": [c["input"] for c in tool_calls],
        # ESTIMATED
        "cost_estimate_usd": result.get("total_cost_usd"),
        # COMPUTED
        "total_input_tokens": sum(int(usage.get(k) or 0) for k in _INPUT_KEYS),
        "tool_result_chars": len(seen),
        "tool_result_tokens_est": estimate_tokens(seen) if seen else 0,
        "answer_correct": correct,
        "cited_urls": cited,
        "cites_expected_source": (
            any(s in u for u in cited for s in item["sources"]) if item.get("sources") else None
        ),
        # grounded: the cited page's text came back in a tool result, or the model fetched it
        # itself (redirects change the URL shown in the result)
        "citations_grounded": (
            all(_base(u) in seen or _base(u) in fetched for u in cited) if cited else None
        ),
        "answer_numbers_grounded": all(n in seen for n in nums) if nums else None,
        "dre_backend_ms": dre_ms,  # from the canonical packet's metrics; absent in compact form
        # COMPUTED: which representation reached the model (V03 §10: verify, do not assume)
        "tool_result_forms": [
            ("compact" if '"format":"dre-compact/1"' in t else "")
            + ("full" if '"schema_version"' in t else "")
            or "other"
            for t in tool_results
        ],
        "api_key_source": init.get("apiKeySource"),
        "answer": answer[:1500],
    }


def _base(url: str) -> str:
    """URL without fragment or query: a cited '#section-4' is the same page the tool returned."""
    return url.split("#", 1)[0].split("?", 1)[0].rstrip("/")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claude", default=os.environ.get("CLAUDE_BIN", "claude"))
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--set", default="pilot", help="objective set: pilot | expansion | discovery | all")
    ap.add_argument("--only", default="", help="comma-separated objective ids")
    ap.add_argument("--conditions", default="A,B")
    ap.add_argument("--max-turns", type=int, default=16)
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--out", default="benchmarks/reports/host_pilot")
    args = ap.parse_args()
    spec = json.loads((REPO / "benchmarks/host_pilot/objectives.json").read_text())
    items = [*spec["pilot"], *spec["expansion"], *spec["live"]] if args.set == "all" else spec[args.set]
    if args.only:
        items = [i for i in items if i["id"] in args.only.split(",")]
    out = Path(args.out)
    raw_dir = out / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    rows = []
    for item in items:
        conds = args.conditions.split(",")
        rng.shuffle(conds)  # alternate/randomise condition order per objective
        for c in conds:
            row = run_one(args.claude, args.model, item, c, raw_dir, args.max_turns, args.timeout)
            row["order"] = conds.index(c)
            rows.append(row)
            print(json.dumps({k: row[k] for k in _PROGRESS}), flush=True)
            if row.get("api_key_source") != "none":  # unverifiable or API-key billing: stop
                raise SystemExit(f"apiKeySource={row.get('api_key_source')!r}: not verified as the login")
    rep = {
        "kind": "MODEL-DRIVEN PILOT (real Claude Code sessions); small sample, not statistically conclusive",
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "claude_code_version": subprocess.run(
            [args.claude, "--version"], capture_output=True, text=True, check=False
        ).stdout.strip(),
        "model_requested": args.model,
        "seed": args.seed,
        "metric_classes": {
            "MEASURED": "num_turns, duration_ms, duration_api_ms, input/cache/output tokens, "
            "inference_rounds, tool_invocations, mcp_status",
            "COMPUTED": "total_input_tokens, tool_result_chars, tool_result_tokens_est (bytes/3), "
            "answer_correct, citations, numbers grounded",
            "ESTIMATED": "cost_estimate_usd (Claude Code's API-price estimate; not billing data)",
            "UNAVAILABLE": "reasoning tokens unless reported; actual billed cost",
        },
        "rows": rows,
    }
    name = f"pilot-{args.set}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
    (out / name).write_text(json.dumps(rep, indent=2))
    print(out / name)


if __name__ == "__main__":
    main()
