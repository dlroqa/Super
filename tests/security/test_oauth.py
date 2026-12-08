"""Optional OAuth/OIDC resource server (ADR-0027, V05 §22–§24).

Local signing keys only: no identity provider, no network. JWKS rotation is tested with an
injected fetcher; the HTTPS transport bounds are tested through configuration validation.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from dre.transports.access import ClientRegistry, Limits
from dre.transports.oauth import (
    METADATA_PATH,
    OAuthConfig,
    OAuthConfigError,
    OAuthVerifier,
    TokenRejected,
)
from dre.transports.rest import build_rest_app

ISS = "https://idp.example.test/"
RES = "https://dre.example.test"
OBJ = "When was Quillon 4.2 released?"


def _rsa() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _jwk(key: Any, kid: str) -> dict[str, Any]:
    pub = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {**pub, "kid": kid, "use": "sig"}


def _ec_jwk(key: Any, kid: str) -> dict[str, Any]:
    pub = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key()))
    return {**pub, "kid": kid, "use": "sig"}


def _token(key: Any, kid: str, alg: str = "RS256", **claims: Any) -> str:
    now = int(time.time())
    body = {"iss": ISS, "aud": RES, "sub": "user-1", "exp": now + 300, "iat": now, "scope": "dre.research"}
    body.update(claims)
    body = {k: v for k, v in body.items() if v is not None}
    return jwt.encode(body, key, algorithm=alg, headers={"kid": kid})


def _config(tmp: Path, keys: list[dict[str, Any]], **extra: Any) -> Path:
    jwks = tmp / "jwks.json"
    jwks.write_text(json.dumps({"keys": keys}))
    cfg = {
        "resource": RES,
        "scope": "dre.research",
        "issuers": [
            {"alias": "corp", "issuer": ISS, "jwks_file": str(jwks), "algorithms": ["RS256", "ES256"]}
        ],
        **extra,
    }
    p = tmp / "oauth.yaml"
    p.write_text(json.dumps(cfg))
    return p


@pytest.fixture
def key() -> rsa.RSAPrivateKey:
    return _rsa()


@pytest.fixture
def verifier(tmp_path: Path, key: rsa.RSAPrivateKey) -> OAuthVerifier:
    return OAuthVerifier(OAuthConfig.from_file(_config(tmp_path, [_jwk(key, "k1")])))


async def _reason(v: OAuthVerifier, token: str) -> str:
    try:
        await v.verify(token)
    except TokenRejected as exc:
        return exc.reason
    return "accepted"


@pytest.mark.anyio
async def test_valid_token_maps_to_a_hashed_tenant(verifier: OAuthVerifier, key: Any) -> None:
    p = await verifier.verify(_token(key, "k1"))
    assert p.id.startswith("oidc.corp.") and "user-1" not in p.id and len(p.id) == len("oidc.corp.") + 16
    p2 = await verifier.verify(_token(key, "k1", sub="user-2"))
    assert p2.id != p.id


@pytest.mark.anyio
async def test_negative_cases_are_rejected(verifier: OAuthVerifier, key: Any) -> None:
    other = _rsa()
    now = int(time.time())
    cases = {
        "expired": _token(key, "k1", exp=now - 3600, iat=now - 7200),
        "not_yet_valid": _token(key, "k1", nbf=now + 3600),
        "wrong_audience": _token(key, "k1", aud="https://other.example"),
        "invalid": _token(other, "k1"),  # signed by a key the issuer does not publish
        "untrusted_issuer": _token(key, "k1", iss="https://evil.example/"),
        "unknown_key": _token(key, "k9"),
        "insufficient_scope": _token(key, "k1", scope="profile email"),
    }
    for want, tok in cases.items():
        assert await _reason(verifier, tok) == want, want
    # required claims
    assert await _reason(verifier, _token(key, "k1", sub=None)) == "invalid"
    assert await _reason(verifier, _token(key, "k1", exp=None)) == "invalid"


@pytest.mark.anyio
async def test_unsigned_and_key_confusion_tokens_are_rejected(verifier: OAuthVerifier, key: Any) -> None:
    unsigned = jwt.encode({"iss": ISS, "aud": RES, "sub": "x", "exp": int(time.time()) + 60,
                           "scope": "dre.research"}, None, algorithm="none")  # type: ignore[arg-type]  # fmt: skip
    assert await _reason(verifier, unsigned) == "algorithm_not_allowed"
    # HS256 signed with the PUBLIC key as the secret (classic algorithm confusion)
    pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    header = {"alg": "HS256", "kid": "k1", "typ": "JWT"}
    import base64
    import hashlib
    import hmac

    def b64(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

    body = {"iss": ISS, "aud": RES, "sub": "x", "exp": int(time.time()) + 60, "scope": "dre.research"}
    signing = f"{b64(json.dumps(header).encode())}.{b64(json.dumps(body).encode())}"
    sig = hmac.new(pem, signing.encode(), hashlib.sha256).digest()
    assert await _reason(verifier, f"{signing}.{b64(sig)}") == "algorithm_not_allowed"


@pytest.mark.anyio
async def test_algorithm_must_match_the_key_type(tmp_path: Path) -> None:
    rk, ek = _rsa(), ec.generate_private_key(ec.SECP256R1())
    v = OAuthVerifier(OAuthConfig.from_file(_config(tmp_path, [_jwk(rk, "r"), _ec_jwk(ek, "e")])))
    assert (await v.verify(_token(ek, "e", alg="ES256"))).id.startswith("oidc.corp.")
    # ES256 header pointing at the RSA key: rejected before any signature check
    assert await _reason(v, _token(ek, "r", alg="ES256")) == "algorithm_key_mismatch"


@pytest.mark.anyio
async def test_key_rotation_refetches_at_most_once_per_interval(tmp_path: Path) -> None:
    k1, k2 = _rsa(), _rsa()
    served = {"keys": [_jwk(k1, "k1")]}
    fetches: list[str] = []

    async def fetch(uri: str, _timeout: float, max_bytes: int) -> bytes:
        fetches.append(uri)
        raw = json.dumps(served).encode()
        assert len(raw) <= max_bytes
        return raw

    cfg = {"resource": RES, "issuers": [{"alias": "corp", "issuer": ISS, "jwks_uri": "https://idp.example.test/jwks"}],
           "min_refresh_s": 30}  # fmt: skip
    p = tmp_path / "o.yaml"
    p.write_text(json.dumps(cfg))
    clock = [1000.0]
    v = OAuthVerifier(OAuthConfig.from_file(p), clock=lambda: clock[0], http=fetch)
    assert (await v.verify(_token(k1, "k1"))).alias == "corp"
    assert len(fetches) == 1
    served["keys"].append(_jwk(k2, "k2"))  # the issuer rotates
    assert (await v.verify(_token(k2, "k2"))).alias == "corp"  # unknown kid -> one refetch
    assert len(fetches) == 2
    for _ in range(5):  # unknown kids cannot force a refetch storm
        assert await _reason(v, _token(k2, "nope")) == "unknown_key"
    assert len(fetches) == 2
    clock[0] += 31
    assert await _reason(v, _token(k2, "nope")) == "unknown_key"
    assert len(fetches) == 3


@pytest.mark.anyio
async def test_jwks_bounds_and_private_or_symmetric_keys(tmp_path: Path, key: Any) -> None:
    big = {"keys": [_jwk(key, f"k{i}") for i in range(25)]}  # above max_keys 20
    (tmp_path / "jwks.json").write_text(json.dumps(big))
    (tmp_path / "x").mkdir()
    cfg = OAuthConfig.from_file(_config(tmp_path / "x", [_jwk(key, "k1")]))
    cfg.issuers[ISS].jwks_file = str(tmp_path / "jwks.json")
    assert await _reason(OAuthVerifier(cfg), _token(key, "k1")) == "jwks_unavailable"
    priv = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key))  # includes "d"
    oct_key = {"kty": "oct", "k": "c2VjcmV0", "kid": "k1"}
    (tmp_path / "jwks2.json").write_text(json.dumps({"keys": [{**priv, "kid": "k1"}, oct_key]}))
    cfg.issuers[ISS].jwks_file = str(tmp_path / "jwks2.json")
    cfg.issuers[ISS].keys = {}
    assert await _reason(OAuthVerifier(cfg), _token(key, "k1")) == "unknown_key"


def test_configuration_is_validated(tmp_path: Path) -> None:
    def bad(**over: Any) -> None:
        cfg = {"resource": RES, "issuers": [{"alias": "corp", "issuer": ISS, "jwks_uri": "https://idp/jwks"}]}
        cfg.update(over)
        p = tmp_path / "c.yaml"
        p.write_text(json.dumps(cfg))
        with pytest.raises(OAuthConfigError):
            OAuthConfig.from_file(p)

    bad(issuers=[{"alias": "corp", "issuer": ISS, "jwks_uri": "http://10.0.0.5/jwks"}])  # plain http
    bad(
        issuers=[{"alias": "corp", "issuer": ISS, "jwks_uri": "http://127.0.0.1/jwks"}]
    )  # loopback not enabled
    bad(issuers=[{"alias": "corp", "issuer": ISS, "jwks_uri": "https://idp/jwks", "algorithms": ["HS256"]}])
    bad(issuers=[{"alias": "corp", "issuer": ISS, "jwks_uri": "https://idp/jwks", "algorithms": ["none"]}])
    bad(issuers=[])
    bad(resource="not a url")
    bad(scope="two scopes")
    bad(surprise=1)


@pytest.mark.anyio
async def test_rest_endpoint_metadata_challenge_and_tenant_isolation(
    engine: Any, tmp_path: Path, key: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DRE_OAUTH_CONFIG", str(_config(tmp_path, [_jwk(key, "k1")])))
    monkeypatch.delenv("DRE_CLIENTS_FILE", raising=False)
    monkeypatch.delenv("DRE_AUTH_TOKEN", raising=False)
    reg = ClientRegistry.from_env(Limits())
    assert reg.enabled and reg.oauth is not None
    app = build_rest_app(engine, registry=reg)
    body = {"objective": OBJ, "mode": "quick"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8780"
    ) as h:
        meta = await h.get(METADATA_PATH)
        assert meta.status_code == 200
        assert meta.json()["authorization_servers"] == [ISS] and meta.json()["resource"] == RES
        none = await h.post("/api/v1/research", json=body)
        assert none.status_code == 401
        assert f'resource_metadata="{RES}{METADATA_PATH}"' in none.headers["www-authenticate"]
        expired = _token(key, "k1", exp=int(time.time()) - 3600, iat=int(time.time()) - 7200)
        r = await h.post("/api/v1/research", json=body, headers={"authorization": f"Bearer {expired}"})
        assert r.status_code == 401 and expired not in r.text
        r = await h.post("/api/v1/research", json=body,
                         headers={"authorization": f"Bearer {_token(key, 'k1', scope='email')}"})  # fmt: skip
        assert r.status_code == 403 and 'error="insufficient_scope"' in r.headers["www-authenticate"]
        a = await h.post(
            "/api/v1/research", json=body, headers={"authorization": f"Bearer {_token(key, 'k1')}"}
        )
        assert a.status_code == 200
        calls = len(engine.provider.calls)
        # the same subject reuses its own cache; another subject does not see it (tenant scope)
        a2 = await h.post(
            "/api/v1/research", json=body, headers={"authorization": f"Bearer {_token(key, 'k1')}"}
        )
        assert a2.status_code == 200 and len(engine.provider.calls) == calls
        b = await h.post("/api/v1/research", json=body,
                         headers={"authorization": f"Bearer {_token(key, 'k1', sub='user-2')}"})  # fmt: skip
        assert b.status_code == 200 and len(engine.provider.calls) > calls


def test_static_ids_cannot_claim_the_oauth_namespace() -> None:
    from dre.transports.access import Client, ClientsFileError

    with pytest.raises(ClientsFileError):
        ClientRegistry([Client("oidc.corp.abc", "0" * 64, Limits())])


@pytest.mark.anyio
async def test_token_headers_cannot_redirect_the_jwks_destination(tmp_path: Path) -> None:
    """V05-RC §29: the JWKS location is operator configuration only. ``jku``, ``x5u`` and an
    embedded ``jwk`` in an attacker's token are ignored: the only fetch goes to the configured
    URI, and a token signed with the attacker's key is rejected."""
    good, evil = _rsa(), _rsa()
    fetches: list[str] = []

    async def fetch(uri: str, _timeout: float, max_bytes: int) -> bytes:
        fetches.append(uri)
        return json.dumps({"keys": [_jwk(good, "k1")]}).encode()

    cfg = {
        "resource": RES,
        "issuers": [{"alias": "corp", "issuer": ISS, "jwks_uri": "https://idp.example.test/jwks"}],
    }
    p = tmp_path / "o.yaml"
    p.write_text(json.dumps(cfg))
    v = OAuthVerifier(OAuthConfig.from_file(p), http=fetch)
    now = int(time.time())
    body = {"iss": ISS, "aud": RES, "sub": "attacker", "exp": now + 300, "iat": now, "scope": "dre.research"}
    headers = {
        "kid": "evil",
        "jku": "https://attacker.example/jwks.json",
        "x5u": "https://attacker.example/cert.pem",
        "jwk": _jwk(evil, "evil"),
    }
    forged = jwt.encode(body, evil, algorithm="RS256", headers=headers)
    assert await _reason(v, forged) != "accepted"
    headers["kid"] = "k1"  # claims the configured kid, still signed by the attacker
    assert await _reason(v, jwt.encode(body, evil, algorithm="RS256", headers=headers)) != "accepted"
    assert set(fetches) == {"https://idp.example.test/jwks"}
    # a token naming another issuer never causes a fetch anywhere
    other = jwt.encode({**body, "iss": "https://attacker.example"}, evil, algorithm="RS256", headers=headers)
    n = len(fetches)
    assert await _reason(v, other) == "untrusted_issuer" and len(fetches) == n
