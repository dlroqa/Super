"""MVP gate: a real MCP client discovers the tool and gets evidence over stdio and HTTP."""

import os
import socket
import subprocess
import sys
import time

import anyio
import httpx
import pytest
from mcp import Client, StdioServerParameters

from dre.contracts.models import EvidencePacket
from tests.conftest import CORPUS, RELEASE_REQ, REPO

pytestmark = pytest.mark.slow
SERVER_ARGS = [
    "-m",
    "dre.transports.mcp_server",
    "--backend",
    "fixture",
    "--fixture-dir",
    str(CORPUS),
    "--no-cache",
]


@pytest.mark.anyio
async def test_stdio_end_to_end() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[*SERVER_ARGS, "--transport", "stdio"],
        cwd=str(REPO),
        env={"DRE_CACHE_ENABLED": "0", "PYTHONUNBUFFERED": "1"},
    )
    with anyio.fail_after(60):
        async with Client(params) as c:
            tools = (await c.list_tools()).tools
            assert [t.name for t in tools] == ["dre_web_research"]
            r = await c.call_tool("dre_web_research", RELEASE_REQ)
            packet = EvidencePacket.model_validate(r.structured_content)
            assert packet.status.value == "COMPLETE" and packet.evidence


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def start_http(port: int, extra_env: dict[str, str] | None = None) -> subprocess.Popen[bytes]:
    env = {**os.environ, "DRE_CACHE_ENABLED": "0", **(extra_env or {})}
    proc = subprocess.Popen(
        [sys.executable, *SERVER_ARGS, "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return proc
        except OSError as exc:
            if proc.poll() is not None:
                raise RuntimeError(proc.stderr.read().decode() if proc.stderr else "server exited") from exc
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError("server did not start")


@pytest.mark.anyio
async def test_streamable_http_end_to_end() -> None:
    port = free_port()
    proc = start_http(port)
    try:
        with anyio.fail_after(60):
            async with Client(f"http://127.0.0.1:{port}/mcp") as c:
                tools = (await c.list_tools()).tools
                assert [t.name for t in tools] == ["dre_web_research"]
                r = await c.call_tool("dre_web_research", RELEASE_REQ)
                assert EvidencePacket.model_validate(r.structured_content).evidence
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.mark.anyio
async def test_streamable_http_requires_token_when_configured() -> None:
    port = free_port()
    proc = start_http(port, {"DRE_AUTH_TOKEN": "x" * 32})
    try:
        async with httpx.AsyncClient() as h:
            r = await h.post(
                f"http://127.0.0.1:{port}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}
            )
            assert r.status_code == 401
            r = await h.post(f"http://127.0.0.1:{port}/mcp", json={}, headers={"host": "evil.example"})
            assert r.status_code in (401, 403, 421)
    finally:
        proc.terminate()
        proc.wait(10)


def test_remote_bind_without_token_refused() -> None:
    r = subprocess.run(
        [sys.executable, *SERVER_ARGS, "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "1"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
        env={k: v for k, v in os.environ.items() if k != "DRE_AUTH_TOKEN"},
    )
    assert r.returncode != 0 and "refusing to bind" in r.stderr


@pytest.mark.anyio
async def test_streamable_http_client_cancellation_stops_server_work(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Over Streamable HTTP, abandoning a tools/call (the SDK aborts the request stream or
    sends `notifications/cancelled`, depending on protocol version) must stop the server's
    research instead of letting it run to completion."""
    import json
    import shutil

    corpus = tmp_path / "corpus"
    shutil.copytree(CORPUS, corpus)
    index = json.loads((corpus / "index.json").read_text())
    index["search_latency_s"] = 20
    (corpus / "index.json").write_text(json.dumps(index))
    port = free_port()
    args = [a if a != str(CORPUS) else str(corpus) for a in SERVER_ARGS]
    proc = subprocess.Popen(
        [sys.executable, *args, "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO,
        env={**os.environ, "DRE_CACHE_ENABLED": "0", "DRE_LOG_LEVEL": "INFO"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.2)
        t0 = time.monotonic()
        async with Client(f"http://127.0.0.1:{port}/mcp") as c:
            with anyio.move_on_after(2):
                await c.call_tool("dre_web_research", {"objective": "Quillon 4.2 memory", "mode": "quick"})
            assert time.monotonic() - t0 < 15
            assert (await c.list_tools()).tools  # session still healthy after the cancel
    finally:
        await anyio.sleep(1.5)
        proc.terminate()
        _, err = proc.communicate(timeout=10)
    log = err.decode(errors="replace")
    assert "tool call cancelled by client" in log, log[-2000:]
    assert "status=COMPLETE" not in log  # the research did not run to completion
