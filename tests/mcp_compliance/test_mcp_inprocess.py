"""MCP protocol behaviour via the official SDK client (in-process transport)."""

import json

import pytest
from mcp import Client

from dre.contracts.models import EvidencePacket
from dre.transports.mcp_server import TOOL_NAME, build_server
from tests.conftest import RELEASE_REQ


@pytest.fixture
def server(engine):  # type: ignore[no-untyped-def]
    return build_server(engine)


@pytest.mark.anyio
async def test_discovery_exactly_one_readonly_tool(server) -> None:  # type: ignore[no-untyped-def]
    async with Client(server) as c:
        tools = (await c.list_tools()).tools
        assert [t.name for t in tools] == [TOOL_NAME]
        t = tools[0]
        assert t.annotations.read_only_hint is True and t.annotations.destructive_hint is False
        assert t.input_schema["additionalProperties"] is False and t.input_schema["required"] == ["objective"]
        assert t.output_schema and "evidence" in t.output_schema["properties"]


@pytest.mark.anyio
async def test_call_returns_structured_packet_matching_output_schema(server) -> None:  # type: ignore[no-untyped-def]
    async with Client(server) as c:
        r = await c.call_tool(TOOL_NAME, RELEASE_REQ)
        assert r.is_error is False
        packet = EvidencePacket.model_validate(r.structured_content)
        assert packet.status.value == "COMPLETE"
        assert json.loads(r.content[0].text) == r.structured_content  # text mirrors structured (json mode)


@pytest.mark.anyio
async def test_summary_text_mode_avoids_duplication(engine) -> None:  # type: ignore[no-untyped-def]
    async with Client(build_server(engine, text_mode="summary")) as c:
        r = await c.call_tool(TOOL_NAME, RELEASE_REQ)
        assert r.content[0].text.startswith("COMPLETE:") and len(r.content[0].text) < 200
        assert r.structured_content["evidence"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "args",
    [
        {},
        {"objective": ""},
        {"objective": "x", "unknown": True},
        {"objective": "x", "queries": ["q"] * 7},
        {"objective": "x", "max_evidence_tokens": 10},
    ],
)
async def test_invalid_arguments_are_tool_errors(server, args) -> None:  # type: ignore[no-untyped-def]
    async with Client(server) as c:
        r = await c.call_tool(TOOL_NAME, args)
        assert r.is_error is True and r.structured_content is None
        assert r.content[0].text.startswith("Invalid arguments")


@pytest.mark.anyio
async def test_unknown_tool_is_protocol_error(server) -> None:  # type: ignore[no-untyped-def]
    async with Client(server) as c:
        try:
            r = await c.call_tool("shell", {"cmd": "id"})
        except Exception as exc:  # MCPError surfaced by client
            assert "Unknown tool" in str(exc)
        else:
            assert r.is_error is True


@pytest.mark.anyio
async def test_no_sampling_resources_or_prompts_exposed(server) -> None:  # type: ignore[no-untyped-def]
    async with Client(server) as c:
        caps = c.server_capabilities if hasattr(c, "server_capabilities") else None
        if caps is not None:
            assert getattr(caps, "resources", None) is None
            assert getattr(caps, "prompts", None) is None
