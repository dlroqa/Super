"""Host interoperability through an independent MCP client: the MCP Inspector CLI (Node.js).

The Inspector is not built on the Python SDK the server uses, so these checks exercise the
wire protocol as a third-party host sees it: discovery, invocation, structured result
consumption, citations, duplicate-injection control, context budgeting and errors, over
stdio and Streamable HTTP (with the bearer token). Fixture backend only.

Requires ``npm ci --ignore-scripts`` in this directory (pinned in package-lock.json);
skipped otherwise. Cancellation is not covered here: the Inspector CLI cannot abandon a
call. Protocol-level cancellation is covered by tests/mcp_compliance (SDK client) and
tests/live (Streamable HTTP).
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from dre.compression.extractive import estimate_tokens
from dre.contracts.models import EvidencePacket
from tests.conftest import CORPUS, REPO

HERE = Path(__file__).parent
INSPECTOR = Path(os.environ.get("DRE_INSPECTOR_BIN", HERE / "node_modules/.bin/mcp-inspector"))
pytestmark = pytest.mark.skipif(not INSPECTOR.exists(), reason="MCP Inspector not installed (npm ci)")

SERVER = [sys.executable, "-m", "dre.transports.mcp_server", "--backend", "fixture",
          "--fixture-dir", str(CORPUS), "--no-cache"]  # fmt: skip
OBJ = "When was Quillon 4.2 released and how much did it reduce memory use?"


def inspect(*args: str, target: list[str] | None = None, env: dict[str, str] | None = None) -> Any:
    tgt = target if target is not None else ["-e", "DRE_CACHE_ENABLED=0", *SERVER, "--transport", "stdio"]
    for k, v in (env or {}).items():
        tgt = ["-e", f"{k}={v}", *tgt]
    proc = subprocess.run(
        [str(INSPECTOR), "--cli", *tgt, *args],
        capture_output=True, text=True, timeout=120, cwd=REPO,
    )  # fmt: skip
    # results are printed on stdout; Inspector errors as a JSON line on stderr
    for out in (proc.stdout.strip(), proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ""):
        try:
            return json.loads(out[out.index("{") :])
        except ValueError:
            continue
    pytest.fail(f"inspector output not JSON (rc={proc.returncode}): {proc.stdout[:500]} {proc.stderr[-800:]}")


def call(args: dict[str, Any], **kw: Any) -> Any:
    flat = [f"{k}={json.dumps(v) if not isinstance(v, str) else v}" for k, v in args.items()]
    return inspect("--method", "tools/call", "--tool-name", "dre_web_research", "--tool-arg", *flat, **kw)


def test_discovery_one_tool_with_schemas() -> None:
    tools = inspect("--method", "tools/list")["tools"]
    assert [t["name"] for t in tools] == ["dre_web_research"]
    t = tools[0]
    assert t["inputSchema"]["required"] == ["objective"]
    assert t["inputSchema"].get("additionalProperties") is False
    assert "evidence" in t["outputSchema"]["properties"]
    assert t.get("annotations", {}).get("readOnlyHint") is True


def test_invocation_structured_result_and_citations() -> None:
    r = call({"objective": OBJ, "mode": "quick"})
    assert r["isError"] is False
    packet = EvidencePacket.model_validate(r["structuredContent"])
    ids = {s.id for s in packet.sources}
    assert packet.evidence and all(e.source_id in ids for e in packet.evidence)
    assert all(s.url.startswith("https://") for s in packet.sources)
    assert any("3 June 2025" in e.passage for e in packet.evidence)
    # default text content mirrors the packet for text-only hosts (spec back-compat)
    assert json.loads(r["content"][0]["text"])["evidence"] == r["structuredContent"]["evidence"]


def test_summary_text_mode_prevents_duplicate_injection() -> None:
    r = call({"objective": OBJ, "mode": "quick"}, env={"DRE_MCP_TEXT_CONTENT": "summary"})
    text = r["content"][0]["text"]
    assert len(r["content"]) == 1 and len(text) < 200 and "structured content" in text
    assert r["structuredContent"]["evidence"]


@pytest.mark.parametrize("allowance", [512, 1500])
def test_context_budget_respected(allowance: int) -> None:
    r = call({"objective": OBJ, "mode": "standard", "max_evidence_tokens": allowance})
    raw = json.dumps(r["structuredContent"], separators=(",", ":"), ensure_ascii=False)
    assert estimate_tokens(raw) <= allowance + 8  # re-serialised by the client; +/- key order
    assert r["structuredContent"]["metrics"]["evidence_tokens"] <= allowance


def test_errors_are_reported_to_the_host() -> None:
    missing = call({"mode": "quick"})
    assert "error" in missing or missing.get("isError") is True
    unknown_field = call({"objective": OBJ, "shell": "rm -rf /"})
    assert "error" in unknown_field or unknown_field.get("isError") is True
    nope = inspect("--method", "tools/call", "--tool-name", "nope", "--tool-arg", "objective=x")
    assert "error" in nope


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture
def http_server() -> Iterator[tuple[str, str]]:
    port, token = _free_port(), "interop-test-token-0123456789abcdef"
    proc = subprocess.Popen(
        [*SERVER, "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO, env={**os.environ, "DRE_AUTH_TOKEN": token, "DRE_CACHE_ENABLED": "0"},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    try:
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    break
            except OSError:
                time.sleep(0.1)
        yield f"http://127.0.0.1:{port}/mcp", token
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def test_streamable_http_with_bearer_token(http_server: tuple[str, str]) -> None:
    url, token = http_server
    auth = ["--header", f"Authorization: Bearer {token}"]
    tools = inspect("--method", "tools/list", target=[url, "--transport", "http", *auth])
    assert [t["name"] for t in tools["tools"]] == ["dre_web_research"]
    r = inspect(
        "--method", "tools/call", "--tool-name", "dre_web_research",
        "--tool-arg", f"objective={OBJ}", "mode=quick",
        target=[url, "--transport", "http", *auth],
    )  # fmt: skip
    assert r["isError"] is False and r["structuredContent"]["evidence"]
    denied = subprocess.run(
        [str(INSPECTOR), "--cli", url, "--transport", "http", "--method", "tools/list"],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert "dre_web_research" not in denied.stdout
