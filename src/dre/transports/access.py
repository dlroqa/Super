"""Per-client identity, rate limits, quotas and audit logging for HTTP transports (Phase 6).

Adapter-layer only: the research core never sees credentials, only the cache ``scope``
derived here (INV-004). What this provides, and what it does not:

* **Identity.** Each client is registered with an id and the SHA-256 of its bearer token in a
  clients file (``DRE_CLIENTS_FILE``, YAML or JSON). Plaintext tokens are never stored or
  logged. A presented token is hashed and compared in constant time against *every*
  registered hash. The legacy single ``DRE_AUTH_TOKEN`` maps to one client, ``shared``.
* **Isolation.** Each client gets its own cache scope (``client:<id>``), so private query
  results are never served across clients. Public documents remain shared, as before.
* **Limits.** Per-client token-bucket rate limit, per-client concurrent calls, and a per-client
  daily request quota (UTC day). Limits are **process-local and in memory**: they reset on
  restart and are not shared between replicas.
* **Audit.** One JSON line per security-relevant event on the ``dre.audit`` logger (optionally
  a file, ``DRE_AUDIT_LOG``): authentication failures, denials, and research start/finish with
  client id, transport, request id, status and duration. Objectives are recorded only as a
  keyed HMAC prefix; tokens never. Optional tamper evidence (``DRE_AUDIT_CHAIN=1`` with
  ``DRE_AUDIT_KEY``): each record carries ``seq`` and ``chain``, a keyed HMAC over the previous
  ``chain`` and the record, checked by ``dre audit-verify`` (SECURITY_REVIEW_V04).
  Optional bounded retention (``DRE_AUDIT_MAX_BYTES``, ``DRE_AUDIT_BACKUPS``): DRE rotates the
  file itself and keeps at most that many old files. Each new file starts with an
  ``audit_segment`` record linked to the previous chain value, so a retained set still
  verifies after the oldest files expire (V05 §26).

Optional elsewhere: OAuth/OIDC access tokens (``oauth.py``, ADR-0027) and shared limits across
instances (``shared_limits.py``, ADR-0028). Not provided: a static-token rotation workflow,
role-based authorization (every client may call the one read-only tool), TLS (terminate at a
proxy).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import logging.handlers
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,62}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class ClientsFileError(ValueError):
    pass


@dataclass(frozen=True)
class Limits:
    rate_per_minute: float = 60.0
    burst: int = 10
    max_concurrent: int = 4
    daily_quota: int = 2000


@dataclass(frozen=True)
class Client:
    id: str
    token_sha256: str
    limits: Limits

    @property
    def scope(self) -> str:
        return f"client:{self.id}"


LOCAL = Client("local", "", Limits(rate_per_minute=1e9, burst=10**6, max_concurrent=10**6, daily_quota=10**9))


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class ClientRegistry:
    def __init__(self, clients: list[Client], *, oauth: Any = None, defaults: Limits | None = None) -> None:
        ids = [c.id for c in clients]
        if len(set(ids)) != len(ids):
            raise ClientsFileError("duplicate client id")
        if len({c.token_sha256 for c in clients}) != len(clients):
            raise ClientsFileError("two clients share a token")
        if any(c.id.startswith("oidc.") for c in clients):
            raise ClientsFileError("client ids starting with 'oidc.' are reserved for OAuth tenants")
        self.clients = clients
        self.oauth = oauth  # dre.transports.oauth.OAuthVerifier (ADR-0027) or None
        self.defaults = defaults or Limits()

    @property
    def enabled(self) -> bool:
        return bool(self.clients) or self.oauth is not None

    async def authenticate_async(self, authorization: bytes | str | None) -> Client:
        """Static tokens first, then (if configured) an OAuth access token. Raises
        ``TokenRejected`` (401, or 403 for a missing scope) when neither authenticates."""
        from dre.transports.oauth import TokenRejected, looks_like_jwt

        client = self.authenticate(authorization)
        if client is not None:
            return client
        if isinstance(authorization, bytes):
            authorization = authorization.decode("latin-1")
        if self.oauth is None or not authorization or authorization[:7].casefold() != "bearer ":
            raise TokenRejected("missing_or_unknown_token")
        token = authorization[7:].strip()
        if not looks_like_jwt(token):
            raise TokenRejected("missing_or_unknown_token")
        p = await self.oauth.verify(token)
        allowed = {k: p.limits[k] for k in Limits.__dataclass_fields__ if k in p.limits}
        return Client(p.id, "", Limits(**{**self.defaults.__dict__, **allowed}))

    def authenticate(self, authorization: bytes | str | None) -> Client | None:
        """Return the client whose token matches ``Authorization: Bearer <token>``.

        Every registered hash is compared (no early exit), each in constant time."""
        if isinstance(authorization, bytes):
            authorization = authorization.decode("latin-1")
        # the auth scheme is case-insensitive (RFC 9110 section 11.1)
        if not authorization or authorization[:7].casefold() != "bearer ":
            return None
        presented = token_digest(authorization[7:]).encode()
        found: Client | None = None
        for c in self.clients:
            if hmac.compare_digest(presented, c.token_sha256.encode()):
                found = c
        return found

    @classmethod
    def from_file(cls, path: str | Path, defaults: Limits) -> ClientRegistry:
        p = Path(path)
        try:
            raw = p.read_text(encoding="utf-8")
            data = json.loads(raw) if p.suffix == ".json" else yaml.safe_load(raw)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise ClientsFileError(f"cannot read clients file {p}: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("clients"), list):
            raise ClientsFileError("clients file must contain a 'clients' list")
        out = []
        for i, item in enumerate(data["clients"]):
            if not isinstance(item, dict):
                raise ClientsFileError(f"clients[{i}] must be a mapping")
            if "token" in item:
                raise ClientsFileError(f"clients[{i}]: store token_sha256, never a plaintext token")
            unknown = set(item) - {"id", "token_sha256", *Limits.__dataclass_fields__}
            if unknown:
                raise ClientsFileError(f"clients[{i}]: unknown keys {sorted(unknown)}")
            cid, digest = str(item.get("id", "")), str(item.get("token_sha256", "")).lower()
            if not _ID.match(cid) or cid in ("local", "shared"):
                raise ClientsFileError(f"clients[{i}]: invalid or reserved id {cid!r}")
            if not _HEX64.match(digest):
                raise ClientsFileError(f"clients[{i}]: token_sha256 must be 64 hex characters")
            lim = {k: item[k] for k in Limits.__dataclass_fields__ if k in item}
            try:
                limits = Limits(**{**defaults.__dict__, **lim})
            except TypeError as exc:
                raise ClientsFileError(f"clients[{i}]: {exc}") from exc
            counts = (limits.burst, limits.max_concurrent, limits.daily_quota)
            if limits.rate_per_minute <= 0 or min(counts) < 1:
                raise ClientsFileError(f"clients[{i}]: limits must be positive")
            out.append(Client(cid, digest, limits))
        return cls(out)

    @classmethod
    def from_env(cls, defaults: Limits) -> ClientRegistry:
        """``DRE_CLIENTS_FILE`` wins; else a single ``DRE_AUTH_TOKEN`` client; else none."""
        path = os.environ.get("DRE_CLIENTS_FILE", "").strip()
        if path:
            reg = cls.from_file(path, defaults)
        else:
            tok = os.environ.get("DRE_AUTH_TOKEN", "").strip()
            reg = cls([Client("shared", token_digest(tok), defaults)] if tok else [], defaults=defaults)
        reg.defaults = defaults
        oauth_path = os.environ.get("DRE_OAUTH_CONFIG", "").strip()
        if oauth_path:  # optional OAuth/OIDC resource server (ADR-0027); never required
            from dre.transports.oauth import OAuthConfig, OAuthVerifier

            reg.oauth = OAuthVerifier(OAuthConfig.from_file(oauth_path))
        return reg


@dataclass
class _State:
    tokens: float
    updated: float
    active: int = 0
    day: str = ""
    used_today: int = 0


@dataclass
class Decision:
    ok: bool
    reason: str = ""
    retry_after_s: int = 0
    lease: str = ""  # shared controls (ADR-0028): the lease to release
    shared: bool = False


@dataclass
class AccessController:
    """Process-local per-client limiter. ``acquire`` before a research call, ``release`` after."""

    clock: Any = time.monotonic
    today: Any = field(default=lambda: datetime.now(UTC).strftime("%Y-%m-%d"))
    max_total: int | None = None  # concurrent calls across all clients (admission control)
    _state: dict[str, _State] = field(default_factory=dict)
    _total: int = 0

    def acquire(self, client: Client) -> Decision:
        if self.max_total is not None and self._total >= self.max_total:
            return Decision(False, "server busy", 1)
        lim = client.limits
        now = self.clock()
        st = self._state.setdefault(client.id, _State(tokens=float(lim.burst), updated=now))
        st.tokens = min(float(lim.burst), st.tokens + (now - st.updated) * lim.rate_per_minute / 60.0)
        st.updated = now
        day = self.today()
        if st.day != day:
            st.day, st.used_today = day, 0
        if st.used_today >= lim.daily_quota:
            return Decision(False, "daily quota exhausted", _seconds_to_utc_midnight())
        if st.active >= lim.max_concurrent:
            return Decision(False, "too many concurrent requests", 1)
        if st.tokens < 1.0:
            wait = (1.0 - st.tokens) * 60.0 / lim.rate_per_minute
            return Decision(False, "rate limit exceeded", max(1, int(wait + 0.999)))
        st.tokens -= 1.0
        st.used_today += 1
        st.active += 1
        self._total += 1
        return Decision(True)

    async def acquire_async(self, client: Client) -> Decision:
        return self.acquire(client)

    async def release_async(self, client: Client, decision: Decision) -> None:
        self.release(client)

    async def aclose(self) -> None:
        return None

    def release(self, client: Client) -> None:
        st = self._state.get(client.id)
        if st is not None and st.active > 0:
            st.active -= 1
            self._total = max(0, self._total - 1)


def _seconds_to_utc_midnight() -> int:
    now = datetime.now(UTC)
    return max(1, 86400 - (now.hour * 3600 + now.minute * 60 + now.second))


_audit = logging.getLogger("dre.audit")


@dataclass
class _Retention:
    """Built-in bounded retention (opt-in): DRE rotates the audit file itself, at most
    ``backups`` old files are kept, and each new file starts with an ``audit_segment`` record
    that links it to the previous one (verifiable after old files expire)."""

    handler: logging.handlers.RotatingFileHandler
    max_bytes: int
    backups: int
    segment: int = 0


_RETENTION: _Retention | None = None
MIN_AUDIT_BYTES = 64 * 1024


def _retention_from_env() -> tuple[int, int] | None:
    raw = os.environ.get("DRE_AUDIT_MAX_BYTES", "").strip()
    if not raw:
        return None
    try:
        max_bytes = int(raw)
        backups = int(os.environ.get("DRE_AUDIT_BACKUPS", "5").strip() or 5)
    except ValueError:
        raise ValueError("DRE_AUDIT_MAX_BYTES and DRE_AUDIT_BACKUPS must be integers") from None
    if max_bytes < MIN_AUDIT_BYTES or not 1 <= backups <= 1000:
        raise ValueError(f"DRE_AUDIT_MAX_BYTES must be >= {MIN_AUDIT_BYTES} and DRE_AUDIT_BACKUPS 1..1000")
    return max_bytes, backups


def configure_audit() -> None:
    global _RETENTION
    _configure_chain()
    path = os.environ.get("DRE_AUDIT_LOG", "").strip()
    retention = _retention_from_env()
    if path and not any(isinstance(h, logging.FileHandler) for h in _audit.handlers):
        h: logging.FileHandler
        if retention is not None:
            # DRE rotates (never the handler itself: maxBytes=0), so that the segment record is
            # written under the same lock that orders chained records. Do not also run logrotate.
            h = logging.handlers.RotatingFileHandler(
                path, encoding="utf-8", maxBytes=0, backupCount=retention[1]
            )
            _RETENTION = _Retention(h, *retention)
        else:
            # POSIX: reopen the file when logrotate renames it (REG-023: a plain FileHandler kept
            # writing to the rotated file, so retention could not be enforced without a restart)
            h = (
                logging.handlers.WatchedFileHandler(path, encoding="utf-8")
                if os.name == "posix"
                else logging.FileHandler(path, encoding="utf-8")
            )
        h.setFormatter(logging.Formatter("%(message)s"))
        _audit.addHandler(h)
    _audit.setLevel(logging.INFO)
    if _CHAIN.key is not None and _CHAIN.seq == 0:
        # a new chain per process; the nonce keeps chains of different processes distinct
        audit("audit_chain_start", client="-", transport="-", nonce=secrets.token_hex(8))


def _record(event: str, client: str, transport: str, fields: dict[str, Any]) -> dict[str, Any]:
    return {"ts": datetime.now(UTC).isoformat(timespec="milliseconds"), "event": event,
            "client": client, "transport": transport, **fields}  # fmt: skip


def _write(rec: dict[str, Any]) -> None:
    """Chain (when enabled) and write one record; the caller holds ``_CHAIN.lock``."""
    if _CHAIN.key is not None:
        rec["seq"] = _CHAIN.seq
        rec["chain"] = _chain_mac(_CHAIN.key, _CHAIN.prev, rec)
        _CHAIN.prev, _CHAIN.seq = rec["chain"], _CHAIN.seq + 1
    _audit.info(json.dumps(rec, separators=(",", ":"), default=str))


def _rotate_if_needed(line_bytes: int) -> None:
    """Built-in retention: roll over before a record that would pass ``max_bytes``."""
    r = _RETENTION
    if r is None or r.handler.stream is None:
        return
    r.handler.stream.flush()
    if r.handler.stream.tell() == 0 or r.handler.stream.tell() + line_bytes < r.max_bytes:
        return
    r.handler.doRollover()  # the oldest file beyond ``backups`` is deleted here
    r.segment += 1
    seg: dict[str, Any] = {"segment": r.segment, "max_bytes": r.max_bytes, "backups": r.backups}
    if _CHAIN.key is not None:
        seg["prev_chain"] = _CHAIN.prev  # links this file to the last record of the previous one
    _write(_record("audit_segment", "-", "-", seg))


def audit(event: str, *, client: str, transport: str, **fields: Any) -> None:
    """Write one JSON audit record. Callers pass ids and outcomes, never secrets or objectives."""
    rec = _record(event, client, transport, fields)
    with _CHAIN.lock:  # seq, chain, rotation and write order must agree
        if _RETENTION is not None:
            _rotate_if_needed(len(json.dumps(rec, separators=(",", ":"), default=str)) + 120)
        _write(rec)


# ------------------------------------------------------------------ audit chain (tamper evidence)
CHAIN_GENESIS = "dre-audit-chain/1"


@dataclass
class _ChainState:
    key: bytes | None = None
    prev: str = CHAIN_GENESIS
    seq: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)


_CHAIN = _ChainState()


def chain_key(audit_key: str) -> bytes:
    """The chain key is derived from ``DRE_AUDIT_KEY``, separate from the objective fingerprint."""
    return hmac.new(audit_key.encode(), CHAIN_GENESIS.encode(), hashlib.sha256).digest()


def _chain_mac(key: bytes, prev: str, rec: dict[str, Any]) -> str:
    body = {k: v for k, v in rec.items() if k != "chain"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hmac.new(key, f"{prev}\n{canonical}".encode(), hashlib.sha256).hexdigest()[:32]


def _configure_chain() -> None:
    if os.environ.get("DRE_AUDIT_CHAIN", "").strip().lower() not in ("1", "true", "yes", "on"):
        return
    key = os.environ.get("DRE_AUDIT_KEY", "").strip()
    if len(key) < 16:
        # a random per-process key could never be verified afterwards
        raise ValueError("DRE_AUDIT_CHAIN needs DRE_AUDIT_KEY (at least 16 characters)")
    with _CHAIN.lock:
        if _CHAIN.key is None:
            _CHAIN.key, _CHAIN.prev, _CHAIN.seq = chain_key(key), CHAIN_GENESIS, 0


def verify_audit_chain(lines: list[str], audit_key: str) -> dict[str, Any]:
    """Check chained audit records, in order (rotated files oldest first).

    Detects a modified, inserted, removed or reordered record inside a chain, and records
    without a chain. A set that starts at an ``audit_segment`` record (built-in retention
    expired the older files) verifies from there and reports ``retained_from_seq``; a removed
    middle file or a cut head is still detected. Cannot detect removal of a whole chain's tail,
    of the newest files, or of all files before a segment boundary (indistinguishable from
    retention): anchor the last ``chain`` value elsewhere (for example in a log shipper).
    """
    key = chain_key(audit_key)
    prev, seq, records, chains = CHAIN_GENESIS, -1, 0, 0
    retained_from: int | None = None
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        records += 1
        try:
            rec = json.loads(line)
        except ValueError:
            return {"ok": False, "records": records, "chains": chains, "line": n, "error": "not JSON"}
        if "chain" not in rec or not isinstance(rec.get("seq"), int):
            return {"ok": False, "records": records, "chains": chains, "line": n, "error": "unchained record"}
        if rec.get("event") == "audit_chain_start" and rec["seq"] == 0:
            prev, seq, chains = CHAIN_GENESIS, -1, chains + 1
        elif records == 1 and rec.get("event") == "audit_segment" and isinstance(rec.get("prev_chain"), str):
            # built-in retention expired the older files: the retained set starts at a segment
            # boundary, whose record (chained like any other) names the chain value before it
            prev, seq, chains, retained_from = rec["prev_chain"], rec["seq"] - 1, 1, rec["seq"]
        if rec["seq"] != seq + 1:
            return {"ok": False, "records": records, "chains": chains, "line": n,
                    "error": f"sequence gap: expected {seq + 1}, found {rec['seq']}"}  # fmt: skip
        if not hmac.compare_digest(str(rec["chain"]), _chain_mac(key, prev, rec)):
            return {"ok": False, "records": records, "chains": chains, "line": n, "error": "chain mismatch"}
        prev, seq = rec["chain"], rec["seq"]
    out: dict[str, Any] = {"ok": records > 0, "records": records, "chains": chains, "last_chain": prev}
    if retained_from is not None:
        out["retained_from_seq"] = retained_from  # earlier records expired by retention
    return out


_AUDIT_KEY: bytes | None = None


def _audit_key() -> bytes:
    """``DRE_AUDIT_KEY`` (stable across restarts, for correlation) or a random per-process key."""
    global _AUDIT_KEY
    if _AUDIT_KEY is None:
        configured = os.environ.get("DRE_AUDIT_KEY", "").strip()
        _AUDIT_KEY = configured.encode() if len(configured) >= 16 else secrets.token_bytes(32)
    return _AUDIT_KEY


def objective_fingerprint(objective: str) -> str:
    """Keyed fingerprint: equal objectives correlate, but a reader of the audit log cannot confirm
    a guessed objective by hashing it (an unkeyed SHA-256 prefix allowed that)."""
    return hmac.new(_audit_key(), objective.encode(), hashlib.sha256).hexdigest()[:16]


class _FailureSampler:
    """Bounded per-peer sampling of ``auth_failed`` audit records.

    A peer sending bad tokens could otherwise write one audit line per request. Per peer and
    window, the first ``first`` failures are recorded, then one ``auth_failed_suppressed`` summary
    when the window rolls over. At most ``max_peers`` peers are tracked (oldest evicted)."""

    def __init__(self, *, window_s: float = 60.0, first: int = 5, max_peers: int = 4096, clock: Any = None):
        self.window_s, self.first, self.max_peers = window_s, first, max_peers
        self.clock = clock or time.monotonic
        self._peers: dict[str, list[float]] = {}  # peer -> [window_start, count]

    def record(self, peer: str) -> tuple[bool, int]:
        """Return (write this failure, suppressed count of the previous window to report)."""
        now = self.clock()
        st = self._peers.get(peer)
        suppressed = 0
        if st is None or now - st[0] >= self.window_s:
            if st is not None:
                suppressed = max(0, int(st[1]) - self.first)
                del self._peers[peer]
            elif len(self._peers) >= self.max_peers:
                self._peers.pop(next(iter(self._peers)))
            st = [now, 0.0]
            self._peers[peer] = st
        st[1] += 1
        return st[1] <= self.first, suppressed


class ClientAuthMiddleware:
    """Authenticate every HTTP request against the registry; attach the client to the ASGI scope.

    With an empty registry (loopback, no token configured) requests run as ``local``."""

    def __init__(
        self,
        app: Any,
        registry: ClientRegistry,
        *,
        transport: str,
        exempt_paths: frozenset[str] = frozenset(),
    ) -> None:
        self.app = app
        self.registry = registry
        self.transport = transport
        self.exempt = exempt_paths
        self.failures = _FailureSampler()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope.get("path") in self.exempt:
            await self.app(scope, receive, send)
            return
        if not self.registry.enabled:
            scope["dre.client"] = LOCAL
            await self.app(scope, receive, send)
            return
        from dre.transports.http_security import _send_json
        from dre.transports.oauth import METADATA_PATH, TokenRejected

        oauth = self.registry.oauth
        if oauth is not None and scope.get("path") == METADATA_PATH:  # RFC 9728, unauthenticated
            await _send_json(send, 200, oauth.config.metadata())
            return
        header = next((v for k, v in scope.get("headers", []) if k == b"authorization"), None)
        try:
            client = await self.registry.authenticate_async(header)
        except TokenRejected as exc:
            peer = str((scope.get("client") or ("?", 0))[0])
            write, suppressed = self.failures.record(peer)
            if suppressed:
                audit(
                    "auth_failed_suppressed",
                    client="-",
                    transport=self.transport,
                    peer=peer,
                    count=suppressed,
                )
            if write:  # the reason is a fixed code; the token itself is never recorded
                audit(
                    "auth_failed",
                    client="-",
                    transport=self.transport,
                    path=scope.get("path"),
                    peer=peer,
                    reason=exc.reason,
                )
            if oauth is None:
                challenge = b"Bearer"
            else:
                challenge = oauth.config.challenge("insufficient_scope" if exc.status == 403 else None)
            body = {"error": "insufficient_scope" if exc.status == 403 else "unauthorized"}
            await _send_json(send, exc.status, body, [(b"www-authenticate", challenge)])
            return
        scope["dre.client"] = client
        await self.app(scope, receive, send)
