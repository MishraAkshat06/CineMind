"""Tests for Supabase JWT verification, /me endpoints, and legacy endpoint flag."""
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
import base64

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from fastapi.testclient import TestClient
import jwt
import pytest

from api import auth, main
from src import config

TEST_SUPABASE_URL = "https://example-project.supabase.co"
TEST_ISSUER = f"{TEST_SUPABASE_URL}/auth/v1"


@pytest.fixture()
def ec_keys():
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    return private_key, public_key


def _make_token(
    private_key,
    *,
    sub: str = "user-uuid-123",
    aud: str = "authenticated",
    iss: str = TEST_ISSUER,
    exp_offset_seconds: int = 3600,
):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "role": "authenticated",
        "email": "user@example.com",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_offset_seconds)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": "test-kid"})


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def test_valid_token_returns_user(ec_keys):
    private_key, public_key = ec_keys
    token = _make_token(private_key, sub="abc-uuid-999")
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    user = auth.verify_supabase_token(token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert user.id == "abc-uuid-999"
    assert user.email == "user@example.com"


def test_expired_token_rejected(ec_keys):
    private_key, public_key = ec_keys
    token = _make_token(private_key, exp_offset_seconds=-60)
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    with pytest.raises(HTTPException) as exc:
        auth.verify_supabase_token(token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert exc.value.status_code == 401


def test_tampered_token_rejected(ec_keys):
    private_key, public_key = ec_keys
    other_private_key = ec.generate_private_key(ec.SECP256R1())
    token = _make_token(other_private_key)
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    with pytest.raises(HTTPException) as exc:
        auth.verify_supabase_token(token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert exc.value.status_code == 401


def test_wrong_audience_rejected(ec_keys):
    private_key, public_key = ec_keys
    token = _make_token(private_key, aud="wrong-audience")
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    with pytest.raises(HTTPException) as exc:
        auth.verify_supabase_token(token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert exc.value.status_code == 401


def test_wrong_issuer_rejected(ec_keys):
    private_key, public_key = ec_keys
    token = _make_token(private_key, iss="https://evil.supabase.co/auth/v1")
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    with pytest.raises(HTTPException) as exc:
        auth.verify_supabase_token(token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert exc.value.status_code == 401


def test_alg_none_rejected(ec_keys):
    _, public_key = ec_keys
    header = _b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    payload = _b64url(
        json.dumps({"sub": "user-1", "aud": "authenticated", "iss": TEST_ISSUER, "exp": 9999999999}).encode()
    )
    unsigned_token = f"{header}.{payload}."
    fake_jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key))

    with pytest.raises(HTTPException) as exc:
        auth.verify_supabase_token(unsigned_token, supabase_url=TEST_SUPABASE_URL, jwks_client=fake_jwks)
    assert exc.value.status_code == 401


def test_me_endpoint_requires_token_and_accepts_valid(ec_keys, monkeypatch):
    private_key, public_key = ec_keys
    monkeypatch.setattr(config, "SUPABASE_URL", TEST_SUPABASE_URL)
    monkeypatch.setattr(
        auth,
        "_get_jwks_client",
        lambda _url: SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key)),
    )

    client = TestClient(main.app)
    assert client.get("/me").status_code == 401
    assert client.post("/me/chat", json={"session_id": "s1", "message": "hi"}).status_code == 401

    token = _make_token(private_key, sub="real-sub-42")
    res = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["user_id"] == "real-sub-42"


def test_default_config_blocks_legacy_unauthenticated_endpoints(monkeypatch):
    """With default config (ALLOW_LEGACY_UNAUTH_ENDPOINTS=False), all legacy routes reject."""
    monkeypatch.delenv("ALLOW_LEGACY_UNAUTH_ENDPOINTS", raising=False)
    monkeypatch.setattr(
        config,
        "ALLOW_LEGACY_UNAUTH_ENDPOINTS",
        False,
    )
    client = TestClient(main.app)
    assert client.post("/chat", json={"user_id": 1, "session_id": "s1", "message": "hi"}).status_code == 403
    assert client.get("/recommendations/1").status_code == 403
    assert client.get("/search?q=matrix").status_code == 403
    assert client.post("/feedback", json={"user_id": 1, "movie_id": 1, "liked": True}).status_code == 403
    assert client.get("/movies/1").status_code == 403


def test_me_endpoint_works_with_legacy_flag_off(ec_keys, monkeypatch):
    """Authenticated /me routes succeed even when legacy routes are disabled."""
    private_key, public_key = ec_keys
    monkeypatch.setattr(config, "ALLOW_LEGACY_UNAUTH_ENDPOINTS", False)
    monkeypatch.setattr(config, "SUPABASE_URL", TEST_SUPABASE_URL)
    monkeypatch.setattr(
        auth,
        "_get_jwks_client",
        lambda _url: SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=public_key)),
    )

    client = TestClient(main.app)
    token = _make_token(private_key, sub="uuid-with-legacy-off")
    res = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["user_id"] == "uuid-with-legacy-off"
