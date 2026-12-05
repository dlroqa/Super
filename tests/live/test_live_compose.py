"""Docker Compose stack check (live workflow only): `compose.yaml` brings up dre (Streamable
HTTP, bearer token) + private SearXNG; a real MCP client connects through the published
loopback port, and the dre container reaches SearXNG over the compose network.

Requires ``DRE_COMPOSE_URL`` (e.g. http://127.0.0.1:8765/mcp) and ``DRE_AUTH_TOKEN``.
"""

from __future__ import annotations

import os

import httpx
import pytest

from dre.contracts.models import EvidencePacket
from tests.live.test_live_searxng import record, summary

URL = os.environ.get("DRE_COMPOSE_URL", "")
TOKEN = os.environ.get("DRE_AUTH_TOKEN", "")
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not (URL and TOKEN), reason="compose stack not running"),
]


@pytest.mark.anyio
async def test_compose_rejects_unauthenticated_requests() -> None:
    async with httpx.AsyncClient() as h:
        r = await h.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, timeout=10)
        assert r.status_code == 401
        r = await h.post(
            URL, json={}, headers={"Authorization": "Bearer wrong-token-wrong-token"}, timeout=10
        )
        assert r.status_code == 401


@pytest.mark.anyio
async def test_compose_mcp_research_through_stack() -> None:
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    http = create_mcp_http_client(headers={"Authorization": f"Bearer {TOKEN}"})
    async with http, Client(streamable_http_client(URL, http_client=http)) as c:
        assert [t.name for t in (await c.list_tools()).tools] == ["dre_web_research"]
        r = await c.call_tool(
            "dre_web_research", {"objective": "What does HTTP status code 429 mean?", "mode": "quick"}
        )
    p = EvidencePacket.model_validate(r.structured_content)
    record("compose", summary(p))
    assert p.evidence, p.limitations  # evidence came via dre -> searxng (compose network) -> web
    assert p.metrics.queries_executed >= 1
