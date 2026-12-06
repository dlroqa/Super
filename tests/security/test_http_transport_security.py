import httpx
import pytest

from dre.transports.http_security import InsecureBindError, check_bind, is_loopback, tenant_scope
from dre.transports.rest import build_rest_app

TOKEN = "t" * 32


def test_loopback_detection() -> None:
    assert is_loopback("127.0.0.1") and is_loopback("::1") and is_loopback("localhost")
    assert not is_loopback("0.0.0.0") and not is_loopback("10.0.0.1")


def test_remote_bind_requires_strong_token() -> None:
    check_bind("127.0.0.1", None)
    with pytest.raises(InsecureBindError):
        check_bind("0.0.0.0", None)
    with pytest.raises(InsecureBindError):
        check_bind("0.0.0.0", "short")
    check_bind("0.0.0.0", TOKEN)


def test_tenant_scope_never_contains_secret() -> None:
    assert TOKEN not in tenant_scope(TOKEN) and tenant_scope(None) == "local"
    assert tenant_scope("a" * 30) != tenant_scope("b" * 30)


@pytest.mark.anyio
async def test_rest_auth_and_host_checks(engine) -> None:  # type: ignore[no-untyped-def]
    app = build_rest_app(engine, token=TOKEN)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8780"
    ) as c:
        assert (await c.get("/healthz")).status_code == 200  # health exempt from auth
        r = await c.post("/api/v1/research", json={"objective": "x"})
        assert r.status_code == 401
        r = await c.post(
            "/api/v1/research", json={"objective": "x"}, headers={"authorization": "Bearer wrong"}
        )
        assert r.status_code == 401
        r = await c.get("/healthz", headers={"host": "evil.example"})
        assert r.status_code == 421
        r = await c.post(
            "/api/v1/research",
            json={"objective": "Quillon 4.2 memory", "mode": "quick"},
            headers={"authorization": f"Bearer {TOKEN}"},
        )
        assert r.status_code == 200 and r.json()["schema_version"] == "1.0"
