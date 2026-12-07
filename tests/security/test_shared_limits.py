"""Optional shared resource controls on Redis/Valkey (ADR-0028, REQ-SEC-009/012, V05 §25–§26).

Tests that need a server use ``DRE_TEST_VALKEY_URL`` (CI: the ``shared-limits`` job with a
``valkey/valkey`` service container). Without it they skip, unless ``DRE_REQUIRE_VALKEY=1``, in
which case they fail, so CI cannot pass vacuously. The outage, fallback and configuration tests
need no server.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest

from dre.transports.access import AccessController, Client, ClientRegistry, Decision, Limits, token_digest
from dre.transports.rest import build_rest_app
from dre.transports.shared_limits import RespClient, SharedAccessController, access_from_env
from tests.conftest import REPO

VALKEY = os.environ.get("DRE_TEST_VALKEY_URL", "").strip()


def _need_server() -> str:
    if not VALKEY:
        if os.environ.get("DRE_REQUIRE_VALKEY") == "1":
            pytest.fail("DRE_REQUIRE_VALKEY=1 but DRE_TEST_VALKEY_URL is not set")
        pytest.skip("DRE_TEST_VALKEY_URL not set (CI shared-limits job provides a Valkey service)")
    return VALKEY


def _client(cid: str = "alpha", **lim: Any) -> Client:
    return Client(cid, "0" * 64, Limits(**lim))


def _ctl(
    prefix: str, *, max_total: int | None = None, ttl: int = 60, url: str = ""
) -> SharedAccessController:
    return SharedAccessController(
        RespClient(url or _need_server()), max_total=max_total, lease_ttl_s=ttl, prefix=prefix
    )


def _prefix() -> str:
    return "dre-test-" + uuid.uuid4().hex[:12]


def _closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])  # closed once the block exits: connections are refused


# ------------------------------------------------------------------ no server needed
def test_access_from_env_defaults_to_in_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRE_SHARED_LIMITS_URL", raising=False)
    assert type(access_from_env(max_total=4, max_deadline_s=60)) is AccessController
    monkeypatch.setenv("DRE_SHARED_LIMITS_URL", "redis://127.0.0.1:1/0")
    shared = access_from_env(max_total=4, max_deadline_s=60)
    assert isinstance(shared, SharedAccessController)
    assert shared.on_outage == "fail_closed" and shared.fallback is None
    assert shared.lease_ttl_s == 90 and shared.max_total == 4
    monkeypatch.setenv("DRE_SHARED_LIMITS_ON_OUTAGE", "local_fallback")
    fb = access_from_env(max_total=4, max_deadline_s=60)
    assert isinstance(fb, SharedAccessController) and isinstance(fb.fallback, AccessController)
    monkeypatch.setenv("DRE_SHARED_LIMITS_ON_OUTAGE", "allow_all")
    with pytest.raises(ValueError, match="fail_closed or local_fallback"):
        access_from_env(max_total=4, max_deadline_s=60)


@pytest.mark.parametrize("url", ["http://h:6379", "redis://", "valkey://h", ""])
def test_url_must_be_redis_scheme(url: str) -> None:
    with pytest.raises(ValueError, match="redis://"):
        RespClient(url)


def test_url_parsing_keeps_credentials_out_of_repr() -> None:
    c = RespClient("rediss://user:p%40ss@cache.internal:6380/3")
    assert (c.host, c.port, c.tls, c.user, c.password, c.db) == (
        "cache.internal",
        6380,
        True,
        "user",
        "p@ss",
        3,
    )
    assert "p@ss" not in repr(c)


@pytest.mark.anyio
async def test_outage_fail_closed_denies_and_audits_once(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="dre.audit")
    ctl = SharedAccessController(
        RespClient(f"redis://:secret-pw@127.0.0.1:{_closed_port()}/0"), max_total=None, lease_ttl_s=60
    )
    decisions = [await ctl.acquire_async(_client()) for _ in range(3)]
    assert all(
        not d.ok and d.reason == "limits backend unavailable" and d.retry_after_s > 0 for d in decisions
    )
    await ctl.release_async(_client(), decisions[0])  # no-op, no error
    events = [json.loads(r.getMessage()) for r in caplog.records if r.name == "dre.audit"]
    outages = [e for e in events if e["event"] == "shared_limits_unavailable"]
    assert len(outages) == 1 and outages[0]["policy"] == "fail_closed"
    assert "secret-pw" not in caplog.text
    await ctl.aclose()


@pytest.mark.anyio
async def test_outage_local_fallback_is_bounded_not_unlimited() -> None:
    fallback = AccessController(max_total=2)
    ctl = SharedAccessController(
        RespClient(f"redis://127.0.0.1:{_closed_port()}/0"),
        max_total=2,
        lease_ttl_s=60,
        on_outage="local_fallback",
        fallback=fallback,
    )
    c = _client(burst=100, rate_per_minute=6000, max_concurrent=10, daily_quota=100)
    held = [await ctl.acquire_async(c) for _ in range(3)]
    assert [d.ok for d in held] == [True, True, False]  # the local global cap of 2 applies
    assert held[2].reason == "server busy" and not any(d.shared for d in held)
    for d in held[:2]:
        await ctl.release_async(c, d)
    assert (await ctl.acquire_async(c)).ok  # local slots were returned


@pytest.mark.anyio
async def test_backend_timeout_is_an_outage() -> None:
    """A server that accepts but never answers must not hang admission."""
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        ctl = SharedAccessController(
            RespClient(f"redis://127.0.0.1:{srv.getsockname()[1]}/0", timeout_s=0.2),
            max_total=None,
            lease_ttl_s=60,
        )
        with anyio.fail_after(5):
            d = await ctl.acquire_async(_client())
        assert not d.ok and d.reason == "limits backend unavailable"
        await ctl.aclose()


# ------------------------------------------------------------------ against Valkey
@pytest.mark.anyio
async def test_daily_quota_is_shared_across_instances_and_survives_restart() -> None:
    p = _prefix()
    c = _client(burst=100, rate_per_minute=6000, daily_quota=3)
    a, b = _ctl(p), _ctl(p)
    got = []
    for ctl in (a, b, a, b):
        d = await ctl.acquire_async(c)
        got.append(d)
        if d.ok:
            await ctl.release_async(c, d)
    assert [d.ok for d in got] == [True, True, True, False]
    assert got[3].reason == "daily quota exhausted" and 1 <= got[3].retry_after_s <= 86400
    await a.aclose()
    await b.aclose()
    restarted = _ctl(p)  # a DRE restart: new process state, same server
    d = await restarted.acquire_async(c)
    assert not d.ok and d.reason == "daily quota exhausted"
    other = await restarted.acquire_async(_client("bravo", daily_quota=3))
    assert other.ok  # quotas are per client
    await restarted.aclose()


@pytest.mark.anyio
async def test_rate_limit_is_shared() -> None:
    p = _prefix()
    c = _client(burst=2, rate_per_minute=1, daily_quota=100, max_concurrent=10)
    a, b = _ctl(p), _ctl(p)
    d1, d2, d3 = await a.acquire_async(c), await b.acquire_async(c), await a.acquire_async(c)
    assert d1.ok and d2.ok and not d3.ok
    assert d3.reason == "rate limit exceeded" and d3.retry_after_s >= 1


@pytest.mark.anyio
async def test_concurrency_global_and_per_client_under_contention() -> None:
    p = _prefix()
    a, b = _ctl(p, max_total=5), _ctl(p, max_total=5)
    c = _client(burst=1000, rate_per_minute=60000, daily_quota=10000, max_concurrent=3)
    results: list[Decision] = []

    async def one(ctl: SharedAccessController) -> None:
        results.append(await ctl.acquire_async(c))

    async with anyio.create_task_group() as tg:
        for i in range(40):
            tg.start_soon(one, a if i % 2 else b)
    ok = [d for d in results if d.ok]
    assert len(ok) == 3  # exactly the per-client cap, across two instances, under contention
    assert {d.reason for d in results if not d.ok} == {"too many concurrent requests"}
    other = [await a.acquire_async(_client(f"c{i}", burst=10)) for i in range(4)]
    assert [d.ok for d in other] == [True, True, False, False]  # global cap 5 = 3 + 2
    assert other[2].reason == "server busy"
    await a.release_async(c, ok[0])
    assert (await b.acquire_async(_client("c9"))).ok  # release frees a global slot at once


@pytest.mark.anyio
async def test_leases_of_a_crashed_instance_expire() -> None:
    p = _prefix()
    c = _client(burst=100, rate_per_minute=6000, max_concurrent=1)
    crashed = _ctl(p, ttl=1)
    assert (await crashed.acquire_async(c)).ok  # never released: the instance "dies"
    survivor = _ctl(p, ttl=1)
    assert not (await survivor.acquire_async(c)).ok
    await anyio.sleep(1.3)
    assert (await survivor.acquire_async(c)).ok


@pytest.mark.anyio
async def test_outage_then_recovery_is_audited(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="dre.audit")
    ctl = _ctl(_prefix(), url=f"redis://127.0.0.1:{_closed_port()}/0")
    assert not (await ctl.acquire_async(_client())).ok
    ctl.client = RespClient(_need_server())  # the backend comes back
    assert (await ctl.acquire_async(_client())).ok
    events = [json.loads(r.getMessage())["event"] for r in caplog.records if r.name == "dre.audit"]
    assert events == ["shared_limits_unavailable", "shared_limits_restored"]


_WORKER = """
import anyio, json, sys
from dre.transports.access import Client, Limits
from dre.transports.shared_limits import RespClient, SharedAccessController

async def main():
    url, prefix, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    ctl = SharedAccessController(RespClient(url), max_total=None, lease_ttl_s=60, prefix=prefix)
    lim = Limits(rate_per_minute=60000, burst=1000, max_concurrent=1000, daily_quota=25)
    c = Client("shared", "0" * 64, lim)
    ok = 0
    for _ in range(n):
        d = await ctl.acquire_async(c)
        if d.ok:
            ok += 1
            await ctl.release_async(c, d)
    print(json.dumps({"ok": ok}))

anyio.run(main)
"""


@pytest.mark.slow
def test_quota_is_exact_across_processes(tmp_path: Path) -> None:
    """Four separate processes race for one client's daily quota of 25: exactly 25 are admitted."""
    url, p = _need_server(), _prefix()
    script = tmp_path / "worker.py"
    script.write_text(_WORKER)
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    procs = [
        subprocess.Popen([sys.executable, str(script), url, p, "20"], stdout=subprocess.PIPE, env=env)
        for _ in range(4)
    ]
    outs = [json.loads(proc.communicate(timeout=60)[0]) for proc in procs]
    assert all(proc.returncode == 0 for proc in procs)
    assert sum(o["ok"] for o in outs) == 25


@pytest.mark.anyio
async def test_rest_instances_share_one_quota(make_engine: Any, tmp_path: Path) -> None:
    tok = "alpha-token-0123456789abcdefghij"
    cf = tmp_path / "clients.yaml"
    cf.write_text(
        json.dumps({"clients": [{"id": "alpha", "token_sha256": token_digest(tok), "daily_quota": 1}]})
    )
    reg = ClientRegistry.from_file(cf, Limits())
    p = _prefix()
    e1, e2 = make_engine(), make_engine()
    apps = [build_rest_app(e, registry=reg, access=_ctl(p, max_total=8)) for e in (e1, e2)]
    body = {"objective": "When was Quillon 4.2 released?", "mode": "quick"}
    codes = []
    for app in apps:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8780"
        ) as h:
            r = await h.post("/api/v1/research", json=body, headers={"authorization": f"Bearer {tok}"})
            codes.append((r.status_code, r.json().get("error")))
    assert codes == [(200, None), (429, "daily quota exhausted")]
    for e in (e1, e2):
        await e.aclose()


@pytest.mark.anyio
async def test_multi_instance_load_never_exceeds_global_cap_and_leaks_no_leases() -> None:
    """Three instances, eight clients, 120 held requests: peak in flight <= max_total; all leases freed."""
    p, cap = _prefix(), 4
    ctls = [_ctl(p, max_total=cap) for _ in range(3)]
    active = peak = admitted = denied = 0

    async def one(i: int) -> None:
        nonlocal active, peak, admitted, denied
        ctl, c = ctls[i % 3], _client(f"t{i % 8}", burst=1000, rate_per_minute=60000, max_concurrent=2)
        d = await ctl.acquire_async(c)
        if not d.ok:
            denied += 1
            return
        admitted += 1
        active += 1
        peak = max(peak, active)
        await anyio.sleep(0.01)
        active -= 1
        await ctl.release_async(c, d)

    with anyio.fail_after(30):
        async with anyio.create_task_group() as tg:
            for i in range(120):
                tg.start_soon(one, i)
    assert admitted + denied == 120 and admitted >= cap and 1 <= peak <= cap
    raw = RespClient(_need_server())
    assert await raw.call("ZCARD", "{" + p + "}:global") == 0  # every lease released
    await raw.close()
