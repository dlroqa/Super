"""REG-034: the shared-limits RESP reader trusted the server (V05 §32 security review).

The reply parser in ``dre.transports.shared_limits`` took bulk lengths, array sizes and nesting
from the server unchecked, and let ``ValueError``/``UnicodeDecodeError`` escape. A misbehaving
backend, a wrong service on the configured port, or a man in the middle of a non-TLS connection
could therefore make DRE buffer an unbounded reply or recurse without limit. It could also
bypass the configured outage policy (``fail_closed`` / ``local_fallback``) with an unexpected
exception. An admission reply of the wrong shape raised ``IndexError``/``TypeError``.

Now every malformed reply closes the connection as ``BackendError("protocol error")``, and the
outage policy decides. These tests use an in-process fake server on 127.0.0.1 (no Valkey) with
crafted and seeded random replies.
"""

from __future__ import annotations

import contextlib
import random
from collections.abc import Awaitable, Callable

import anyio
import pytest
from anyio.abc import SocketStream

from dre.transports.access import AccessController, Client, Limits
from dre.transports.shared_limits import (
    MAX_ARRAY,
    MAX_BULK,
    BackendError,
    RespClient,
    SharedAccessController,
)

Reply = Callable[[], bytes]


async def _serve(reply: Reply, body: Callable[[str], Awaitable[None]]) -> None:
    """Run ``body(url)`` against a server that answers every command with ``reply()``."""

    async def handle(stream: SocketStream) -> None:
        async with stream:
            try:
                while True:
                    data = await stream.receive(65536)
                    if not data:
                        return
                    await stream.send(reply())
            except (anyio.EndOfStream, anyio.BrokenResourceError, anyio.ClosedResourceError, OSError):
                return

    listener = await anyio.create_tcp_listener(local_host="127.0.0.1", local_port=0)
    port = listener.extra(anyio.abc.SocketAttribute.local_port)
    async with anyio.create_task_group() as tg:
        tg.start_soon(listener.serve, handle)
        try:
            await body(f"redis://127.0.0.1:{port}/0")
        finally:
            tg.cancel_scope.cancel()


def _client() -> Client:
    return Client("alpha", "0" * 64, Limits())


CRAFTED: dict[str, bytes] = {
    "bulk_too_large": b"$%d\r\n" % (MAX_BULK + 1),
    "array_too_large": b"*%d\r\n" % (MAX_ARRAY + 1),
    "array_too_deep": b"*1\r\n" * 50 + b":1\r\n",
    "bad_integer": b":12x\r\n",
    "bad_bulk_length": b"$abc\r\n",
    "invalid_utf8": b"$2\r\n\xff\xfe\r\n",
    "unterminated_bulk": b"$2\r\nokXX",
    "unknown_type": b"!oops\r\n",
    "line_without_crlf": b"+" + b"a" * 70_000,
}


@pytest.mark.anyio
@pytest.mark.parametrize("name", sorted(CRAFTED))
async def test_malformed_reply_is_a_backend_error(name: str) -> None:
    async def body(url: str) -> None:
        rc = RespClient(url, timeout_s=2.0)
        with pytest.raises(BackendError):
            await rc.call("PING")
        assert rc._stream is None  # the connection is dropped, not reused mid-reply
        await rc.close()

    await _serve(lambda: CRAFTED[name], body)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "reply",
    [b":1\r\n", b"*1\r\n:1\r\n", b"*3\r\n$1\r\nx\r\n$0\r\n\r\n:0\r\n", b"$-1\r\n", b"*-1\r\n"],
    ids=["integer", "short_array", "non_integer_ok", "nil", "nil_array"],
)
async def test_unexpected_admission_reply_applies_the_outage_policy(reply: bytes) -> None:
    async def body(url: str) -> None:
        closed = SharedAccessController(RespClient(url, timeout_s=2.0), max_total=None, lease_ttl_s=30)
        d = await closed.acquire_async(_client())
        assert not d.ok and d.reason == "limits backend unavailable"
        await closed.aclose()
        local = AccessController(max_total=None)
        fallback = SharedAccessController(
            RespClient(url, timeout_s=2.0),
            max_total=None,
            lease_ttl_s=30,
            on_outage="local_fallback",
            fallback=local,
        )
        d = await fallback.acquire_async(_client())
        assert d.ok and not d.shared  # bounded per-process limits took over
        await fallback.release_async(_client(), d)
        await fallback.aclose()

    await _serve(lambda: reply, body)


@pytest.mark.anyio
async def test_seeded_random_replies_never_escape_as_other_errors() -> None:
    rng = random.Random("resp/replies")
    pieces = [
        b"+",
        b"-",
        b":",
        b"$",
        b"*",
        b"\r\n",
        b"-1",
        b"0",
        b"1",
        b"3",
        b"999999999",
        b"ok",
        b"\xff",
        b"\x00",
    ]

    def reply() -> bytes:
        return b"".join(rng.choice(pieces) for _ in range(rng.randint(1, 12))) + b"\r\n"

    async def body(url: str) -> None:
        rc = RespClient(url, timeout_s=0.3)
        ctl = SharedAccessController(rc, max_total=None, lease_ttl_s=30)
        for _ in range(120):
            with anyio.fail_after(5):
                with contextlib.suppress(BackendError):
                    await rc.call("PING")
                d = await ctl.acquire_async(_client())  # never raises: allowed or the outage policy
                assert d.ok in (True, False)
        await rc.close()

    await _serve(reply, body)
