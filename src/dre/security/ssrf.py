"""SSRF protection (MASTER "Security from first network milestone", INV-007, INV-020).

Two layers:

1. ``validate_url`` - syntactic policy: scheme, port, credentials, IP literals.
2. ``GuardedNetworkBackend`` - an httpcore network backend that resolves the host
   itself, rejects the connection if *any* resolved address is non-public, and then
   dials the validated IP. Because resolution and connection happen in one place, a
   DNS-rebinding answer cannot be swapped in between the check and the connect, and
   every redirect hop (each new connection) is re-validated automatically.

TLS still verifies the certificate against the original hostname (httpcore passes the
origin host as ``server_hostname`` to ``start_tls``).

Trusted provider endpoints (e.g. a local SearXNG) are explicit, administrator-configured
``host:port`` exceptions applied only to the provider client - never to page fetches and
never derived from caller input.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import anyio
import httpcore
from httpcore._backends.auto import AutoBackend
from httpcore._backends.base import SOCKET_OPTION, AsyncNetworkBackend, AsyncNetworkStream

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class BlockedDestinationError(Exception):
    """A request targeted a destination forbidden by network policy."""


_EXTRA_BLOCKED_V4 = [
    ipaddress.ip_network(n)
    for n in (
        "0.0.0.0/8",
        "100.64.0.0/10",  # carrier-grade NAT
        "192.0.0.0/24",
        "192.0.2.0/24",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "255.255.255.255/32",
        "169.254.0.0/16",  # link-local incl. 169.254.169.254 cloud metadata
    )
]
_EXTRA_BLOCKED_V6 = [
    ipaddress.ip_network(n)
    for n in (
        "fc00::/7",
        "fe80::/10",
        "fec0::/10",
        "ff00::/8",
        "::/128",
        "::1/128",
        "64:ff9b:1::/48",
        "2001:db8::/32",
    )
]


def is_public_ip(ip: IPAddress) -> bool:
    """True only for globally routable unicast addresses."""
    if isinstance(ip, ipaddress.IPv6Address):
        mapped = ip.ipv4_mapped or ip.sixtofour
        if mapped is not None:
            return is_public_ip(mapped)
        if ip.teredo:
            return False
        if any(ip in n for n in _EXTRA_BLOCKED_V6):
            return False
    else:
        if any(ip in n for n in _EXTRA_BLOCKED_V4):
            return False
    return bool(
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _looks_like_ipv6(host: str) -> bool:
    return ":" in host


def _parse_ip_literal(host: str) -> IPAddress | None:
    h = host.strip("[]").rstrip(".")
    try:
        return ipaddress.ip_address(h)
    except ValueError:
        pass
    # Reject obfuscated numeric IPv4 forms (decimal/octal/hex) that resolvers accept.
    # Strict parsing failed; anything inet_aton still accepts (e.g. "2130706433",
    # "0x7f.1", "127.1", "0177.0.0.1") is an obfuscated IPv4 literal.
    try:
        socket.inet_aton(h)
    except OSError:
        return None
    raise BlockedDestinationError("obfuscated IP literal")


@dataclass(frozen=True)
class NetworkPolicy:
    allowed_schemes: frozenset[str] = frozenset({"http", "https"})
    allowed_ports: frozenset[int] = frozenset({80, 443, 8080, 8443})
    block_private: bool = True
    trusted_endpoints: frozenset[tuple[str, int]] = field(default_factory=frozenset)

    def is_trusted(self, host: str, port: int) -> bool:
        return (host.casefold().strip("[]"), port) in self.trusted_endpoints


def default_port(scheme: str) -> int:
    return 443 if scheme == "https" else 80


def validate_url(url: str, policy: NetworkPolicy) -> tuple[str, str, int]:
    """Validate a URL against policy; returns (scheme, host, port). Raises BlockedDestinationError."""
    if len(url) > 4096:
        raise BlockedDestinationError("url too long")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise BlockedDestinationError("malformed url") from exc
    scheme = parts.scheme.casefold()
    if scheme not in policy.allowed_schemes:
        raise BlockedDestinationError(f"scheme not allowed: {scheme or '(none)'}")
    if parts.username or parts.password:
        raise BlockedDestinationError("credentials in url not allowed")
    host = (parts.hostname or "").casefold()
    # percent-encoded hostnames ("%31%32%37.0.0.1") are decoded differently by different
    # layers; refuse them rather than guess (IPv6 zone ids "fe80::1%eth0" are IP literals)
    if "%" in host and not _looks_like_ipv6(host):
        raise BlockedDestinationError("percent-encoded host")
    host = host.rstrip(".")  # "localhost." / "127.0.0.1." are the same destinations
    if not host:
        raise BlockedDestinationError("missing host")
    port = port or default_port(scheme)
    if policy.is_trusted(host, port):
        return scheme, host, port
    if port not in policy.allowed_ports:
        raise BlockedDestinationError(f"port not allowed: {port}")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise BlockedDestinationError("local hostname")
    ip = _parse_ip_literal(host)
    if ip is not None and policy.block_private and not is_public_ip(ip):
        raise BlockedDestinationError("non-public ip literal")
    return scheme, host, port


async def resolve_public(host: str, port: int, policy: NetworkPolicy) -> list[str]:
    """Resolve and return addresses; raise if any resolved address is non-public."""
    literal = _parse_ip_literal(host)
    if literal is not None:
        addrs = [literal]
    else:
        try:
            infos = await anyio.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise BlockedDestinationError("dns resolution failed") from exc
        addrs = []
        for info in infos:
            raw = info[4][0]
            addrs.append(ipaddress.ip_address(str(raw).split("%", 1)[0]))
    if not addrs:
        raise BlockedDestinationError("no addresses")
    if policy.block_private and not policy.is_trusted(host, port):
        bad = [a for a in addrs if not is_public_ip(a)]
        if bad:
            raise BlockedDestinationError("destination resolves to non-public address")
    # stable order, deduplicated
    seen: list[str] = []
    for a in addrs:
        if str(a) not in seen:
            seen.append(str(a))
    return seen


class GuardedNetworkBackend(AsyncNetworkBackend):
    """httpcore backend that validates the actual connection destination."""

    def __init__(self, policy: NetworkPolicy, inner: AsyncNetworkBackend | None = None) -> None:
        self._policy = policy
        self._inner = inner or AutoBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[SOCKET_OPTION] | None = None,
    ) -> AsyncNetworkStream:
        if not self._policy.is_trusted(host, port) and port not in self._policy.allowed_ports:
            raise httpcore.ConnectError(f"blocked: port {port}")
        try:
            addrs = await resolve_public(host, port, self._policy)
        except BlockedDestinationError as exc:
            raise httpcore.ConnectError(f"blocked: {exc}") from exc
        last: Exception | None = None
        for addr in addrs:
            try:
                return await self._inner.connect_tcp(
                    addr, port, timeout=timeout, local_address=local_address, socket_options=socket_options
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout, OSError) as exc:
                last = exc
        raise httpcore.ConnectError(f"connect failed: {last}")

    async def connect_unix_socket(
        self, path: str, timeout: float | None = None, socket_options: Iterable[SOCKET_OPTION] | None = None
    ) -> AsyncNetworkStream:
        raise httpcore.ConnectError("unix sockets are not allowed")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)
