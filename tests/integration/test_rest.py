import httpx
import pytest

from dre.contracts.models import EvidencePacket
from dre.transports.rest import build_rest_app
from tests.conftest import RELEASE_REQ


@pytest.fixture
async def client(engine):  # type: ignore[no-untyped-def]
    app = build_rest_app(engine, max_body=4096)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8780"
    ) as c:
        yield c


@pytest.mark.anyio
async def test_research_endpoint(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/v1/research", json=RELEASE_REQ)
    assert r.status_code == 200
    packet = EvidencePacket.model_validate(r.json())
    assert packet.status.value == "COMPLETE" and packet.evidence


@pytest.mark.anyio
async def test_validation_and_protocol_errors(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/v1/research", json={"objective": "x", "extra": 1})
    assert r.status_code == 422 and r.json()["error"] == "validation_error"
    assert (
        await client.post("/api/v1/research", content=b"x", headers={"content-type": "text/plain"})
    ).status_code == 415
    assert (
        await client.post("/api/v1/research", content=b"{", headers={"content-type": "application/json"})
    ).status_code == 400
    assert (await client.post("/api/v1/research", json=[1])).status_code == 400
    big = {"objective": "x" * 5000}
    assert (await client.post("/api/v1/research", json=big)).status_code == 413
    assert (await client.get("/api/v1/research")).status_code == 405


@pytest.mark.anyio
async def test_health_and_schema(client: httpx.AsyncClient) -> None:
    h = (await client.get("/healthz")).json()
    assert h["status"] == "ok" and h["backend"] == "fixture"
    s = (await client.get("/api/v1/schema")).json()
    assert s["input"]["additionalProperties"] is False and "evidence" in s["output"]["properties"]
