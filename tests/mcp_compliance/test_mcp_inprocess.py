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


@pytest.mark.anyio
async def test_protocol_level_cancellation_stops_engine_work(engine) -> None:  # type: ignore[no-untyped-def]
    """Abandoning a call makes the SDK send `notifications/cancelled`; the server must stop
    the engine's outstanding work (not finish it in the background) and stay usable."""
    import anyio

    started = anyio.Event()
    finished: list[bool] = []
    real_search = engine.provider.search

    async def slow_search(*a, **kw):  # type: ignore[no-untyped-def]
        started.set()
        try:
            await anyio.sleep(30)
        finally:
            finished.append(True)  # runs on cancellation too
        return await real_search(*a, **kw)

    engine.provider.search = slow_search
    server = build_server(engine)
    async with Client(server) as c:
        with anyio.move_on_after(10) as scope:
            async with anyio.create_task_group() as tg:

                async def call() -> None:
                    await c.call_tool(TOOL_NAME, {"objective": "Quillon 4.2 memory", "mode": "quick"})

                tg.start_soon(call)
                await started.wait()
                tg.cancel_scope.cancel()  # caller abandons the request -> notifications/cancelled
        assert not scope.cancelled_caught
        with anyio.fail_after(5):
            while server.dre_stats["cancelled"] == 0:
                await anyio.sleep(0.01)
        assert finished, "provider search kept running after cancellation"
        assert server.dre_stats["completed"] == 0
        engine.provider.search = real_search
        r = await c.call_tool(TOOL_NAME, RELEASE_REQ)  # server still serves after a cancel
        assert r.is_error is False and server.dre_stats["completed"] == 1


@pytest.mark.anyio
async def test_capability_negotiation_advertises_tools_only(server) -> None:  # type: ignore[no-untyped-def]
    """Initialization negotiates a protocol version and the server advertises only `tools`
    (no prompts, resources, logging, completions or tasks: nothing untested is offered)."""
    async with Client(server) as c:
        caps = c.server_capabilities
        assert c.protocol_version and c.server_info.name == "dre-mcp"
        assert caps.tools is not None and caps.tools.list_changed is False
        assert caps.prompts is None and caps.resources is None and caps.completions is None
        assert caps.logging is None and caps.tasks is None
