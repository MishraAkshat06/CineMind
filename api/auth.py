"""Supabase JWT verification dependency using asymmetric JWKS."""
from dataclasses import dataclass
from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from src import config

ALLOWED_JWT_ALGORITHMS = ("ES256", "RS256")
EXPECTED_AUDIENCE = "authenticated"

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted from a Supabase JWT."""

    id: str
    email: str | None = None
    role: str = "authenticated"
    access_token: str = ""


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url, cache_keys=True)


def verify_supabase_token(
    token: str,
    supabase_url: str | None = None,
    jwks_client: jwt.PyJWKClient | None = None,
) -> AuthenticatedUser:
    """Verify Supabase JWT signature, expiry, issuer, audience, and algorithm."""
    base_url = (supabase_url if supabase_url is not None else config.SUPABASE_URL).rstrip("/")
    if not base_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on the server.",
        )

    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg")
        if not alg or alg not in ALLOWED_JWT_ALGORITHMS:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unsupported authentication token algorithm.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        client = jwks_client or _get_jwks_client(f"{base_url}/auth/v1/.well-known/jwks.json")
        signing_key = client.get_signing_key_from_jwt(token)

        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=list(ALLOWED_JWT_ALGORITHMS),
            audience=EXPECTED_AUDIENCE,
            issuer=f"{base_url}/auth/v1",
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except HTTPException:
        raise
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token missing subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(
        id=subject.strip(),
        email=payload.get("email"),
        role=payload.get("role", "authenticated"),
        access_token=token,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency returning the verified Supabase user from Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_supabase_token(credentials.credentials)
