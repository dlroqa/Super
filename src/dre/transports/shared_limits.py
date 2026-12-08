"""Optional shared resource controls on a Redis/Valkey-compatible server (ADR-0028, V05 §25–§26).

Without ``DRE_SHARED_LIMITS_URL`` nothing here is used: each process keeps its in-memory
``AccessController`` (ADR-0010). With it, every admission is one Lua script, atomic on the
server, that checks and updates in a single step:

- global concurrency across all instances (``max_total``);
- per-client daily quota (UTC day computed from the **server's** ``TIME``, so instance clocks
  never disagree);
- per-client concurrency;
- the per-client token bucket (rate).

There is no window between admission and accounting.

**Leases.** Each admitted call holds a lease, a sorted-set member scored by its expiry. Request
deadlines are hard caps (``max_deadline_s``), so a lease lasts ``max_deadline_s + 30 s`` and
never needs renewal. A crashed or killed instance's leases expire by themselves, and release
removes the lease at once. Quotas live in the server, so restarting DRE does not reset them;
restarting the server without persistence does (operators should enable AOF or RDB).

**Outage policy** (``DRE_SHARED_LIMITS_ON_OUTAGE``):

- ``fail_closed`` (default): every call is refused with ``limits backend unavailable``.
- ``local_fallback``: the explicitly configured, bounded in-memory limits of this process apply.
  This is never unlimited, and each switch is audited.

Client: a minimal RESP2 implementation (``AUTH``, ``SELECT``, ``EVAL``, ``PING``) over anyio. It
has no dependency, and ``rediss://`` uses TLS. Credentials come only from the URL, which is a
secret, and are never logged.
"""

from __future__ import annotations

import os
import ssl
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote, urlsplit

import anyio
from anyio.streams.buffered import BufferedByteReceiveStream

from dre.transports.access import AccessController, Client, Decision, audit

ACQUIRE = r"""
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local day = math.floor(now / 86400)
local to_midnight = math.max(1, math.floor((day + 1) * 86400 - now))
local conc, glob, rate = KEYS[1], KEYS[2], KEYS[3]
local quota = KEYS[4] .. ':' .. day
local burst, per_s = tonumber(ARGV[1]), tonumber(ARGV[2]) / 60
local max_conc, daily, max_total = tonumber(ARGV[3]), tonumber(ARGV[4]), tonumber(ARGV[5])
local lease, ttl = ARGV[6], tonumber(ARGV[7])
redis.call('ZREMRANGEBYSCORE', conc, '-inf', now)
redis.call('ZREMRANGEBYSCORE', glob, '-inf', now)
if max_total > 0 and redis.call('ZCARD', glob) >= max_total then
  return {0, 'server busy', 1}
end
if tonumber(redis.call('GET', quota) or '0') >= daily then
  return {0, 'daily quota exhausted', to_midnight}
end
if redis.call('ZCARD', conc) >= max_conc then
  return {0, 'too many concurrent requests', 1}
end
local b = redis.call('HMGET', rate, 'tokens', 'ts')
local tokens = tonumber(b[1]) or burst
local ts = tonumber(b[2]) or now
tokens = math.min(burst, tokens + math.max(0, now - ts) * per_s)
if tokens < 1 then
  redis.call('HSET', rate, 'tokens', tostring(tokens), 'ts', tostring(now))
  redis.call('EXPIRE', rate, 86400)
  return {0, 'rate limit exceeded', math.max(1, math.ceil((1 - tokens) / per_s))}
end
redis.call('HSET', rate, 'tokens', tostring(tokens - 1), 'ts', tostring(now))
redis.call('EXPIRE', rate, 86400)
redis.call('INCR', quota)
redis.call('EXPIRE', quota, to_midnight + 3600)
local exp = now + ttl
redis.call('ZADD', conc, exp, lease)
redis.call('EXPIRE', conc, ttl + 60)
redis.call('ZADD', glob, exp, lease)
redis.call('EXPIRE', glob, ttl + 60)
return {1, '', 0}
"""

RELEASE = r"""
redis.call('ZREM', KEYS[1], ARGV[1])
redis.call('ZREM', KEYS[2], ARGV[1])
return 1
"""


class BackendError(Exception):
    pass


# Replies DRE expects are a few short values; anything larger is a protocol error (REG-034).
MAX_LINE = 65536
MAX_BULK = 1 << 20
MAX_ARRAY = 64
MAX_DEPTH = 4


class RespClient:
    """One connection, serialized by a lock; reconnects after any error."""

    def __init__(self, url: str, *, timeout_s: float = 0.5) -> None:
        u = urlsplit(url)
        if u.scheme not in ("redis", "rediss") or not u.hostname:
            raise ValueError("shared limits URL must be redis:// or rediss://")
        self.host, self.port, self.tls = u.hostname, u.port or 6379, u.scheme == "rediss"
        self.user = unquote(u.username) if u.username else None
        self.password = unquote(u.password) if u.password else None
        self.db = int((u.path or "/0").strip("/") or 0)
        self.timeout_s = timeout_s
        self._stream: Any = None
        self._rx: BufferedByteReceiveStream | None = None
        self._lock = anyio.Lock()

    async def _connect(self) -> None:
        if self.tls:
            self._stream = await anyio.connect_tcp(
                self.host, self.port, ssl_context=ssl.create_default_context(), tls_hostname=self.host
            )
        else:
            self._stream = await anyio.connect_tcp(self.host, self.port)
        self._rx = BufferedByteReceiveStream(self._stream)
        if self.password is not None:
            await self._roundtrip(["AUTH", *([self.user] if self.user else []), self.password])
        if self.db:
            await self._roundtrip(["SELECT", str(self.db)])

    async def close(self) -> None:
        if self._stream is not None:
            with anyio.CancelScope(shield=True):
                await self._stream.aclose()
        self._stream, self._rx = None, None

    async def call(self, *args: str) -> Any:
        async with self._lock:
            try:
                with anyio.fail_after(self.timeout_s):
                    if self._stream is None:
                        await self._connect()
                    return await self._roundtrip(list(args))
            except BackendError:
                raise
            except (OSError, TimeoutError, anyio.EndOfStream, anyio.IncompleteRead, anyio.BrokenResourceError,
                    anyio.ClosedResourceError, ssl.SSLError) as exc:  # fmt: skip
                await self.close()
                raise BackendError(type(exc).__name__) from None

    async def _roundtrip(self, args: list[str]) -> Any:
        out = bytearray(f"*{len(args)}\r\n".encode())
        for a in args:
            b = a.encode()
            out += b"$%d\r\n%s\r\n" % (len(b), b)
        await self._stream.send(bytes(out))
        return await self._read()

    async def _read(self, depth: int = 0) -> Any:
        """One RESP2 reply. The server is not trusted to bound it (REG-034): lengths, array sizes
        and nesting are capped, and any malformed reply closes the connection as a BackendError,
        so the configured outage policy applies instead of an unexpected exception."""
        if self._rx is None:
            raise BackendError("not connected")
        try:
            line = await self._rx.receive_until(b"\r\n", MAX_LINE)
            kind, rest = line[:1], line[1:]
            if kind == b"+":
                return rest.decode()
            if kind == b"-":
                await self.close()
                raise BackendError(rest.decode(errors="replace")[:200])
            if kind == b":":
                return int(rest)
            if kind == b"$":
                n = int(rest)
                if n < 0:
                    return None
                if n > MAX_BULK:
                    raise ValueError("bulk reply too large")
                data = await self._rx.receive_exactly(n + 2)
                if data[-2:] != b"\r\n":
                    raise ValueError("bulk reply not terminated")
                return data[:-2].decode()
            if kind == b"*":
                n = int(rest)
                if n < 0:
                    return None
                if n > MAX_ARRAY or depth >= MAX_DEPTH:
                    raise ValueError("array reply too large or too deep")
                return [await self._read(depth + 1) for _ in range(n)]
            raise ValueError("unknown reply type")
        except (ValueError, UnicodeDecodeError, anyio.DelimiterNotFound) as exc:
            await self.close()
            raise BackendError("protocol error") from exc


@dataclass
class SharedAccessController:
    """Same interface as ``AccessController`` (async variants), shared across instances."""

    client: RespClient
    max_total: int | None
    lease_ttl_s: int
    on_outage: str = "fail_closed"
    prefix: str = "dre"
    fallback: AccessController | None = None
    _degraded: bool = False

    def _keys(self, cid: str) -> list[str]:
        p = "{" + self.prefix + "}"  # one hash slot, so the script also runs on a cluster
        return [f"{p}:conc:{cid}", f"{p}:global", f"{p}:rate:{cid}", f"{p}:quota:{cid}"]

    async def acquire_async(self, c: Client) -> Decision:
        lim = c.limits
        lease = uuid.uuid4().hex
        try:
            res = await self.client.call(
                "EVAL", ACQUIRE, "4", *self._keys(c.id),
                str(lim.burst), str(lim.rate_per_minute), str(lim.max_concurrent), str(lim.daily_quota),
                str(self.max_total or 0), lease, str(self.lease_ttl_s),
            )  # fmt: skip
        except BackendError as exc:
            return self._outage(c, str(exc))
        if self._degraded:
            self._degraded = False
            audit("shared_limits_restored", client="-", transport="shared")
        try:
            ok, reason, retry = int(res[0]), str(res[1] or ""), int(res[2])
        except (TypeError, ValueError, IndexError, KeyError):  # unexpected reply shape (REG-034)
            return self._outage(c, "protocol error")
        return Decision(bool(ok), reason, retry, lease=lease if ok else "", shared=True)

    def _outage(self, c: Client, why: str) -> Decision:
        if not self._degraded:
            self._degraded = True
            audit(
                "shared_limits_unavailable", client="-", transport="shared", error=why, policy=self.on_outage
            )
        if self.on_outage == "local_fallback" and self.fallback is not None:
            return self.fallback.acquire(c)  # bounded per-process limits, never unlimited
        return Decision(False, "limits backend unavailable", 5)

    async def release_async(self, c: Client, decision: Decision) -> None:
        if not decision.shared:
            if self.fallback is not None:
                self.fallback.release(c)
            return
        try:
            with anyio.CancelScope(shield=True):
                await self.client.call("EVAL", RELEASE, "2", *self._keys(c.id)[:2], decision.lease)
        except BackendError:
            pass  # the lease expires after lease_ttl_s; nothing is leaked for longer

    async def aclose(self) -> None:
        await self.client.close()


def access_from_env(
    *, max_total: int | None, max_deadline_s: float
) -> AccessController | SharedAccessController:
    """``DRE_SHARED_LIMITS_URL`` set: shared controller; else the in-memory one (unchanged)."""
    url = os.environ.get("DRE_SHARED_LIMITS_URL", "").strip()
    local = AccessController(max_total=max_total)
    if not url:
        return local
    policy = os.environ.get("DRE_SHARED_LIMITS_ON_OUTAGE", "fail_closed").strip()
    if policy not in ("fail_closed", "local_fallback"):
        raise ValueError("DRE_SHARED_LIMITS_ON_OUTAGE must be fail_closed or local_fallback")
    return SharedAccessController(
        RespClient(url),
        max_total=max_total,
        lease_ttl_s=int(max_deadline_s) + 30,
        on_outage=policy,
        prefix=os.environ.get("DRE_SHARED_LIMITS_PREFIX", "dre").strip() or "dre",
        fallback=local if policy == "local_fallback" else None,
    )
