"""Final integration directive §7-§8: passage deduplication and evidence sizing in the hybrid stage
worker, the cooperative CPU window and the post-scoring checkpoint (opt-in; default unchanged).

REG-047: finalization CPU was added to the request ledger but not to ``cpu_ms_charged``, the
figure the overshoot benchmark subtracted the allowance from, so the reported whole-request
overshoot left finalization out. Coverage assessment was not charged at all.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest

from dre.config.settings import Settings
from dre.evidence import sizing
from dre.evidence import stages as stages_mod
from dre.evidence.dedup import PASSAGE_NEAR_DUP_JACCARD, critical_signature, set_jaccard, token_set
from dre.evidence.stages import dedup_passages, run_stage, size_evidence
from dre.isolation.pool import IsolationError
from dre.orchestration import engine as engine_mod
from dre.orchestration.engine import ResearchEngine, _validate_dedup, _validate_sizing
from dre.orchestration.state import State

Q = {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]}


def _iso(settings: Settings, **upd: Any) -> Settings:
    d = settings.defaults
    return settings.model_copy(
        update={"defaults": d.model_copy(update={"isolation": d.isolation.model_copy(update=upd)})}
    )


def _strip(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k not in ("retrieved_at", "metrics", "request_id")}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def _comparable(p: Any, compact: bool) -> Any:
    return _strip(json.loads(p.to_compact_json()) if compact else p.model_dump(mode="json"))


def _burn(ms: float) -> None:
    end = time.thread_time() + ms / 1000
    while time.thread_time() < end:
        pass


# ------------------------------------------------------------------ pure stages
@dataclass(eq=False)
class _P:
    text: str
    hash: str
    order: int = 0


@dataclass(eq=False)
class _E:
    key: str
    passage: _P
    score: float
    snippet_only: bool = False
    lineage: list[str] = field(default_factory=list)
    conflicts: list[_E] = field(default_factory=list)


def _reference_dedup(seq: list[_E], dup_docs: set[str]) -> list[_E]:
    """The engine's passage loop before final integration §7, verbatim in substance."""
    toks = {id(e): token_set(e.passage.text) for e in seq}
    sigs = {id(e): critical_signature(e.passage.text) for e in seq}
    out: list[_E] = []
    by_hash: dict[str, _E] = {}
    for e in seq:
        exact = by_hash.get(e.passage.hash)
        near = (
            [
                o
                for o in out
                if set_jaccard(toks[id(o)], toks[id(e)], at_least=PASSAGE_NEAR_DUP_JACCARD)
                >= PASSAGE_NEAR_DUP_JACCARD
            ]
            if exact is None
            else []
        )
        same = exact or next((o for o in near if sigs[id(o)] == sigs[id(e)]), None)
        if same is not None:
            if same.key != e.key and e.key not in same.lineage:
                same.lineage.append(e.key)
            continue
        if near:
            for o in near:
                o.conflicts.append(e)
        elif e.key in dup_docs:
            continue
        out.append(e)
        by_hash.setdefault(e.passage.hash, e)
    return out


def _pool() -> tuple[list[_E], set[str]]:
    base = "Quillon 4.2 was released on 3 June 2025 with a smaller memory footprint and new tools"
    rows = [
        ("a", base, "h1"),
        ("b", base, "h1"),  # exact duplicate, other source: lineage
        ("c", base + " today", "h2"),  # near duplicate that agrees: lineage
        ("d", base.replace("3 June", "4 June"), "h3"),  # near duplicate that disagrees: conflict
        ("a", "An unrelated passage about the Quillon roadmap and its governance", "h4"),
        ("s", "A syndicated copy's own passage that nobody else has", "h5"),  # dropped: copy
        ("b", base, "h1"),  # exact duplicate, key already in lineage
    ]
    seq = [_E(k, _P(t, h, i), 1.0 - i / 10) for i, (k, t, h) in enumerate(rows)]
    return seq, {"s"}


def test_dedup_stage_equals_the_previous_in_process_loop() -> None:
    seq, dup = _pool()
    ref_seq, _ = _pool()
    ref = _reference_dedup(ref_seq, dup)
    res = dedup_passages(
        [e.passage.text for e in seq],
        [e.passage.hash for e in seq],
        [e.key for e in seq],
        [e.key in dup for e in seq],
        near=True,
    )
    for t, i in res["lineage"]:
        seq[t].lineage.append(seq[i].key)
    for t, i in res["conflicts"]:
        seq[t].conflicts.append(seq[i])
    out = [seq[i] for i in res["kept"]]
    assert [e.passage.order for e in out] == [e.passage.order for e in ref]
    assert [e.lineage for e in out] == [e.lineage for e in ref]
    assert [[c.passage.order for c in e.conflicts] for e in out] == [
        [c.passage.order for c in e.conflicts] for e in ref
    ]
    assert out[0].lineage == ["b", "c"] and [c.passage.order for c in out[0].conflicts] == [3]
    assert _validate_dedup(len(seq))(res) == res  # the engine accepts its own stage's output


def test_exact_only_fallback_never_tokenizes(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*_a: Any) -> Any:
        raise AssertionError("near-duplicate analysis ran in the fallback")

    monkeypatch.setattr(stages_mod, "token_set", forbidden)
    monkeypatch.setattr(stages_mod, "critical_signature", forbidden)
    seq, dup = _pool()
    res = dedup_passages(
        [e.passage.text for e in seq],
        [e.passage.hash for e in seq],
        [e.key for e in seq],
        [e.key in dup for e in seq],
        near=False,
    )
    assert res["kept"] == [0, 2, 3, 4] and res["conflicts"] == [] and res["lineage"] == [[0, 1]]


def test_size_evidence_equals_sizing_select() -> None:
    seq, _ = _pool()
    seq[0].conflicts.append(seq[6])  # scored below the relative floor: kept only as a conflict
    seq[5].snippet_only = True
    kw: dict[str, Any] = {
        "query": "Quillon 4.2 release date",
        "required_facts": ["Quillon 4.2 release date"],
        "min_sources": 2,
        "relative_floor": 0.6,
        "coverage_floor": 0.2,
    }
    direct = sizing.select(seq, context=lambda k: f"ctx {k}", **kw)
    pos = {id(e): i for i, e in enumerate(seq)}
    staged = size_evidence(
        [(e.passage.text, e.key, e.score, e.snippet_only) for e in seq],
        [(i, pos[id(c)]) for i, e in enumerate(seq) for c in e.conflicts],
        {e.key: f"ctx {e.key}" for e in seq},
        **kw,
    )
    assert staged == direct and "conflict" in direct.reasons
    out = run_stage(
        {
            "stage": "size_evidence",
            "rows": [[e.passage.text, e.key, e.score, e.snippet_only] for e in seq],
            "conflicts": [[0, 6]],
            "contexts": {e.key: f"ctx {e.key}" for e in seq},
            **kw,
        }
    )
    assert _validate_sizing(len(seq))(out) == {
        "kept": direct.kept,
        "omitted": direct.omitted,
        "reasons": direct.reasons,
    }


# ------------------------------------------------------------------ untrusted IPC
@pytest.mark.parametrize(
    "resp",
    [
        {"kept": [1, 0], "lineage": [], "conflicts": []},  # not increasing
        {"kept": [0, 5], "lineage": [], "conflicts": []},  # out of range
        {"kept": [0], "lineage": [[1, 2]], "conflicts": []},  # lineage target not kept
        {"kept": [0, 1], "lineage": [[1, 0]], "conflicts": []},  # source before target
        {"kept": [0, 1], "lineage": [], "conflicts": [[0, 2]]},  # conflict partner not kept
        {"kept": [0, 1], "lineage": [[True, 1]], "conflicts": []},
        {"kept": [0, 1], "lineage": [[0, 1, 2]], "conflicts": []},
        {"kept": [0, 1], "lineage": "x", "conflicts": []},
        {"kept": [0, 1]},
    ],
)
def test_malformed_dedup_output_is_rejected(resp: dict[str, Any]) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        _validate_dedup(3)(resp)


@pytest.mark.parametrize(
    "resp",
    [
        {"kept": [], "omitted": 3, "reasons": {}},  # sizing always keeps the top passage
        {"kept": [0], "omitted": 1, "reasons": {"top": 1}},  # omitted inconsistent
        {"kept": [0, 1], "omitted": 1, "reasons": {"top": 1}},  # reasons do not add up
        {"kept": [0], "omitted": 2, "reasons": {"evil": 1}},
        {"kept": [0], "omitted": 2.0, "reasons": {"top": 1}},
        {"kept": [0], "omitted": 2, "reasons": {"top": True}},
        {"kept": [3], "omitted": 2, "reasons": {"top": 1}},
    ],
)
def test_malformed_sizing_output_is_rejected(resp: dict[str, Any]) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        _validate_sizing(3)(resp)


@pytest.mark.parametrize(
    "req",
    [
        {"stage": "dedup_passages", "texts": ["a"], "hashes": [], "keys": ["k"], "dup_doc": [False]},
        {"stage": "dedup_passages", "texts": ["a"], "hashes": ["h"], "keys": ["k"], "dup_doc": [0]},
        {"stage": "size_evidence", "rows": [["t", "k", "1", False]], "conflicts": [], "contexts": {}},
        {
            "stage": "size_evidence",
            "rows": [["t", "k", 1.0, False]],
            "conflicts": [[0, 4]],
            "contexts": {},
            "query": "",
            "required_facts": [],
            "min_sources": 1,
            "relative_floor": 0.5,
            "coverage_floor": 0.2,
        },
    ],
)
def test_worker_rejects_malformed_stage_input(req: dict[str, Any]) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        run_stage(req)


# ------------------------------------------------------------------ engine
@pytest.mark.anyio
async def test_hybrid_runs_dedup_and_sizing_in_workers_with_equal_packets(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = make_engine(settings=_iso(settings, mode="process"), persistent=False)
    hyb = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    try:
        a = await base.research(Q)

        def forbidden(*_a: Any, **_k: Any) -> Any:
            raise AssertionError("sizing ran in the service process with a healthy stage worker")

        monkeypatch.setattr(engine_mod.sizing, "select", forbidden)
        diag: dict[str, Any] = {}
        b = await hyb.research(Q, diagnostics=diag)
    finally:
        await base.aclose()
        await hyb.aclose()
    for compact in (False, True):  # canonical and compact packets, timing excluded
        assert _comparable(a, compact) == _comparable(b, compact)
    assert diag.get("stage_dedup_passages_worker", 0) >= 1
    assert diag.get("stage_size_evidence_worker", 0) == 1
    assert diag["cpu_ms_stage_workers"] >= 0


def _fail_stages(e: ResearchEngine, names: set[str], kind: str) -> None:
    pool = e.stage_pool
    assert pool is not None
    real = pool.run

    async def run(k: str, payload: dict[str, Any], **kw: Any) -> Any:
        if payload.get("stage") in names:
            raise IsolationError(kind, overshoot_ms=0.0) if kind == "cpu_limit" else IsolationError(kind)
        return await real(k, payload, **kw)

    pool.run = run  # type: ignore[method-assign]


@pytest.mark.anyio
async def test_spent_allowance_skips_near_dedup_sizing_and_further_rounds(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Allowance ends in dedup: bounded exact-only dedup, no sizing, no further round, disclosed."""
    e = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    near_calls: list[bool] = []
    real = engine_mod.dedup_passages

    def spy(*a: Any, near: bool) -> Any:
        near_calls.append(near)
        return real(*a, near=near)

    def forbidden(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("sizing ran in the service process after the allowance was spent")

    monkeypatch.setattr(engine_mod, "dedup_passages", spy)
    monkeypatch.setattr(engine_mod.sizing, "select", forbidden)
    states: list[State] = []
    try:
        _fail_stages(e, {"dedup_passages"}, "cpu_limit")
        p = await e.research({**Q, "mode": "deep"}, observer=states.append)
    finally:
        await e.aclose()
    assert near_calls == [False]
    assert State.ASSESS_COVERAGE not in states and State.QUERY_EXPANSION not in states
    assert any("only exact duplicate passages were merged" in x for x in p.limitations)
    assert any("Adaptive evidence sizing was not run" in x for x in p.limitations)
    assert p.status in ("BUDGET_EXHAUSTED", "PARTIAL", "COMPLETE")
    assert e.stage_pool is not None and e.stage_pool.live_pids == []


@pytest.mark.anyio
async def test_unavailable_worker_in_portable_mode_falls_back_with_disclosure(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    base = make_engine(settings=_iso(settings, mode="process"), persistent=False)
    e = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    try:
        _fail_stages(e, {"dedup_passages", "size_evidence"}, "crashed")
        a = await base.research(Q)
        b = await e.research(Q)
    finally:
        await base.aclose()
        await e.aclose()
    assert [x.passage for x in a.evidence] == [x.passage for x in b.evidence]
    assert any("passage deduplication stage worker was unavailable" in x for x in b.limitations)
    assert any("evidence sizing stage worker was unavailable" in x for x in b.limitations)


# ------------------------------------------------------------------ accounting (REG-047, §8)
@pytest.mark.anyio
async def test_reg047_finalization_cpu_is_in_cpu_ms_charged(
    make_engine: Callable[..., ResearchEngine], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Default path: the charged total is the whole request, finalization included."""
    real = ResearchEngine._finalize

    async def slow(self: ResearchEngine, *a: Any) -> Any:
        _burn(80)
        return await real(self, *a)

    monkeypatch.setattr(ResearchEngine, "_finalize", slow)
    e = make_engine(persistent=False)
    diag: dict[str, Any] = {}
    try:
        await e.research(Q, diagnostics=diag)
    finally:
        await e.aclose()
    assert diag["cpu_ms_charged"] >= 80
    assert abs(diag["cpu_ms_charged"] - diag["cpu_ms_request"]) <= 1


@pytest.mark.anyio
async def test_reg047_coverage_assessment_is_charged(
    make_engine: Callable[..., ResearchEngine], monkeypatch: pytest.MonkeyPatch
) -> None:
    real = engine_mod.assess
    calls = [0]

    def slow(*a: Any, **k: Any) -> Any:
        calls[0] += 1
        if calls[0] == 1:  # the round's ASSESS_COVERAGE (finalization calls it later too)
            _burn(80)
        return real(*a, **k)

    monkeypatch.setattr(engine_mod, "assess", slow)
    e = make_engine(persistent=False)
    diag: dict[str, Any] = {}
    try:
        await e.research(Q, diagnostics=diag)
    finally:
        await e.aclose()
    assert diag["cpu_ms_charged"] >= 80


@pytest.mark.anyio
async def test_stage_grant_excludes_service_cpu_already_used(
    make_engine: Callable[..., ResearchEngine], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§8: cooperative CPU is charged before a stage reserves, so the grant never includes it."""
    e = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    real_extract = ResearchEngine._extract_evidence

    async def extract_then_burn(self: ResearchEngine, run: Any) -> None:
        await real_extract(self, run)
        _burn(300)  # service work between scoring and the dedup stage

    monkeypatch.setattr(ResearchEngine, "_extract_evidence", extract_then_burn)
    pool = e.stage_pool
    assert pool is not None
    real_run = pool.run
    grants: dict[str, float] = {}

    async def spy(kind: str, payload: dict[str, Any], **kw: Any) -> Any:
        grants.setdefault(str(payload.get("stage")), kw["cpu_s"] * 1000)
        return await real_run(kind, payload, **kw)

    pool.run = spy  # type: ignore[method-assign]
    prof = e.settings.budgets.profiles["standard"]
    e.settings.budgets.profiles["standard"] = prof.model_copy(update={"cpu_ms": 5000})
    try:
        await e.research({**Q, "mode": "standard"})
    finally:
        await e.aclose()
    assert grants["dedup_passages"] <= 5000 - 300


# ------------------------------------------------------------------ headroom (ADR-0037)
@pytest.mark.anyio
async def test_headroom_only_in_the_opt_in_hybrid(
    make_engine: Callable[..., ResearchEngine], settings: Settings
) -> None:
    from dre.contracts.models import ResearchRequest

    assert settings.defaults.isolation.stage_workers == "off"  # default unchanged
    base = make_engine(persistent=False)
    hyb = make_engine(settings=_iso(settings, mode="process", stage_workers="on"), persistent=False)
    try:
        r = ResearchRequest.model_validate(Q)
        assert base._allocate(r, "t").budget.cpu_keep_ms == 0
        keep = hyb._allocate(r, "t").budget.cpu_keep_ms
        assert keep == settings.defaults.isolation.stage_cpu_headroom_ms > 0
    finally:
        await base.aclose()
        await hyb.aclose()


def test_no_reservation_can_claim_the_headroom() -> None:
    from dre.budget.controller import BudgetController, BudgetLimits

    limits = BudgetLimits(
        queries=1,
        candidates=1,
        page_fetches=1,
        provider_requests=1,
        bytes=1,
        browser_calls=0,
        evidence_tokens=1000,
        rounds=1,
        deadline_s=60.0,
        target_sources_min=1,
        target_sources_max=1,
        cpu_ms=1000,
    )
    b = BudgetController(limits, cpu_keep_ms=150)
    assert b.reserve_cpu(10_000) == 850  # a stage asks for everything
    assert b.reserve_cpu(500) == 0 and "cpu_ms" in b.exhausted  # a concurrent document: nothing
    b.release_cpu(850)
    b.charge_cpu(845)
    assert b.reserve_cpu(100) == 0  # 155 ms left, 150 of it kept: below the 10 ms minimum


def test_headroom_setting_is_bounded(settings: Settings) -> None:
    from pydantic import ValidationError

    iso = settings.defaults.isolation
    with pytest.raises(ValidationError):
        type(iso).model_validate({**iso.model_dump(), "stage_cpu_headroom_ms": -1})
    with pytest.raises(ValidationError):
        type(iso).model_validate({**iso.model_dump(), "stage_cpu_headroom_ms": 5001})
