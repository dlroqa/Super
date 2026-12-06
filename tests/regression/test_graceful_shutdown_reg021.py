"""REG-021: SIGTERM killed the HTTP servers before the engine was closed.

uvicorn re-raises a captured SIGINT/SIGTERM after its graceful shutdown; with the default handler
the process died with -SIGTERM inside ``serve()``, so ``engine.aclose()`` (cache, SQLite, HTTP
clients) never ran. Found by the load test (``benchmarks/run_load_test.py``, shutdown phase).
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

REPO = Path(__file__).resolve().parents[2]
CORPUS = REPO / "tests" / "fixtures" / "corpus"

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX signal semantics")


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_healthy(proc: subprocess.Popen[bytes], url: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert proc.poll() is None, "server exited during start-up"
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            time.sleep(0.2)
    raise AssertionError("server did not start")


@pytest.mark.parametrize(
    ("cmd", "health"),
    [
        (["-m", "dre", "serve"], "/healthz"),
        (["-m", "dre.transports.mcp_server", "--transport", "streamable-http"], "/"),
    ],
    ids=["rest", "mcp-http"],
)
def test_sigterm_drains_and_closes_engine(tmp_path: Path, cmd: list[str], health: str) -> None:
    port = _port()
    env = {**os.environ, "DRE_CACHE_PATH": str(tmp_path / "c.sqlite3"), "DRE_LOG_LEVEL": "INFO"}
    for k in ("DRE_AUTH_TOKEN", "DRE_CLIENTS_FILE"):
        env.pop(k, None)
    args = [sys.executable, *cmd, "--backend", "fixture", "--fixture-dir", str(CORPUS)]
    args += ["--host", "127.0.0.1", "--port", str(port)]
    log = tmp_path / "server.log"
    with log.open("wb") as fh:
        proc = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL, stderr=fh)
    try:
        _wait_healthy(proc, f"http://127.0.0.1:{port}{health}")
        proc.send_signal(signal.SIGTERM)
        rc = proc.wait(20)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert rc == 0, f"exit {rc}; log tail: {log.read_text(errors='replace')[-800:]}"
