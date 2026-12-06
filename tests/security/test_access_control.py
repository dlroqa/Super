"""Per-client identity, isolation, rate limits, quotas and audit logging (REQ-SEC-009/012)."""

from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest

from dre.providers.fixture import FixtureProvider
from dre.transports.access import (
    AccessController,
    Client,
    ClientRegistry,
    ClientsFileError,
    Limits,
    token_digest,
)
from dre.transports.http_security import InsecureBindError, check_bind
from dre.transports.rest import build_rest_app
from tests.conftest import CORPUS, REPO

TOK_A = "alpha-token-0123456789abcdefghij"
TOK_B = "bravo-token-0123456789abcdefghij"
OBJ = "When was Quillon 4.2 released?"


def clients_file(tmp_path: Path, **limits_a: Any) -> Path:
    p = tmp_path / "clients.yaml"
    p.write_text(
        json.dumps(
            {
                "clients": [
                    {"id": "alpha", "token_sha256": token_digest(TOK_A), **limits_a},
                    {"id": "bravo", "token_sha256": token_digest(TOK_B)},
                ]
            }
        )
    )
    return p


def test_registry_authenticates_by_token_hash(tmp_path: Path) -> None:
    reg = ClientRegistry.from_file(clients_file(tmp_path), Limits())
    a = reg.authenticate(f"Bearer {TOK_A}")
    b = reg.authenticate(f"Bearer {TOK_B}".encode())
    assert a is not None and a.id == "alpha" and a.scope == "client:alpha"
    assert b is not None and b.id == "bravo"
    for bad in (None, "", TOK_A, f"Basic {TOK_A}", "Bearer wrong", f"Bearer {TOK_A} "):
        assert reg.authenticate(bad) is None
    assert TOK_A not in (tmp_path / "clients.yaml").read_text()


@pytest.mark.parametrize(
    ("entry", "msg"),
    [
        ({"id": "x", "token": "plain"}, "never a plaintext token"),
        ({"id": "local", "token_sha256": "a" * 64}, "reserved"),
        ({"id": "Bad Id", "token_sha256": "a" * 64}, "invalid"),
        ({"id": "x", "token_sha256": "abc"}, "64 hex"),
        ({"id": "x", "token_sha256": "a" * 64, "admin": True}, "unknown keys"),
        ({"id": "x", "token_sha256": "a" * 64, "burst": 0}, "positive"),
    ],
)
def test_clients_file_validation(tmp_path: Path, entry: dict[str, Any], msg: str) -> None:
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"clients": [entry]}))
    with pytest.raises(ClientsFileError, match=msg):
        ClientRegistry.from_file(p, Limits())


def test_duplicate_ids_and_shared_tokens_rejected() -> None:
    with pytest.raises(ClientsFileError):
        ClientRegistry([Client("a", "1" * 64, Limits()), Client("a", "2" * 64, Limits())])
    with pytest.raises(ClientsFileError):
        ClientRegistry([Client("a", "1" * 64, Limits()), Client("b", "1" * 64, Limits())])


def test_rate_limit_burst_refill_concurrency_and_quota() -> None:
    now, day = [0.0], ["2026-12-05"]
    ac = AccessController(clock=lambda: now[0], today=lambda: day[0])
    c = Client("c", "0" * 64, Limits(rate_per_minute=60, burst=2, max_concurrent=5, daily_quota=4))
    assert ac.acquire(c).ok and ac.acquire(c).ok
    d = ac.acquire(c)
    assert not d.ok and d.reason == "rate limit exceeded" and d.retry_after_s >= 1
    now[0] += 1.0  # 60/min -> one token per second
    assert ac.acquire(c).ok
    now[0] += 10
    assert ac.acquire(c).ok  # 4th of the day
    now[0] += 10
    q = ac.acquire(c)
    assert not q.ok and q.reason == "daily quota exhausted"
    day[0] = "2026-12-06"
    assert ac.acquire(c).ok  # quota resets per UTC day
    one = Client("one", "1" * 64, Limits(max_concurrent=1))
    assert ac.acquire(one).ok
    assert ac.acquire(one).reason == "too many concurrent requests"
    ac.release(one)
    assert ac.acquire(one).ok


def test_bind_requires_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRE_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("DRE_CLIENTS_FILE", raising=False)
    with pytest.raises(InsecureBindError):
        check_bind("0.0.0.0", ClientRegistry.from_env(Limits()))
    monkeypatch.setenv("DRE_CLIENTS_FILE", str(clients_file(tmp_path)))
    check_bind("0.0.0.0", ClientRegistry.from_env(Limits()))
    monkeypatch.delenv("DRE_CLIENTS_FILE")
    monkeypatch.setenv("DRE_AUTH_TOKEN", "short")
    with pytest.raises(InsecureBindError):
        check_bind("0.0.0.0", ClientRegistry.from_env(Limits()))


@pytest.mark.anyio
async def test_rest_per_client_limits_isolation_and_audit(
    engine: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    reg = ClientRegistry.from_file(clients_file(tmp_path, burst=1, rate_per_minute=1), Limits())
    app = build_rest_app(engine, registry=reg)
    provider = engine.provider
    assert isinstance(provider, FixtureProvider)
    caplog.set_level(logging.INFO, logger="dre.audit")
    body = {"objective": OBJ, "mode": "quick"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8780"
    ) as h:
        ok = await h.post("/api/v1/research", json=body, headers={"authorization": f"Bearer {TOK_A}"})
        assert ok.status_code == 200
        calls_after_a = len(provider.calls)
        limited = await h.post("/api/v1/research", json=body, headers={"authorization": f"Bearer {TOK_A}"})
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1
        assert limited.json()["error"] == "rate limit exceeded"
        other = await h.post("/api/v1/research", json=body, headers={"authorization": f"Bearer {TOK_B}"})
        assert other.status_code == 200  # bravo has its own budget
        # isolation: bravo's private query results are not served from alpha's cache scope
        assert len(provider.calls) > calls_after_a
        denied = await h.post("/api/v1/research", json=body, headers={"authorization": "Bearer nope"})
        assert denied.status_code == 401
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == "dre.audit"]
    events = [(r["event"], r["client"]) for r in records]
    assert ("research", "alpha") in events and ("research", "bravo") in events
    assert ("denied", "alpha") in events and ("auth_failed", "-") in events
    text = caplog.text
    assert TOK_A not in text and TOK_B not in text and OBJ not in text  # no secrets or objectives
    assert all(r.get("objective_hmac") for r in records if r["event"] == "research")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture
def mcp_http(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    port, audit_log = _free_port(), tmp_path / "audit.jsonl"
    env = {**os.environ, "DRE_CACHE_ENABLED": "0", "DRE_AUDIT_LOG": str(audit_log),
           "DRE_CLIENTS_FILE": str(clients_file(tmp_path, burst=1, rate_per_minute=1))}  # fmt: skip
    env.pop("DRE_AUTH_TOKEN", None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "dre.transports.mcp_server", "--backend", "fixture",
         "--fixture-dir", str(CORPUS), "--no-cache", "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    try:
        for _ in range(150):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    break
            except OSError:
                time.sleep(0.1)
        yield f"http://127.0.0.1:{port}/mcp", audit_log
    finally:
        proc.terminate()
        proc.wait(15)


@pytest.mark.slow
@pytest.mark.anyio
async def test_mcp_http_per_client_rate_limit_and_audit(mcp_http: tuple[str, Path]) -> None:
    from mcp import Client as McpClient
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    url, audit_log = mcp_http

    async def call(token: str) -> Any:
        http = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
        async with http, McpClient(streamable_http_client(url, http_client=http)) as c:
            return await c.call_tool("dre_web_research", {"objective": OBJ, "mode": "quick"})

    with anyio.fail_after(60):
        first = await call(TOK_A)
        second = await call(TOK_A)
        other = await call(TOK_B)
    assert not first.is_error and first.structured_content
    assert second.is_error and "rate limit exceeded" in second.content[0].text
    assert not other.is_error
    await anyio.sleep(0.3)
    lines = [json.loads(x) for x in audit_log.read_text().splitlines()]
    events = [(r["event"], r["client"], r["transport"]) for r in lines]
    assert ("research", "alpha", "mcp-http") in events
    assert ("denied", "alpha", "mcp-http") in events
    assert ("research", "bravo", "mcp-http") in events
    raw = audit_log.read_text()
    assert TOK_A not in raw and OBJ not in raw


# --------------------------------------------------------------- security review 2026-12-06


def test_bearer_scheme_is_case_insensitive(tmp_path: Path) -> None:
    reg = ClientRegistry.from_file(clients_file(tmp_path), Limits())
    for scheme in ("bearer", "BEARER", "Bearer"):
        c = reg.authenticate(f"{scheme} {TOK_A}")
        assert c is not None and c.id == "alpha"


def test_global_admission_cap_across_clients() -> None:
    ctl = AccessController(max_total=2)
    a = Client("a", "1" * 64, Limits())
    b = Client("b", "2" * 64, Limits())
    assert ctl.acquire(a).ok and ctl.acquire(b).ok
    d = ctl.acquire(a)
    assert not d.ok and d.reason == "server busy"
    ctl.release(b)
    assert ctl.acquire(a).ok  # capacity returns on release
    # a denied call never consumed quota or a rate token
    assert ctl._state["a"].used_today == 2


def test_audit_fingerprint_is_keyed(monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    import dre.transports.access as acc

    monkeypatch.setattr(acc, "_AUDIT_KEY", None)
    monkeypatch.setenv("DRE_AUDIT_KEY", "k" * 32)
    fp = acc.objective_fingerprint("Who created Quillon?")
    assert fp == acc.objective_fingerprint("Who created Quillon?")  # correlates
    assert not hashlib.sha256(b"Who created Quillon?").hexdigest().startswith(fp)  # not guessable
    monkeypatch.setattr(acc, "_AUDIT_KEY", None)
    monkeypatch.setenv("DRE_AUDIT_KEY", "short")  # too short: random per-process key instead
    assert acc.objective_fingerprint("Who created Quillon?") != fp


def test_auth_failure_audit_is_sampled_per_peer() -> None:
    from dre.transports.access import _FailureSampler

    now = [0.0]
    s = _FailureSampler(window_s=60, first=3, max_peers=2, clock=lambda: now[0])
    writes = [s.record("10.0.0.1") for _ in range(10)]
    assert [w for w, _ in writes] == [True] * 3 + [False] * 7
    now[0] = 61
    assert s.record("10.0.0.1") == (True, 7)  # summary of the suppressed failures
    s.record("10.0.0.2")
    s.record("10.0.0.3")  # bounded: oldest peer evicted
    assert len(s._peers) == 2
