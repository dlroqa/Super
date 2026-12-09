"""Fireworks pilot spending controls and harness (FIREWORKS_BENCHMARK_DIRECTIVE.md §22).

No network: every request goes to an ``httpx.MockTransport`` that counts calls. These tests run
in GitHub Actions; paid inference never does (the client refuses in CI, which is tested here by
setting CI variables explicitly).
"""

from __future__ import annotations

import importlib
import json
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "benchmarks" / "fireworks_pilot"))

ledger_mod = importlib.import_module("ledger")
provider = importlib.import_module("provider")
harness_mod = importlib.import_module("harness")
run_pilot = importlib.import_module("run_pilot")

Ledger, Rates = ledger_mod.Ledger, ledger_mod.Rates
MODEL = "accounts/fireworks/models/gpt-oss-120b"
KEY = "fw-test-secret-key-0123456789"
PRICING = json.loads((REPO / "benchmarks/fireworks_pilot/pricing.json").read_text())


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for v in provider.CI_VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("CODESPACES", "true")
    monkeypatch.setenv("FIREWORKS_API_KEY", KEY)
    yield


@pytest.fixture
def ledger(tmp_path: Path) -> Iterator[Any]:
    lg = Ledger.init_ledger(tmp_path / "ledger.sqlite3", model=MODEL, pricing_ref=PRICING)
    yield lg
    lg.close()


def rates() -> Any:
    return Rates.from_pricing(PRICING, MODEL)


def _response(
    message: dict[str, Any], prompt: int = 900, completion: int = 120, **usage: Any
) -> dict[str, Any]:
    u = {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion}
    u.update(usage)
    return {
        "id": "req-1",
        "model": MODEL,
        "choices": [{"message": message, "finish_reason": "stop"}],
        "usage": u,
    }


class Scripted:
    """Mock Fireworks endpoint returning scripted responses; records every request."""

    def __init__(self, responses: list[Callable[[httpx.Request], httpx.Response]]) -> None:
        self.responses = list(responses)
        self.calls: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self.responses.pop(0)(request)

    def client(self) -> Any:
        return provider.FireworksClient(transport=httpx.MockTransport(self.handler))


def ok(message: dict[str, Any], **kw: Any) -> Callable[[httpx.Request], httpx.Response]:
    return lambda req: httpx.Response(200, json=_response(message, **kw))


def tool_call(name: str, args: dict[str, Any], cid: str = "call_1") -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        ],
    }


ANSWER = {
    "role": "assistant",
    "content": "Quillon 4.2 was released on 3 June 2025 (https://docs.quillon.example/releases/4.2).",
}
ITEM = {
    "id": "rel-date",
    "backend": "fixture",
    "objective": "When was Quillon 4.2 released?",
    "expected": ["3 June 2025"],
    "sources": ["docs.quillon.example/releases/4.2"],
}


# --- exact money ------------------------------------------------------------------------------


def test_rates_are_exact_integers_in_nano_usd() -> None:
    r = rates()
    assert (r.input_nusd, r.cached_nusd, r.output_nusd) == (150, 15, 600)
    # 1M input + 1M output at the reference rates = $0.75 exactly
    assert r.reservation(1_000_000, 1_000_000) == 750_000_000
    assert r.calculated(prompt=1000, cached=400, output=10) == 600 * 150 + 400 * 15 + 10 * 600
    assert r.conservative(prompt=1000, output=10) == 1000 * 150 + 10 * 600
    assert ledger_mod.usd(750_000_000) == "0.750000000"


@pytest.mark.parametrize(
    "bad",
    [
        {
            "input_usd_per_million": 0.15,
            "cached_input_usd_per_million": "0.015",
            "output_usd_per_million": "0.60",
        },
        {
            "input_usd_per_million": "0.0000001",
            "cached_input_usd_per_million": "0",
            "output_usd_per_million": "1",
        },
        {
            "input_usd_per_million": "0.15",
            "cached_input_usd_per_million": "0.30",
            "output_usd_per_million": "0.60",
        },
        {
            "input_usd_per_million": "-0.15",
            "cached_input_usd_per_million": "0.015",
            "output_usd_per_million": "0.60",
        },
        {"cached_input_usd_per_million": "0.015", "output_usd_per_million": "0.60"},
    ],
)
def test_incorrect_pricing_configuration_is_refused(bad: dict[str, Any]) -> None:
    with pytest.raises(ledger_mod.LedgerError):
        Rates.from_pricing({"models": {MODEL: bad}}, MODEL)


def test_unknown_model_rates_are_refused() -> None:
    with pytest.raises(ledger_mod.LedgerError, match="unknown model rates"):
        Rates.from_pricing(PRICING, "accounts/fireworks/models/some-other-model")


# --- reservations and ceilings ----------------------------------------------------------------


def test_reservation_accounting_and_operational_ceiling(ledger: Any) -> None:
    assert ledger.ceiling == 800_000_000
    a = ledger.reserve(amount=300_000_000, model=MODEL, input_bound=10, max_completion=10)
    b = ledger.reserve(amount=400_000_000, model=MODEL, input_bound=10, max_completion=10)
    t = ledger.totals()
    assert t["outstanding_nusd"] == 700_000_000 and t["remaining_operational_nusd"] == 100_000_000
    with pytest.raises(ledger_mod.BudgetRefused):
        ledger.reserve(amount=100_000_001, model=MODEL, input_bound=10, max_completion=10)
    ledger.release_unsent(a, "test")
    ledger.release_unsent(b, "test")
    assert ledger.totals()["outstanding_nusd"] == 0


def test_operational_ceiling_cannot_be_raised(tmp_path: Path) -> None:
    Ledger.init_ledger(tmp_path / "l.sqlite3", model=MODEL, pricing_ref=PRICING).close()
    with pytest.raises(ledger_mod.LedgerError):
        Ledger(tmp_path / "l.sqlite3", operational_ceiling=900_000_000)


def test_ledger_is_never_recreated(ledger: Any, tmp_path: Path) -> None:
    with pytest.raises(ledger_mod.LedgerError, match="never re-created"):
        Ledger.init_ledger(ledger.path, model=MODEL, pricing_ref=PRICING)


def test_process_restart_keeps_the_spend(ledger: Any) -> None:
    rid = ledger.reserve(amount=5_000_000, model=MODEL, input_bound=10_000, max_completion=1000)
    ledger.mark_sent(rid)
    ledger.settle(
        rid,
        rates=rates(),
        prompt=1000,
        cached=0,
        completion=100,
        reasoning=None,
        provider_request_id="x",
        response_model=MODEL,
    )
    path = ledger.path
    ledger.close()
    again = Ledger(path)
    assert again.totals()["settled_nusd"] == 1000 * 150 + 100 * 600
    again.close()


def test_interrupted_session_stale_reservations(ledger: Any) -> None:
    unsent = ledger.reserve(amount=1_000_000, model=MODEL, input_bound=10, max_completion=10)
    on_wire = ledger.reserve(amount=2_000_000, model=MODEL, input_bound=10, max_completion=10)
    ledger.mark_sent(on_wire)
    assert sorted(ledger.recover_stale()) == [unsent, on_wire]
    t = ledger.totals()
    assert t["outstanding_nusd"] == 2_000_000  # the request on the wire keeps its reservation
    assert t["halted"]
    with pytest.raises(ledger_mod.Halted):
        ledger.reserve(amount=1, model=MODEL, input_bound=1, max_completion=1)
    with pytest.raises(ledger_mod.LedgerError, match="unreconciled"):
        ledger.clear_halt("try")
    ledger.write_off(on_wire, "no usage visible; charged at reservation")
    ledger.clear_halt("written off")
    assert ledger.totals()["settled_nusd"] == 2_000_000


@pytest.mark.skipif(sys.platform == "win32", reason="flock is POSIX; paid runs are Linux Codespace only")
def test_concurrent_processes_are_refused(ledger: Any) -> None:
    with (
        ledger_mod.BenchmarkLock(ledger.path),
        pytest.raises(ledger_mod.LedgerError, match="another"),
        ledger_mod.BenchmarkLock(ledger.path),
    ):
        pass


def test_concurrent_reservations_never_exceed_the_ceiling(ledger: Any) -> None:
    path = ledger.path
    ok_ids: list[int] = []
    lock = threading.Lock()

    def worker() -> None:
        lg = Ledger(path)
        for _ in range(10):
            try:
                rid = lg.reserve(amount=30_000_000, model=MODEL, input_bound=1, max_completion=1)
            except ledger_mod.BudgetRefused:
                continue
            with lock:
                ok_ids.append(rid)
        lg.close()

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ok_ids) == 26  # floor(0.80 / 0.03)
    assert ledger.totals()["outstanding_nusd"] == 26 * 30_000_000 <= ledger.ceiling


# --- settlement and halts ---------------------------------------------------------------------


def _sent(ledger: Any, amount: int = 50_000_000, bound: int = 100_000, max_completion: int = 4096) -> int:
    rid = ledger.reserve(amount=amount, model=MODEL, input_bound=bound, max_completion=max_completion)
    ledger.mark_sent(rid)
    return int(rid)


def test_successful_settlement_releases_the_unused_reservation(ledger: Any) -> None:
    rid = _sent(ledger)
    costs = ledger.settle(
        rid,
        rates=rates(),
        prompt=2000,
        cached=500,
        completion=300,
        reasoning=120,
        provider_request_id="r",
        response_model=MODEL,
    )
    assert costs == {
        "charged_nusd": 2000 * 150 + 300 * 600,
        "calculated_nusd": 1500 * 150 + 500 * 15 + 300 * 600,
    }
    t = ledger.totals()
    assert t["outstanding_nusd"] == 0 and t["settled_nusd"] == costs["charged_nusd"]


@pytest.mark.parametrize(
    "kw, match",
    [
        ({"completion": 5000}, "max_tokens"),  # excessive completion: max_tokens did not bound output
        ({"prompt": 200_000}, "input bound"),  # the input bound did not hold
        ({"reasoning": 9999}, "reasoning_tokens"),  # reasoning billed outside completion
        ({"response_model": "accounts/fireworks/models/other"}, "response model"),
    ],
)
def test_contradictory_usage_halts_and_keeps_the_reservation(
    ledger: Any, kw: dict[str, Any], match: str
) -> None:
    rid = _sent(ledger)
    args = {"prompt": 1000, "cached": 0, "completion": 100, "reasoning": None, "response_model": MODEL} | kw
    with pytest.raises(ledger_mod.Halted, match=match):
        ledger.settle(rid, rates=rates(), provider_request_id="r", **args)
    assert ledger.totals()["outstanding_nusd"] >= 50_000_000
    with pytest.raises(ledger_mod.Halted):
        ledger.reserve(amount=1, model=MODEL, input_bound=1, max_completion=1)


@pytest.mark.parametrize(
    "usage",
    [None, {}, {"prompt_tokens": 10}, {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 99}],
)
def test_missing_or_inconsistent_usage_is_rejected(usage: Any) -> None:
    with pytest.raises(ValueError):
        provider.parse_usage(usage)


# --- environment, destination, credential -----------------------------------------------------


@pytest.mark.parametrize("var", ["CI", "GITHUB_ACTIONS", "BUILDKITE", "JENKINS_URL"])
def test_ci_execution_is_refused_before_any_network(
    env: None, monkeypatch: pytest.MonkeyPatch, var: str
) -> None:
    monkeypatch.setenv(var, "true")
    s = Scripted([ok(ANSWER)])
    with pytest.raises(provider.PaidExecutionRefused, match="CI"):
        s.client().send(b"{}")
    assert s.calls == []


def test_outside_a_codespace_or_without_a_key_is_refused(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODESPACES", "false")
    with pytest.raises(provider.PaidExecutionRefused, match="Codespace"):
        provider.check_environment()
    monkeypatch.setenv("CODESPACES", "true")
    monkeypatch.delenv("FIREWORKS_API_KEY")
    with pytest.raises(provider.PaidExecutionRefused, match="Codespaces secret"):
        provider.check_environment()


def test_key_goes_only_to_the_fixed_endpoint_and_is_redacted(env: None) -> None:
    s = Scripted([lambda req: httpx.Response(401, text=f"invalid key {KEY}")])
    with pytest.raises(provider.ProviderError) as ei:
        s.client().send(b"{}")
    assert KEY not in str(ei.value) and "<redacted>" in str(ei.value)
    (req,) = s.calls
    assert str(req.url) == provider.ENDPOINT
    assert req.headers["authorization"] == f"Bearer {KEY}"


def test_redirects_are_not_followed(env: None) -> None:
    s = Scripted([lambda req: httpx.Response(302, headers={"location": "https://evil.example/x"})])
    with pytest.raises(provider.ProviderError, match="HTTP 302"):
        s.client().send(b"{}")
    assert len(s.calls) == 1


def test_endpoint_is_a_fixed_https_constant() -> None:
    assert provider.ENDPOINT == "https://api.fireworks.ai/inference/v1/chat/completions"
    src = (REPO / "benchmarks/fireworks_pilot/harness.py").read_text()
    assert "ENDPOINT" not in src  # the harness cannot choose a destination


def test_input_bound_covers_the_body_bytes() -> None:
    body = json.dumps({"messages": [{"role": "user", "content": "é" * 100}]}, ensure_ascii=False).encode()
    assert provider.input_token_bound(body, 1) >= len(body) + provider.FORMAT_OVERHEAD_TOKENS


# --- harness sessions -------------------------------------------------------------------------


def _harness(ledger: Any, s: Scripted, **lim: Any) -> Any:
    c = s.client()
    return harness_mod.Harness(ledger=ledger, rates=rates(), send=c.send, limits=harness_mod.Limits(**lim))


@pytest.mark.parametrize("condition, representation", [("B", "full"), ("Bc", "compact")])
def test_dre_session_settles_and_grades(env: None, ledger: Any, condition: str, representation: str) -> None:
    s = Scripted([ok(tool_call("dre_web_research", {"objective": ITEM["objective"]})), ok(ANSWER)])
    h = _harness(ledger, s)
    res = h.run_session(ITEM, condition, session_id="t")
    row = harness_mod.summarize(ITEM, res)
    assert row["outcome"] == "ANSWERED" and row["answer_correct"] and row["citations_grounded"]
    assert row["dre_calls"] == 1 and row["representations"] == [representation]
    body = json.loads(s.calls[1].content)
    tool_msg = body["messages"][-1]
    assert tool_msg["role"] == "tool"
    assert ('"format":"dre-compact/1"' in tool_msg["content"]) == (representation == "compact")
    assert ('"schema_version"' in tool_msg["content"]) == (
        representation == "full"
    )  # one representation only
    t = ledger.totals()
    assert t["outstanding_nusd"] == 0 and t["settled_nusd"] == row["ledger_charge_nusd"] == 2 * (
        900 * 150 + 120 * 600
    )


def test_conventional_session_uses_search_and_fetch(env: None, ledger: Any) -> None:
    s = Scripted(
        [
            ok(tool_call("web_search", {"query": "Quillon 4.2 release date"})),
            ok(tool_call("web_fetch", {"url": "https://docs.quillon.example/releases/4.2"})),
            ok(ANSWER),
        ]
    )
    res = _harness(ledger, s).run_session(ITEM, "A", session_id="t")
    row = harness_mod.summarize(ITEM, res)
    assert row["outcome"] == "ANSWERED" and row["answer_correct"]
    assert (row["search_calls"], row["fetch_calls"], row["inference_requests"]) == (1, 1, 3)
    assert row["tool_result_chars"] > 0


def test_invalid_tool_arguments_are_returned_to_the_model(env: None, ledger: Any) -> None:
    s = Scripted(
        [
            ok(tool_call("web_fetch", {"url": "https://x.example", "evil": 1})),
            ok(tool_call("dre_web_research", {"objective": "x"})),
            ok(ANSWER),
        ]
    )
    res = _harness(ledger, s).run_session(ITEM, "A", session_id="t")
    assert [c["valid"] for c in res.tool_calls] == [False, False]  # unknown arg; tool not offered in A
    assert res.outcome == "ANSWERED"


def test_budget_refusal_never_reaches_the_network(env: None, ledger: Any) -> None:
    ledger.reserve(amount=799_999_999, model=MODEL, input_bound=1, max_completion=1)
    s = Scripted([ok(ANSWER)])
    h = _harness(ledger, s)
    assert not h.can_start_objective(3)
    with pytest.raises(ledger_mod.BudgetRefused):
        h.run_session(ITEM, "B", session_id="t")
    assert s.calls == []


def test_excessive_input_ends_the_session_before_sending(env: None, ledger: Any) -> None:
    s = Scripted([ok(ANSWER)])
    res = _harness(ledger, s, max_session_input_tokens=10).run_session(ITEM, "B", session_id="t")
    assert res.outcome == "BUDGET_EXHAUSTED:session_input" and s.calls == []


def test_rounds_are_capped(env: None, ledger: Any) -> None:
    s = Scripted(
        [ok(tool_call("dre_web_research", {"objective": ITEM["objective"]}, f"c{i}")) for i in range(2)]
    )
    res = _harness(ledger, s, max_rounds=2).run_session(ITEM, "B", session_id="t")
    assert res.outcome == "BUDGET_EXHAUSTED:rounds" and len(s.calls) == 2


@pytest.mark.parametrize(
    "response",
    [
        lambda req: httpx.Response(500, text="upstream error"),
        lambda req: httpx.Response(200, json={"choices": [{"message": ANSWER}]}),  # usage missing
    ],
)
def test_ambiguous_failure_halts_without_retry(env: None, ledger: Any, response: Any) -> None:
    s = Scripted([response, ok(ANSWER)])
    with pytest.raises(ledger_mod.Halted):
        _harness(ledger, s).run_session(ITEM, "B", session_id="t")
    assert len(s.calls) == 1  # no retry
    t = ledger.totals()
    assert t["halted"] and t["outstanding_nusd"] > 0  # the reservation is kept
    with pytest.raises(ledger_mod.Halted):
        _harness(ledger, Scripted([ok(ANSWER)])).run_session(ITEM, "B", session_id="t2")


def test_timeout_is_ambiguous_and_not_retried(env: None, ledger: Any) -> None:
    def timeout(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=req)

    s = Scripted([timeout, ok(ANSWER)])
    with pytest.raises(ledger_mod.Halted):
        _harness(ledger, s).run_session(ITEM, "B", session_id="t")
    assert len(s.calls) == 1
    (row,) = ledger.rows()
    assert row["status"] == "AMBIGUOUS"


def test_records_and_ledger_contain_no_credential(env: None, ledger: Any, tmp_path: Path) -> None:
    s = Scripted([ok(tool_call("dre_web_research", {"objective": ITEM["objective"]})), ok(ANSWER)])
    res = _harness(ledger, s).run_session(ITEM, "B", session_id="t")
    dumped = json.dumps(
        {
            "r": res.requests,
            "t": res.tool_calls,
            "x": res.transcript,
            "s": harness_mod.summarize(ITEM, res),
            "l": ledger.export(),
        },
        default=str,
    )
    assert KEY not in dumped and "Bearer" not in dumped
    assert KEY.encode() not in ledger.path.read_bytes()


def test_run_requires_owner_billing_confirmation(env: None, tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="owner"):
        run_pilot.main(["run", "--ledger", str(tmp_path / "l.sqlite3"), "--out", str(tmp_path)])


def test_conditions_share_prompt_model_and_settings() -> None:
    from dre.transports.mcp_server import TOOL_DESCRIPTION

    assert harness_mod.DRE_TOOL_DESCRIPTION == TOOL_DESCRIPTION
    names = {c: [t["function"]["name"] for t in harness_mod.tools_for(c)] for c in harness_mod.CONDITIONS}
    assert names == {"A": ["web_search", "web_fetch"], "B": ["dre_web_research"], "Bc": ["dre_web_research"]}


def test_objective_selection_is_frozen_and_within_scope() -> None:
    spec = json.loads((REPO / "benchmarks/fireworks_pilot/objectives.json").read_text())
    ids = [i["id"] for st in spec["stages"].values() for i in st]
    assert len(ids) == len(set(ids)) <= run_pilot.MAX_OBJECTIVES
    assert len(ids) * 3 <= run_pilot.MAX_SESSIONS
    assert [len(spec["stages"][k]) for k in ("smoke", "pilot", "broad")] == [1, 5, 14]
    for st in spec["stages"].values():
        for i in st:
            assert (REPO / (i.get("corpus") or "tests/fixtures/corpus")).is_dir()


def test_init_writes_an_anchor_and_refuses_a_second_ledger(tmp_path: Path) -> None:
    led = tmp_path / "ledger.sqlite3"
    assert run_pilot.main(["init", "--ledger", str(led), "--out", str(tmp_path)]) == 0
    assert (tmp_path / "ledger_export.json").is_file()
    led.unlink()  # deleting the ledger does not reset the budget
    with pytest.raises(SystemExit, match="never re-created"):
        run_pilot.main(["init", "--ledger", str(led), "--out", str(tmp_path)])


def test_reasoning_parameter_is_sent_only_when_configured(env: None, ledger: Any) -> None:
    s = Scripted([ok(ANSWER), ok(ANSWER)])
    _harness(ledger, s).run_session(ITEM, "B", session_id="a")
    assert "reasoning_effort" not in json.loads(s.calls[0].content)
    _harness(ledger, s, reasoning_effort="low").run_session(ITEM, "Bc", session_id="b")
    assert json.loads(s.calls[1].content)["reasoning_effort"] == "low"


def test_selected_model_has_exact_rates_and_objectives_are_per_model(ledger: Any) -> None:
    assert run_pilot.MODEL == "accounts/fireworks/models/glm-5p3-flash"
    r = Rates.from_pricing(PRICING, run_pilot.MODEL)
    assert (r.input_nusd, r.cached_nusd, r.output_nusd) == (150, 30, 500)
    rid = ledger.reserve(
        amount=1, model=MODEL, input_bound=1, max_completion=1, objective="rel-date", session="s"
    )
    ledger.release_unsent(rid, "t")
    done, n = run_pilot.sessions_done(ledger, run_pilot.MODEL)
    assert done == set() and n == 1  # another model's attempt counts toward scope, not as done


def test_a8_sensitivity_uses_conventional_tools_and_counts_separately(ledger: Any) -> None:
    assert harness_mod.tools_for("A8") == harness_mod.tools_for("A")
    assert harness_mod.SENSITIVITY["A8"] == ("A", 8)
    rid = ledger.reserve(
        amount=1,
        model=run_pilot.MODEL,
        input_bound=1,
        max_completion=1,
        objective="rel-date",
        condition="A",
        session="s1",
    )
    ledger.release_unsent(rid, "t")
    assert run_pilot.sessions_done(ledger, run_pilot.MODEL)[0] == {"rel-date"}
    assert run_pilot.sessions_done(ledger, run_pilot.MODEL, ("A8",))[0] == set()


def test_conservative_debit_counts_once_and_never_reclaims(tmp_path):
    """Mandatory closure §14: the USD 0.0553 debit reduces the allowance, is idempotent and final."""
    import sys
    from pathlib import Path as _P

    sys.path.insert(0, str(_P(__file__).resolve().parents[2] / "benchmarks/fireworks_pilot"))
    from ledger import Ledger  # type: ignore[import-not-found]

    lg = Ledger.init_ledger(tmp_path / "l.sqlite3", model="m", pricing_ref={"models": {}})
    before = lg.totals()["remaining_operational_nusd"]
    assert lg.conservative_debit("closure-14", 55_300_000, "owner-authorized") is True
    assert lg.conservative_debit("closure-14", 55_300_000, "owner-authorized") is False
    t = lg.totals()
    assert t["settled_nusd"] == 55_300_000
    assert t["remaining_operational_nusd"] == before - 55_300_000
    assert not any(n.startswith(("reclaim", "reset", "credit")) for n in dir(lg))
