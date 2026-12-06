import ipaddress
import socket
from typing import Any

import httpcore
import httpx
import pytest

from dre.retrieval.http import FetchError, FetchLimits, HttpFetcher
from dre.security import ssrf
from dre.security.ssrf import (
    BlockedDestinationError,
    GuardedNetworkBackend,
    NetworkPolicy,
    is_public_ip,
    validate_url,
)

POLICY = NetworkPolicy()


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://foo.localhost/",
        "http://10.0.0.5/",
        "http://172.16.3.4/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[fe80::1]/",
        "http://[fd00::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/",
        "http://0.0.0.0/",
        "http://100.64.0.1/",
        "http://2130706433/",
        "http://0x7f.0.0.1/",
        "http://127.1/",
        "http://0177.0.0.1/",
        "file:///etc/passwd",
        "gopher://example.com/",
        "ftp://example.com/",
        "http://user:pass@example.com/",
        "http://example.com:22/",
        "http://metadata.internal/",
        "http://printer.local/",
        "javascript:alert(1)",
        "http:///nohost",
    ],
)
def test_validate_url_blocks(url: str) -> None:
    with pytest.raises(BlockedDestinationError):
        validate_url(url, POLICY)


@pytest.mark.parametrize(
    "url", ["https://example.com/a?b=1", "http://93.184.216.34/", "https://[2606:4700::1]/"]
)
def test_validate_url_allows_public(url: str) -> None:
    validate_url(url, POLICY)


def test_is_public_ip() -> None:
    assert is_public_ip(ipaddress.ip_address("8.8.8.8"))
    for a in [
        "127.0.0.1",
        "10.1.1.1",
        "169.254.169.254",
        "::1",
        "fc00::1",
        "::ffff:10.0.0.1",
        "2002:0a00:0001::1",
    ]:
        assert not is_public_ip(ipaddress.ip_address(a)), a


def test_trusted_endpoint_is_narrow() -> None:
    p = NetworkPolicy(trusted_endpoints=frozenset({("127.0.0.1", 8888)}))
    validate_url("http://127.0.0.1:8888/search", p)
    with pytest.raises(BlockedDestinationError):
        validate_url("http://127.0.0.1:8889/", p)
    with pytest.raises(BlockedDestinationError):
        validate_url("http://127.0.0.1/", p)


class RecordingBackend(httpcore.AsyncNetworkBackend):
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    async def connect_tcp(
        self, host: str, port: int, timeout: Any = None, local_address: Any = None, socket_options: Any = None
    ) -> httpcore.AsyncNetworkStream:
        self.calls.append((host, port))
        raise httpcore.ConnectError("recorded")

    async def sleep(self, seconds: float) -> None:
        return None


def fake_dns(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> None:
    async def getaddrinfo(host: str, port: int, **kw: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in answers]

    monkeypatch.setattr(ssrf.anyio, "getaddrinfo", getaddrinfo)


@pytest.mark.anyio
async def test_dns_resolving_to_private_is_blocked_at_connect(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, ["10.0.0.7"])
    inner = RecordingBackend()
    with pytest.raises(httpcore.ConnectError, match="blocked"):
        await GuardedNetworkBackend(POLICY, inner).connect_tcp("rebind.example", 443)
    assert inner.calls == []  # never dialed


@pytest.mark.anyio
async def test_mixed_public_private_answers_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dns(monkeypatch, ["93.184.216.34", "127.0.0.1"])
    inner = RecordingBackend()
    with pytest.raises(httpcore.ConnectError):
        await GuardedNetworkBackend(POLICY, inner).connect_tcp("mixed.example", 443)
    assert inner.calls == []


@pytest.mark.anyio
async def test_connection_uses_validated_ip_not_hostname(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rebinding defence: the address checked is the address dialed (no second lookup)."""
    fake_dns(monkeypatch, ["93.184.216.34"])
    inner = RecordingBackend()
    with pytest.raises(httpcore.ConnectError):
        await GuardedNetworkBackend(POLICY, inner).connect_tcp("public.example", 443)
    assert inner.calls == [("93.184.216.34", 443)]


@pytest.mark.anyio
async def test_unix_socket_refused() -> None:
    with pytest.raises(httpcore.ConnectError):
        await GuardedNetworkBackend(POLICY).connect_unix_socket("/var/run/docker.sock")


def mock_fetcher(handler: Any, **limits: Any) -> HttpFetcher:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    return HttpFetcher(POLICY, FetchLimits(**limits), client=client)


@pytest.mark.anyio
async def test_redirect_to_metadata_endpoint_blocked() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    with pytest.raises(FetchError) as ei:
        await mock_fetcher(handler).fetch("https://public.example/", timeout_s=2)
    assert ei.value.kind == "blocked"


@pytest.mark.anyio
async def test_redirect_loop_bounded() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://public.example/again"})

    with pytest.raises(FetchError) as ei:
        await mock_fetcher(handler, max_redirects=3).fetch("https://public.example/", timeout_s=2)
    assert ei.value.kind == "redirects"


@pytest.mark.anyio
async def test_download_and_content_type_limits() -> None:
    big = b"<html>" + b"a" * 20000 + b"</html>"

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/pdf":
            return httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF")
        return httpx.Response(200, headers={"content-type": "text/html"}, content=big)

    f = mock_fetcher(handler, max_download_bytes=5000, max_decompressed_bytes=5000)
    with pytest.raises(FetchError) as ei:
        await f.fetch("https://public.example/big", timeout_s=2)
    assert ei.value.kind == "too_large"
    with pytest.raises(FetchError) as ei:
        await f.fetch("https://public.example/pdf", timeout_s=2)
    assert ei.value.kind == "content_type"


@pytest.mark.anyio
async def test_decompression_bomb_bounded() -> None:
    import gzip

    bomb = gzip.compress(b"<p>" + b"A" * 2_000_000 + b"</p>")

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-type": "text/html", "content-encoding": "gzip"}, content=bomb
        )

    with pytest.raises(FetchError) as ei:
        await mock_fetcher(handler, max_download_bytes=10_000_000, max_decompressed_bytes=100_000).fetch(
            "https://public.example/", timeout_s=2
        )
    assert ei.value.kind == "too_large"


@pytest.mark.anyio
async def test_conditional_request_headers_and_304() -> None:
    seen: dict[str, str] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(req.headers)
        return httpx.Response(304)

    res = await mock_fetcher(handler).fetch(
        "https://public.example/", timeout_s=2, etag='"v1"', last_modified="x"
    )
    assert res.not_modified and seen["if-none-match"] == '"v1"'


@pytest.mark.anyio
async def test_real_client_refuses_rebound_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """Through the real guarded transport (no HTTP mocks): a name resolving to loopback is never dialed."""
    from dre.retrieval.http import build_client

    fake_dns(monkeypatch, ["127.0.0.1"])
    f = HttpFetcher(POLICY, FetchLimits(), client=build_client(POLICY))
    with pytest.raises(FetchError) as ei:
        await f.fetch("http://rebind.example/", timeout_s=2)
    assert ei.value.kind == "blocked"
    await f.aclose()
