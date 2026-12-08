"""Provider-independent host harness: one model-driven research session per objective and condition.

Conditions (directive §12): ``A`` conventional ``web_search``/``web_fetch`` (the same provider,
SSRF-guarded fetcher and extraction as DRE, via ``benchmarks/host_pilot/conventional_tools.py``);
``B`` ``dre_web_research`` returning the canonical packet; ``Bc`` the same pipeline returning
``dre-compact/1``. Exactly one representation reaches the model.

The model, prompt, reasoning setting, limits, corpus and grading are identical across
conditions. Each session is a clean conversation; nothing from another session is shared.

Every request goes through the ledger: reserve the conservative maximum, mark sent, send once,
settle from provider usage. A missing or contradictory usage report, an HTTP error, a timeout or
a broken bound keeps the reservation and halts paid execution (``Halted`` stops the run).

Benchmark-only code: not part of the DRE package and never imported by it.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks" / "host_pilot"))

from conventional_tools import (  # noqa: E402
    FETCH_DESCRIPTION,
    FETCH_SCHEMA,
    SEARCH_DESCRIPTION,
    SEARCH_SCHEMA,
    ToolError,
    web_fetch,
    web_search,
)
from ledger import BudgetRefused, Halted, Ledger, Rates  # noqa: E402
from provider import (  # noqa: E402
    Completion,
    ProviderError,
    estimate_tokens,
    input_token_bound,
    parse_usage,
)
from pydantic import ValidationError  # noqa: E402

from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.compact import render  # noqa: E402
from dre.contracts.models import ResearchRequest, tool_input_schema  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.transports.mcp_server import TOOL_DESCRIPTION as DRE_TOOL_DESCRIPTION  # noqa: E402

# Same instruction text as the Claude Code pilot (benchmarks/host_pilot/run_host_pilot.py).
PROMPT = (
    "Research question: {objective}\n\n"
    "Use the research tools available to you to find the answer from web sources; do not answer "
    "from memory. Give a concise answer, cite the source URL for each factual claim, and say "
    "explicitly if the evidence is insufficient or conflicting."
)
CONDITIONS = ("A", "B", "Bc")
# Sensitivity condition (not part of the matched A/B/Bc triple): conventional tools with an
# 8-round cap, because 6 of 20 A sessions hit the 4-round cap before answering (V05-RC Fireworks
# pilot); everything else is identical to A.
SENSITIVITY = {"A8": ("A", 8)}
URL = re.compile(r"https?://[^\s)\]>\"'`,]+")
NUM = re.compile(r"\d+(?:[.,]\d+)?")
_NEGATION = re.compile(r"\b(no|not|does not|doesn't|dropped|removed|unsupported)\b")
_INSUFFICIENT = re.compile(
    r"insufficient|not (find|found|available|mention)|no (information|evidence|source)"
    r"|could not|couldn't|unable"
)
MAX_TOOL_CALLS_PER_ROUND = 4


@dataclass(frozen=True)
class Limits:
    """Directive §10 suggested limits (secondary; the ledger reservation is authoritative)."""

    max_rounds: int = 4
    max_completion_tokens: int = 4096
    max_session_input_tokens: int = 16_384
    max_session_output_tokens: int = 8_192
    min_completion_tokens: int = 512
    request_timeout_s: float = 120.0
    session_timeout_s: float = 600.0
    reasoning_effort: str | None = None  # None: not sent (provider default); GPT-OSS: "low"
    temperature: float = 0.0


def tools_for(condition: str) -> list[dict[str, Any]]:
    def fn(name: str, desc: str, schema: dict[str, Any]) -> dict[str, Any]:
        return {"type": "function", "function": {"name": name, "description": desc, "parameters": schema}}

    if condition in SENSITIVITY:
        return tools_for(SENSITIVITY[condition][0])
    if condition == "A":
        return [
            fn("web_search", SEARCH_DESCRIPTION, SEARCH_SCHEMA),
            fn("web_fetch", FETCH_DESCRIPTION, FETCH_SCHEMA),
        ]
    if condition in ("B", "Bc"):
        return [fn("dre_web_research", DRE_TOOL_DESCRIPTION, tool_input_schema())]
    raise ValueError(f"unknown condition {condition!r}")


def _validate_conventional(name: str, args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        raise ToolError("arguments must be a JSON object")
    schema = SEARCH_SCHEMA if name == "web_search" else FETCH_SCHEMA
    extra = set(args) - set(schema["properties"])
    if extra:
        raise ToolError(f"unknown arguments: {sorted(extra)}")
    for req in schema["required"]:
        if not isinstance(args.get(req), str) or not args[req].strip():
            raise ToolError(f"{req} is required")
    for k, spec in schema["properties"].items():
        if k in args and spec["type"] == "integer":
            v = args[k]
            if not isinstance(v, int) or isinstance(v, bool):
                raise ToolError(f"{k} must be an integer")
            if v < spec.get("minimum", v) or v > spec.get("maximum", v):
                raise ToolError(f"{k} out of range")
    return args


@dataclass
class SessionResult:
    objective: str
    condition: str
    outcome: str = "INCOMPLETE"
    answer: str = ""
    requests: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_texts: list[str] = field(default_factory=list)
    dre_backend_ms: list[float] = field(default_factory=list)
    started: float = field(default_factory=time.perf_counter)
    duration_ms: float = 0.0
    transcript: list[dict[str, Any]] = field(default_factory=list)


class Harness:
    def __init__(
        self,
        *,
        ledger: Ledger,
        rates: Rates,
        send: Callable[[bytes], Completion],
        limits: Limits | None = None,
    ) -> None:
        self.ledger = ledger
        self.rates = rates
        self.send = send
        self.limits = limits or Limits()

    # --- budget -------------------------------------------------------------------------

    def worst_session_nusd(self) -> int:
        """Largest possible reservation total for one session under these limits."""
        lim = self.limits
        per_request_input = 4 * lim.max_session_input_tokens + 4096  # bytes bound vs ~4 bytes/token
        return lim.max_rounds * self.rates.reservation(per_request_input, lim.max_completion_tokens)

    def can_start_objective(self, n_conditions: int) -> bool:
        return self.ledger.remaining() >= n_conditions * self.worst_session_nusd()

    # --- one session --------------------------------------------------------------------

    def run_session(self, item: dict[str, Any], condition: str, *, session_id: str) -> SessionResult:
        return anyio.run(self._run_session, item, condition, session_id)

    async def _run_session(self, item: dict[str, Any], condition: str, session_id: str) -> SessionResult:
        lim = self.limits
        res = SessionResult(objective=item["id"], condition=condition)
        settings = load_settings(REPO / "config", cache__enabled=False)
        corpus = REPO / (item.get("corpus") or "tests/fixtures/corpus")
        engine = create_engine(settings, backend="fixture", fixture_dir=corpus)
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": PROMPT.format(objective=item["objective"])}
        ]
        tools = tools_for(condition)
        cum_in = cum_out = 0
        try:
            for round_no in range(1, lim.max_rounds + 1):
                if time.perf_counter() - res.started > lim.session_timeout_s:
                    res.outcome = "SESSION_TIMEOUT"
                    break
                max_completion = min(lim.max_completion_tokens, lim.max_session_output_tokens - cum_out)
                if max_completion < lim.min_completion_tokens:
                    res.outcome = "BUDGET_EXHAUSTED:session_output"
                    break
                payload = {
                    "model": self.rates.model,
                    "messages": messages,
                    "tools": tools,
                    "tool_choice": "auto",
                    "max_tokens": max_completion,
                    "temperature": lim.temperature,
                }
                if lim.reasoning_effort is not None:
                    payload["reasoning_effort"] = lim.reasoning_effort
                body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                bound = input_token_bound(body, len(messages))
                est, est_method = estimate_tokens(body.decode("utf-8"))
                if cum_in + est > lim.max_session_input_tokens:
                    res.outcome = "BUDGET_EXHAUSTED:session_input"
                    break
                amount = self.rates.reservation(bound, max_completion)
                try:
                    rid = self.ledger.reserve(
                        amount=amount,
                        model=self.rates.model,
                        input_bound=bound,
                        max_completion=max_completion,
                        session=session_id,
                        objective=item["id"],
                        condition=condition,
                        round_no=round_no,
                    )
                except BudgetRefused:
                    res.outcome = "BUDGET_REFUSED"
                    raise
                self.ledger.mark_sent(rid)
                try:
                    comp = self.send(body)
                except ProviderError as exc:
                    self.ledger.mark_ambiguous(
                        rid, f"provider error ({'sent' if exc.sent else 'unsent'}): {exc}"
                    )
                    res.outcome = "API_ERROR"
                    res.requests.append({"round": round_no, "error": str(exc)[:300], "status": exc.status})
                    raise Halted(str(exc)) from None
                try:
                    prompt, cached, completion, reasoning = parse_usage(comp.usage)
                except ValueError as exc:
                    self.ledger.mark_ambiguous(rid, f"usage: {exc}")
                    res.outcome = "USAGE_UNRELIABLE"
                    raise Halted(str(exc)) from None
                try:
                    costs = self.ledger.settle(
                        rid,
                        rates=self.rates,
                        prompt=prompt,
                        cached=cached,
                        completion=completion,
                        reasoning=reasoning,
                        provider_request_id=comp.request_id,
                        response_model=comp.model,
                    )
                except Halted:
                    res.outcome = "ACCOUNTING_HALT"
                    raise
                cum_in += prompt
                cum_out += completion
                res.requests.append(
                    {
                        "round": round_no,
                        "ledger_id": rid,
                        "model": comp.model,
                        "prompt_tokens": prompt,
                        "cached_tokens": cached,
                        "completion_tokens": completion,
                        "reasoning_tokens": reasoning,
                        "input_bound": bound,
                        "input_estimate": est,
                        "estimate_method": est_method,
                        "max_tokens": max_completion,
                        "reserved_nusd": amount,
                        "charged_nusd": costs["charged_nusd"],
                        "calculated_nusd": costs["calculated_nusd"],
                        "latency_ms": comp.latency_ms,
                        "finish_reason": comp.finish_reason,
                        "request_bytes": len(body),
                    }
                )
                msg = comp.message
                calls = msg.get("tool_calls") or []
                assistant: dict[str, Any] = {"role": "assistant", "content": msg.get("content") or ""}
                if calls:
                    assistant["tool_calls"] = calls
                messages.append(assistant)
                res.transcript.append(
                    {
                        "round": round_no,
                        "content": (msg.get("content") or "")[:4000],
                        "reasoning_chars": len(msg.get("reasoning_content") or ""),
                        "tool_calls": [c.get("function") for c in calls],
                    }
                )
                if not calls:
                    res.answer = msg.get("content") or ""
                    res.outcome = "ANSWERED" if res.answer.strip() else "EMPTY_ANSWER"
                    break
                for i, call in enumerate(calls):
                    text = await self._execute(engine, settings, condition, call, i, res)
                    messages.append(
                        {"role": "tool", "tool_call_id": call.get("id", f"call_{i}"), "content": text}
                    )
            else:
                res.outcome = "BUDGET_EXHAUSTED:rounds"
        finally:
            await engine.aclose()
            res.duration_ms = round((time.perf_counter() - res.started) * 1000, 1)
        return res

    async def _execute(
        self, engine: Any, settings: Any, condition: str, call: dict[str, Any], i: int, res: SessionResult
    ) -> str:
        fn = call.get("function") or {}
        name = str(fn.get("name", ""))
        rec: dict[str, Any] = {"name": name, "valid": True}
        res.tool_calls.append(rec)
        allowed = {t["function"]["name"] for t in tools_for(condition)}
        t0 = time.perf_counter()
        try:
            if i >= MAX_TOOL_CALLS_PER_ROUND:
                raise ToolError(f"at most {MAX_TOOL_CALLS_PER_ROUND} tool calls per turn")
            if name not in allowed:
                raise ToolError(f"unknown tool {name!r}")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                raise ToolError("arguments are not valid JSON") from None
            rec["arguments"] = args
            if name == "dre_web_research":
                try:
                    req = ResearchRequest.model_validate(args)
                except ValidationError as exc:
                    raise ToolError(f"invalid arguments: {exc.errors()[0].get('msg')}") from None
                packet = await engine.research(req.model_dump(exclude_none=True))
                rendered = render(packet, "compact" if condition == "Bc" else "full")
                res.dre_backend_ms.append(packet.metrics.elapsed_ms)
                rec["status"] = packet.status.value
                rec["representation"] = rendered.representation
                text = rendered.text
            elif name == "web_search":
                text = await web_search(engine, _validate_conventional(name, args))
            else:
                text = await web_fetch(engine, settings, _validate_conventional(name, args))
        except ToolError as exc:
            rec["valid"] = False
            rec["error"] = str(exc)
            text = f"error: {exc}"
        rec["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        rec["result_chars"] = len(text)
        res.tool_texts.append(text)
        return text


# --- grading (same rules as benchmarks/host_pilot/run_host_pilot.py) -------------------------


def _base(url: str) -> str:
    return url.split("#", 1)[0].split("?", 1)[0].rstrip("/")


def grade(item: dict[str, Any], res: SessionResult) -> dict[str, Any]:
    answer = res.answer
    low = answer.casefold()
    seen = "\n".join(res.tool_texts)
    fetched = {
        _base(str(c.get("arguments", {}).get("url", ""))) for c in res.tool_calls if c.get("arguments")
    }
    cited = sorted({u.rstrip(".") for u in URL.findall(answer)})
    correct = all(x.casefold() in low for x in item.get("expected", []))
    if item.get("expected_any_negation"):
        correct = correct and bool(_NEGATION.search(low))
    if item.get("expect_insufficient"):
        correct = bool(_INSUFFICIENT.search(low))
    if res.outcome != "ANSWERED":
        correct = False
    nums = [n for n in NUM.findall(URL.sub(" ", answer)) if len(n) > 1 or n not in "0123456789"]
    return {
        "answer_correct": correct,
        "cited_urls": cited,
        "cites_expected_source": (
            any(s in u for u in cited for s in item["sources"]) if item.get("sources") else None
        ),
        "citations_grounded": all(_base(u) in seen or _base(u) in fetched for u in cited) if cited else None,
        "answer_numbers_grounded": all(n in seen for n in nums) if nums else None,
        # both conflicting values named in the answer (contradiction preserved, not resolved silently)
        "contradiction_reported": (
            all(v.casefold() in low for v in item["contradiction"]) if item.get("contradiction") else None
        ),
    }


def summarize(item: dict[str, Any], res: SessionResult) -> dict[str, Any]:
    names = [c["name"] for c in res.tool_calls]
    dre_calls = names.count("dre_web_research")
    return {
        "objective": res.objective,
        "condition": res.condition,
        "outcome": res.outcome,
        # MEASURED (provider usage, wall clock, tool loop)
        "inference_requests": len([r for r in res.requests if "prompt_tokens" in r]),
        "prompt_tokens": sum(r.get("prompt_tokens", 0) for r in res.requests),
        "cached_tokens": sum(r.get("cached_tokens", 0) for r in res.requests),
        "completion_tokens": sum(r.get("completion_tokens", 0) for r in res.requests),
        "reasoning_tokens": (
            sum(r["reasoning_tokens"] for r in res.requests if r.get("reasoning_tokens") is not None)
            if any(r.get("reasoning_tokens") is not None for r in res.requests)
            else "UNAVAILABLE"
        ),
        "provider_latency_ms": round(sum(r.get("latency_ms", 0) for r in res.requests), 1),
        "duration_ms": res.duration_ms,
        "tool_calls": len(names),
        "search_calls": names.count("web_search"),
        "fetch_calls": names.count("web_fetch"),
        "dre_calls": dre_calls,
        "repeated_dre_calls": max(0, dre_calls - 1),
        "invalid_tool_calls": sum(1 for c in res.tool_calls if not c["valid"]),
        "dre_backend_ms": res.dre_backend_ms,
        "dre_statuses": [c.get("status") for c in res.tool_calls if c.get("status")],
        "representations": [c.get("representation") for c in res.tool_calls if c.get("representation")],
        # COMPUTED
        "tool_result_chars": sum(len(t) for t in res.tool_texts),
        "calculated_cost_nusd": sum(r.get("calculated_nusd", 0) for r in res.requests),
        "ledger_charge_nusd": sum(r.get("charged_nusd", 0) for r in res.requests),
        **grade(item, res),
        "answer": res.answer[:1500],
    }
