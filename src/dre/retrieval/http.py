"""Secure static HTTP retrieval (MASTER "Extraction", "Security").

* Connections go through :class:`GuardedNetworkBackend` (actual-destination SSRF checks).
* Redirects are followed manually; every hop is re-validated against policy.
* Bodies are streamed with hard caps on wire bytes and decompressed bytes.
* Only allow-listed content types are accepted.
* Proxy environment variables are ignored (``trust_env=False``) so they cannot bypass checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin

import httpcore
import httpx

from dre.security.ssrf import BlockedDestinationError, GuardedNetworkBackend, NetworkPolicy, validate_url

USER_AGENT = "DRE-MCP/0.1 (+deterministic research engine; read-only)"


class FetchError(Exception):
    def __init__(self, kind: str, detail: str = "", *, status: int | None = None) -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.status = status


@dataclass(frozen=True)
class FetchLimits:
    max_redirects: int = 5
    max_download_bytes: int = 3_000_000
    max_decompressed_bytes: int = 6_000_000
    allowed_content_types: frozenset[str] = frozenset({"text/html", "application/xhtml+xml", "text/plain"})
    # opt-in binary document types (ADR-0022): body kept as bytes, own download ceiling
    document_types: frozenset[str] = frozenset()
    max_document_bytes: int = 10_000_000


@dataclass
class FetchResult:
    requested_url: str
    final_url: str
    status: int
    content_type: str
    text: str
    wire_bytes: int
    etag: str | None = None
    last_modified: str | None = None
    not_modified: bool = False
    # binary documents (ADR-0022): the raw body; ``text`` is then empty
    body: bytes = b""
    # first bytes of the body, for signature checks (format routing never trusts the type alone)
    head: bytes = b""


class Fetcher(Protocol):
    async def fetch(
        self, url: str, *, timeout_s: float, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult: ...

    async def aclose(self) -> None: ...


class _GuardedTransport(httpx.AsyncHTTPTransport):
    """httpx transport whose connection pool uses the SSRF-guarded network backend."""

    def __init__(self, policy: NetworkPolicy, *, max_connections: int = 20) -> None:
        super().__init__(trust_env=False, retries=0)
        ssl_context = httpx.create_ssl_context(trust_env=False)
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            max_connections=max_connections,
            max_keepalive_connections=max_connections,
            keepalive_expiry=15.0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=GuardedNetworkBackend(policy),
        )


def build_client(policy: NetworkPolicy, *, max_connections: int = 20) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=_GuardedTransport(policy, max_connections=max_connections),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,text/plain;q=0.8"},
    )


class HttpFetcher:
    def __init__(
        self, policy: NetworkPolicy, limits: FetchLimits, client: httpx.AsyncClient | None = None
    ) -> None:
        self._policy = policy
        self._limits = limits
        self._client = client or build_client(policy)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def fetch(
        self, url: str, *, timeout_s: float, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        current = url
        timeout = httpx.Timeout(timeout_s)
        lim = self._limits
        accept = "text/html,application/xhtml+xml,text/plain;q=0.8" + "".join(
            f",{t};q=0.7" for t in sorted(lim.document_types)
        )
        for _hop in range(self._limits.max_redirects + 1):
            try:
                validate_url(current, self._policy)
            except BlockedDestinationError as exc:
                raise FetchError("blocked", str(exc)) from exc
            headers: dict[str, str] = {"Accept": accept}
            if current == url:
                if etag:
                    headers["If-None-Match"] = etag
                if last_modified:
                    headers["If-Modified-Since"] = last_modified
            try:
                async with self._client.stream("GET", current, headers=headers, timeout=timeout) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = resp.headers.get("location")
                        if not loc:
                            raise FetchError("http", "redirect without location")
                        current = urljoin(current, loc)
                        continue
                    if resp.status_code == 304:
                        return FetchResult(
                            url, current, 304, "", "", 0, etag, last_modified, not_modified=True
                        )
                    if resp.status_code >= 400:
                        raise FetchError("http", f"status {resp.status_code}", status=resp.status_code)
                    ctype = resp.headers.get("content-type", "").split(";", 1)[0].strip().casefold()
                    is_doc = ctype in lim.document_types
                    if ctype not in lim.allowed_content_types and not is_doc:
                        raise FetchError("content_type", ctype or "(missing)")
                    max_wire = lim.max_document_bytes if is_doc else lim.max_download_bytes
                    max_decoded = lim.max_document_bytes if is_doc else lim.max_decompressed_bytes
                    declared = resp.headers.get("content-length")
                    if declared and declared.isdigit() and int(declared) > max_wire:
                        raise FetchError("too_large", "content-length exceeds limit")
                    chunks: list[bytes] = []
                    decoded = 0
                    async for chunk in resp.aiter_bytes():
                        decoded += len(chunk)
                        if decoded > max_decoded:
                            raise FetchError("too_large", "decompressed size exceeds limit")
                        if resp.num_bytes_downloaded > max_wire:
                            raise FetchError("too_large", "download exceeds limit")
                        chunks.append(chunk)
                    body = b"".join(chunks)
                    if is_doc:
                        return FetchResult(
                            url,
                            current,
                            resp.status_code,
                            ctype,
                            "",
                            resp.num_bytes_downloaded,
                            resp.headers.get("etag"),
                            resp.headers.get("last-modified"),
                            body=body,
                            head=body[:1024],
                        )
                    encoding = resp.charset_encoding or "utf-8"
                    try:
                        text = body.decode(encoding, errors="replace")
                    except LookupError:
                        text = body.decode("utf-8", errors="replace")
                    return FetchResult(
                        url,
                        current,
                        resp.status_code,
                        ctype,
                        text,
                        resp.num_bytes_downloaded,
                        resp.headers.get("etag"),
                        resp.headers.get("last-modified"),
                        head=body[:1024],
                    )
            except FetchError:
                raise
            except httpx.TimeoutException as exc:
                raise FetchError("timeout", type(exc).__name__) from exc
            except httpx.HTTPError as exc:
                msg = str(exc)
                kind = "blocked" if "blocked:" in msg else "network"
                raise FetchError(kind, msg[:200]) from exc
        raise FetchError("redirects", "too many redirects")
