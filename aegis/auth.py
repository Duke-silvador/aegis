"""JWT auth (optional PyJWT). Roles/clearance claims.
Local HS256 dev-mode fallback ONLY when AEGIS_DEV_AUTH=1.
No secrets committed."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

try:
    import jwt as pyjwt  # PyJWT
    HAS_PYJWT = True
except Exception:
    pyjwt = None
    HAS_PYJWT = False

DEV_SECRET = "aegis-dev-only-not-for-production"


class AuthError(Exception):
    pass


def _b64url_decode(data: str) -> bytes:
    pad = '=' * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def _jwt_decode_hs256(token: str, secret: str) -> dict[str, Any]:
    try:
        header_b64, payload_b64, sig_b64 = token.split('.')
    except ValueError as e:
        raise AuthError("invalid token format") from e
    signing_input = f"{header_b64}.{payload_b64}".encode()
    sig = _b64url_decode(sig_b64)
    expected = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        raise AuthError("invalid signature")
    payload = json.loads(_b64url_decode(payload_b64))
    exp = payload.get("exp")
    if exp is not None and time.time() > float(exp):
        raise AuthError("token expired")
    return payload


def _jwt_encode_hs256(payload: dict[str, Any], secret: str) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    h = _b64url_encode(json.dumps(header, separators=(',', ':')).encode())
    p = _b64url_encode(json.dumps(payload, separators=(',', ':')).encode())
    sig = hmac.new(secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest()
    return f"{h}.{p}.{_b64url_encode(sig)}"


def dev_mode_enabled() -> bool:
    return os.environ.get("AEGIS_DEV_AUTH") == "1"


def get_secret() -> str:
    secret = os.environ.get("AEGIS_JWT_SECRET")
    if secret:
        return secret
    if dev_mode_enabled():
        return DEV_SECRET
    raise AuthError("JWT secret not configured (set AEGIS_JWT_SECRET or AEGIS_DEV_AUTH=1 for local dev only)")


def decode_token(token: str) -> dict[str, Any]:
    secret = get_secret()
    if HAS_PYJWT:
        try:
            return pyjwt.decode(token, secret, algorithms=["HS256"])
        except Exception as e:
            raise AuthError(str(e)) from e
    return _jwt_decode_hs256(token, secret)


def issue_dev_token(sub: str, role: str, clearance: str = "UNCLASSIFIED-SYNTHETIC", expires_in: int = 3600) -> str:
    if not dev_mode_enabled():
        raise AuthError("Dev token issuance requires AEGIS_DEV_AUTH=1")
    payload = {"sub": sub, "role": role, "clearance": clearance, "exp": int(time.time()) + expires_in, "iat": int(time.time())}
    secret = get_secret()
    if HAS_PYJWT:
        return pyjwt.encode(payload, secret, algorithm="HS256")
    return _jwt_encode_hs256(payload, secret)


def require_role(claims: dict[str, Any], allowed_roles: list[str]) -> None:
    role = claims.get("role")
    if role not in allowed_roles:
        raise AuthError("forbidden role")
