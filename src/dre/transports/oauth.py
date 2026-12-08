"""Optional OAuth 2.1 / OIDC resource-server authentication for the HTTP transports (ADR-0027).

DRE validates access tokens issued by **operator-configured** authorization servers. It is not
an identity provider and never runs an OAuth flow. It follows the MCP authorization
specification (2026-07-28):

- Protected Resource Metadata (RFC 9728) is served at ``/.well-known/oauth-protected-resource``,
  and 401 responses carry ``WWW-Authenticate: Bearer resource_metadata=..., scope=...``.
- Audience: tokens must name this server's ``resource`` (RFC 8707); other tokens are rejected
  and never forwarded.
- Status codes: invalid or expired tokens get 401; a valid token without the scope gets 403
  ``insufficient_scope``. stdio does not use this (credentials come from the environment).

Validation:

- ``iss`` must equal a configured issuer exactly. Clients cannot choose issuers, and there is
  no discovery from the token.
- The signature is checked with a key from **that issuer's configured** JWKS. Allowed
  algorithms are asymmetric only (RS/PS/ES/EdDSA), and each key may be used only with
  algorithms of its own key type: no ``none`` and no HMAC, so no key confusion.
- ``exp``, ``iss``, ``aud`` and ``sub`` are required; ``nbf`` and ``iat`` are honoured, within
  the configured clock skew.
- Authorization: the configured scope (``scope`` string or ``scp`` list) is required, because
  authentication alone is not authorization.

JWKS bounds: HTTPS only (``http`` only for loopback when ``allow_insecure_loopback`` is set, for
tests), no redirects, a timeout, a response-size cap, a key-count cap, a TTL, and at most one
refresh per ``min_refresh_s`` for an unknown ``kid`` (key rotation). Tokens never appear in
logs, audit records or error bodies.

Tenant identity comes from the validated token: ``oidc.<issuer alias>.<hash of sub>``, or a name
the operator maps from ``sub`` in ``subjects``. It keys the existing per-client cache and
archive scope, limits and audit. A client-supplied tenant field is never consulted.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import anyio
import yaml

_ALIAS = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
_ASYM: dict[str, frozenset[str]] = {
    "RSA": frozenset({"RS256", "RS384", "RS512", "PS256", "PS384", "PS512"}),
    "EC": frozenset({"ES256", "ES384", "ES512"}),
    "OKP": frozenset({"EdDSA"}),
}
ALLOWED_ALGORITHMS = frozenset().union(*_ASYM.values())
METADATA_PATH = "/.well-known/oauth-protected-resource"


class OAuthConfigError(ValueError):
    pass


@dataclass
class Issuer:
    alias: str
    issuer: str
    jwks_uri: str | None
    jwks_file: str | None
    algorithms: frozenset[str]
    keys: dict[str, Any] = field(default_factory=dict)  # kid -> (kty, PyJWK)
    fetched_at: float = 0.0
    last_refresh: float = -1e9


@dataclass
class OAuthConfig:
    resource: str
    scope: str
    issuers: dict[str, Issuer]  # by exact issuer string
    subjects: dict[tuple[str, str], tuple[str, dict[str, Any]]]  # (alias, sub) -> (id, limits)
    clock_skew_s: int = 60
    jwks_ttl_s: int = 300
    min_refresh_s: int = 30
    timeout_s: float = 5.0
    max_jwks_bytes: int = 65_536
    max_keys: int = 20
    max_token_bytes: int = 8192
    allow_insecure_loopback: bool = False

    @classmethod
    def from_file(cls, path: str | Path) -> OAuthConfig:
        try:
            data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise OAuthConfigError(f"cannot read OAuth config {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise OAuthConfigError("OAuth config must be a mapping")
        known = {"resource", "scope", "issuers", "subjects", "clock_skew_s", "jwks_ttl_s", "min_refresh_s",
                 "timeout_s", "max_jwks_bytes", "max_keys", "allow_insecure_loopback"}  # fmt: skip
        if unknown := set(data) - known:
            raise OAuthConfigError(f"unknown OAuth config keys {sorted(unknown)}")
        resource = str(data.get("resource", ""))
        if urlsplit(resource).scheme not in ("https", "http") or not urlsplit(resource).netloc:
            raise OAuthConfigError("resource must be this server's absolute URL (the token audience)")
        scope = str(data.get("scope", "dre.research"))
        if not scope or " " in scope:
            raise OAuthConfigError("scope must be one non-empty scope token")
        insecure = bool(data.get("allow_insecure_loopback", False))
        issuers: dict[str, Issuer] = {}
        for i, item in enumerate(data.get("issuers") or []):
            if not isinstance(item, dict):
                raise OAuthConfigError(f"issuers[{i}] must be a mapping")
            if unknown := set(item) - {"alias", "issuer", "jwks_uri", "jwks_file", "algorithms"}:
                raise OAuthConfigError(f"issuers[{i}]: unknown keys {sorted(unknown)}")
            alias, iss = str(item.get("alias", "")), str(item.get("issuer", ""))
            if not _ALIAS.match(alias):
                raise OAuthConfigError(f"issuers[{i}]: alias must match {_ALIAS.pattern}")
            if not iss or iss in issuers:
                raise OAuthConfigError(f"issuers[{i}]: missing or duplicate issuer")
            uri, fpath = item.get("jwks_uri"), item.get("jwks_file")
            if (uri is None) == (fpath is None):
                raise OAuthConfigError(f"issuers[{i}]: exactly one of jwks_uri or jwks_file")
            if uri is not None:
                _check_jwks_uri(str(uri), insecure)
            algs = frozenset(item.get("algorithms") or ["RS256", "ES256"])
            if bad := algs - ALLOWED_ALGORITHMS:
                raise OAuthConfigError(
                    f"issuers[{i}]: algorithms not allowed {sorted(bad)} (asymmetric only)"
                )
            issuers[iss] = Issuer(alias, iss, None if uri is None else str(uri),
                                  None if fpath is None else str(fpath), algs)  # fmt: skip
        if not issuers:
            raise OAuthConfigError("at least one trusted issuer is required")
        aliases = [x.alias for x in issuers.values()]
        if len(set(aliases)) != len(aliases):
            raise OAuthConfigError("issuer aliases must be unique")
        subjects: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}
        for i, item in enumerate(data.get("subjects") or []):
            if not isinstance(item, dict) or set(item) - {"issuer_alias", "sub", "id", "limits"}:
                raise OAuthConfigError(f"subjects[{i}]: keys are issuer_alias, sub, id, limits")
            sid = str(item.get("id", ""))
            if not re.match(r"^[a-z0-9][a-z0-9_-]{0,40}$", sid):
                raise OAuthConfigError(f"subjects[{i}]: invalid id")
            subjects[(str(item["issuer_alias"]), str(item["sub"]))] = (sid, dict(item.get("limits") or {}))
        return cls(
            resource=resource.rstrip("/"),
            scope=scope,
            issuers=issuers,
            subjects=subjects,
            clock_skew_s=int(data.get("clock_skew_s", 60)),
            jwks_ttl_s=int(data.get("jwks_ttl_s", 300)),
            min_refresh_s=int(data.get("min_refresh_s", 30)),
            timeout_s=float(data.get("timeout_s", 5.0)),
            max_jwks_bytes=int(data.get("max_jwks_bytes", 65_536)),
            max_keys=int(data.get("max_keys", 20)),
            allow_insecure_loopback=insecure,
        )

    def metadata(self) -> dict[str, Any]:
        """RFC 9728 Protected Resource Metadata."""
        return {
            "resource": self.resource,
            "authorization_servers": sorted(self.issuers),
            "scopes_supported": [self.scope],
            "bearer_methods_supported": ["header"],
        }

    def challenge(self, error: str | None = None) -> bytes:
        parts = [f'resource_metadata="{self.resource}{METADATA_PATH}"', f'scope="{self.scope}"']
        if error:
            parts.insert(0, f'error="{error}"')
        return ("Bearer " + ", ".join(parts)).encode("ascii")


def _check_jwks_uri(uri: str, allow_insecure_loopback: bool) -> None:
    u = urlsplit(uri)
    if u.scheme == "https" and u.hostname:
        return
    if u.scheme == "http" and allow_insecure_loopback and u.hostname:
        try:
            if ipaddress.ip_address(u.hostname).is_loopback:
                return
        except ValueError:
            pass
    raise OAuthConfigError("jwks_uri must be https (http only for loopback with allow_insecure_loopback)")


@dataclass(frozen=True)
class Principal:
    id: str
    alias: str
    limits: dict[str, Any]


class TokenRejected(Exception):
    def __init__(self, reason: str, status: int = 401) -> None:
        super().__init__(reason)
        self.reason = reason
        self.status = status


def looks_like_jwt(token: str) -> bool:
    return token.count(".") == 2 and len(token) > 20


class OAuthVerifier:
    def __init__(self, config: OAuthConfig, *, clock: Any = time.time, http: Any = None) -> None:
        self.config = config
        self._clock = clock
        self._http = http  # injectable fetch(uri, timeout, max_bytes) -> bytes, for tests

    async def verify(self, token: str) -> Principal:
        import jwt

        cfg = self.config
        if len(token) > cfg.max_token_bytes or not looks_like_jwt(token):
            raise TokenRejected("malformed")
        try:
            header = jwt.get_unverified_header(token)
            unverified = jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError:
            raise TokenRejected("malformed") from None
        iss = unverified.get("iss")
        issuer = cfg.issuers.get(iss) if isinstance(iss, str) else None
        if issuer is None:
            raise TokenRejected("untrusted_issuer")
        alg = header.get("alg")
        if not isinstance(alg, str) or alg not in issuer.algorithms:
            raise TokenRejected("algorithm_not_allowed")
        kid = header.get("kid")
        key = await self._key(issuer, kid if isinstance(kid, str) else None)
        kty, jwk = key
        if alg not in _ASYM.get(kty, frozenset()):
            raise TokenRejected("algorithm_key_mismatch")
        try:
            claims = jwt.decode(
                token,
                key=jwk.key,
                algorithms=[alg],
                audience=cfg.resource,
                issuer=issuer.issuer,
                leeway=cfg.clock_skew_s,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.ExpiredSignatureError:
            raise TokenRejected("expired") from None
        except jwt.ImmatureSignatureError:
            raise TokenRejected("not_yet_valid") from None
        except jwt.InvalidAudienceError:
            raise TokenRejected("wrong_audience") from None
        except jwt.PyJWTError:
            raise TokenRejected("invalid") from None
        scopes = claims.get("scope", "")
        granted = set(scopes.split()) if isinstance(scopes, str) else set()
        if isinstance(claims.get("scp"), list):
            granted |= {str(x) for x in claims["scp"]}
        if cfg.scope not in granted:
            raise TokenRejected("insufficient_scope", status=403)
        sub = str(claims["sub"])
        mapped = cfg.subjects.get((issuer.alias, sub))
        if mapped is not None:
            return Principal(f"oidc.{issuer.alias}.{mapped[0]}", issuer.alias, mapped[1])
        digest = hashlib.sha256(f"{issuer.issuer}\n{sub}".encode()).hexdigest()[:16]
        return Principal(f"oidc.{issuer.alias}.{digest}", issuer.alias, {})

    async def _key(self, issuer: Issuer, kid: str | None) -> tuple[str, Any]:
        now = self._clock()
        if not issuer.keys or now - issuer.fetched_at > self.config.jwks_ttl_s:
            await self._refresh(issuer, now)
        if kid is None and len(issuer.keys) == 1:
            return next(iter(issuer.keys.values()))  # type: ignore[no-any-return]
        if kid not in issuer.keys and now - issuer.last_refresh >= self.config.min_refresh_s:
            issuer.last_refresh = now  # key rotation: at most one unknown-kid refetch per interval
            await self._refresh(issuer, now)
        found = issuer.keys.get(kid) if kid is not None else None
        if found is None:
            raise TokenRejected("unknown_key")
        return found  # type: ignore[no-any-return]

    async def _refresh(self, issuer: Issuer, now: float) -> None:
        import jwt

        cfg = self.config
        try:
            if issuer.jwks_file is not None:
                raw = await anyio.Path(issuer.jwks_file).read_bytes()
            else:
                raw = await self._fetch(str(issuer.jwks_uri))
            if len(raw) > cfg.max_jwks_bytes:
                raise ValueError("jwks too large")
            doc = json.loads(raw)
            keys = doc.get("keys") if isinstance(doc, dict) else None
            if not isinstance(keys, list) or len(keys) > cfg.max_keys:
                raise ValueError("jwks must hold 1..max_keys keys")
            parsed: dict[str, Any] = {}
            for k in keys:
                if not isinstance(k, dict) or k.get("kty") not in _ASYM or "d" in k:
                    continue  # symmetric, unknown or private keys are never used
                if k.get("use") not in (None, "sig"):
                    continue
                kid = str(k.get("kid", ""))
                parsed[kid] = (k["kty"], jwt.PyJWK.from_dict(k))
        except (OSError, ValueError, jwt.PyJWTError):
            if issuer.keys:  # keep serving the last good keys until the TTL refetch succeeds
                return
            raise TokenRejected("jwks_unavailable") from None
        issuer.keys = parsed
        issuer.fetched_at = now

    async def _fetch(self, uri: str) -> bytes:
        cfg = self.config
        if self._http is not None:
            return bytes(await self._http(uri, cfg.timeout_s, cfg.max_jwks_bytes))
        import httpx

        async with (
            httpx.AsyncClient(timeout=cfg.timeout_s, follow_redirects=False, trust_env=False) as c,
            c.stream("GET", uri, headers={"accept": "application/json"}) as r,
        ):
            if r.status_code != 200:  # redirects are not followed: a 3xx is a failure
                raise OSError(f"jwks status {r.status_code}")
            buf = bytearray()
            async for chunk in r.aiter_bytes():
                buf += chunk
                if len(buf) > cfg.max_jwks_bytes:
                    raise ValueError("jwks too large")
            return bytes(buf)
