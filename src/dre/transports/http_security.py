"""Foundational protections for network-facing transports (REST, MCP streamable-http).

* Loopback binding by default. Binding to a non-loopback address is refused unless a
  bearer token is configured (``DRE_AUTH_TOKEN``) - no insecure remote exposure.
* Constant-time bearer token check on every HTTP request when a token is configured.
* Host-header validation (DNS-rebinding protection) is enabled by the MCP SDK for the
  MCP transport and by :class:`HostCheckMiddleware` for REST.
* TLS must be terminated by a reverse proxy for remote deployments (see docs).
Per-client identity, limits, quotas and audit logging: :mod:`dre.transports.access`.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

LOOPBACK_NAMES = {"localhost", "127.0.0.1", "::1"}


class InsecureBindError(SystemExit):
    pass


def is_loopback(host: str) -> bool:
    if host in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def auth_token() -> str | None:
    tok = os.environ.get("DRE_AUTH_TOKEN", "").strip()
    return tok or None


def check_bind(host: str, credentials: Any, *, require_token_for_remote: bool = True) -> None:
    """Refuse non-loopback binding without credentials.

    ``credentials`` is a bearer token (str), a ``ClientRegistry`` or None."""
    if is_loopback(host):
        return
    if isinstance(credentials, str) or credentials is None:
        token = credentials
        configured = bool(token)
    else:
        configured = bool(credentials.enabled)
        token = None if os.environ.get("DRE_CLIENTS_FILE", "").strip() else auth_token()
    if require_token_for_remote and not configured:
        raise InsecureBindError(
            f"refusing to bind to non-loopback address {host!r} without DRE_AUTH_TOKEN or "
            "DRE_CLIENTS_FILE; configure credentials and terminate TLS at a reverse proxy"
        )
    if token and len(token) < 24:
        raise InsecureBindError("DRE_AUTH_TOKEN must be at least 24 characters")


def tenant_scope(token: str | None) -> str:
    """Cache isolation scope derived from the credential (never the raw secret)."""
    if not token:
        return "local"
    return "tok:" + hashlib.sha256(token.encode()).hexdigest()[:16]


async def _send_json(
    send: Send, status: int, body: dict[str, Any], headers: list[tuple[bytes, bytes]] | None = None
) -> None:
    payload = json.dumps(body).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode()),
            ]
            + (headers or []),
        }
    )
    await send({"type": "http.response.body", "body": payload})


class BearerAuthMiddleware:
    def __init__(
        self, app: ASGIApp, token: str | None, *, exempt_paths: frozenset[str] = frozenset()
    ) -> None:
        self.app = app
        self.token = token
        self.exempt = exempt_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.token is None or scope.get("path") in self.exempt:
            await self.app(scope, receive, send)
            return
        header = b""
        for k, v in scope.get("headers", []):
            if k == b"authorization":
                header = v
                break
        expected = b"Bearer " + self.token.encode()
        if not hmac.compare_digest(header, expected):
            await _send_json(send, 401, {"error": "unauthorized"}, [(b"www-authenticate", b"Bearer")])
            return
        await self.app(scope, receive, send)


class HostCheckMiddleware:
    """Reject requests whose Host header is not allow-listed (DNS-rebinding protection)."""

    def __init__(self, app: ASGIApp, allowed_hosts: list[str]) -> None:
        self.app = app
        self.allowed = {h.casefold() for h in allowed_hosts}

    def _ok(self, host: str) -> bool:
        host = host.casefold()
        if host in self.allowed or "*" in self.allowed:
            return True
        name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
        return f"{name}:*" in self.allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            host = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"host"), "")
            if not self._ok(host):
                await _send_json(send, 421, {"error": "misdirected request (host not allowed)"})
                return
        await self.app(scope, receive, send)


def default_allowed_hosts(bind_host: str) -> list[str]:
    hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    extra = [h.strip() for h in os.environ.get("DRE_ALLOWED_HOSTS", "").split(",") if h.strip()]
    if not is_loopback(bind_host) and not extra:
        # remote binding with token: hosts must be listed explicitly
        return hosts
    return hosts + extra


async def serve_http(app: Any, *, host: str, port: int, lifespan: str = "off") -> None:
    """Run uvicorn with graceful SIGINT/SIGTERM handling that lets the caller clean up.

    uvicorn (>= 0.29) re-raises a captured signal when ``serve()`` returns, so the default handler
    killed the process before the caller's ``finally`` could close the engine (REG-021: caches,
    SQLite and HTTP clients were never closed on ``kill``). Here the signal only starts uvicorn's
    graceful shutdown (in-flight calls drain); ``serve()`` then returns normally.
    """
    import signal
    import threading
    from collections.abc import Iterator
    from contextlib import contextmanager

    import uvicorn
    from uvicorn.server import HANDLED_SIGNALS

    class _Server(uvicorn.Server):
        @contextmanager
        def capture_signals(self) -> Iterator[None]:
            if threading.current_thread() is not threading.main_thread():
                yield
                return
            original = {sig: signal.signal(sig, self.handle_exit) for sig in HANDLED_SIGNALS}
            try:
                yield
            finally:
                for sig, handler in original.items():
                    signal.signal(sig, handler)

    config = uvicorn.Config(app, host=host, port=port, log_level="warning", lifespan=lifespan)  # type: ignore[arg-type]
    await _Server(config).serve()
