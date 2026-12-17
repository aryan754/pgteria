"""
PGteria JWT Authentication & Token Security Helpers (HS256, RFC 7519)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from typing import Any, Dict, Optional

from app.core.config import get_settings


class TokenError(Exception):
    """Raised when a JWT token is malformed, expired, or invalid."""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_jwt_token(
    subject: str,
    organization_id: str,
    role: str,
    token_type: str = "access",
    expires_seconds: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a signed HS256 JWT token and return token string alongside metadata."""
    settings = get_settings()
    now = int(time.time())
    if expires_seconds is None:
        if token_type == "refresh":
            expires_seconds = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 86400
        else:
            expires_seconds = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60

    jti = str(uuid.uuid4())
    exp = now + expires_seconds
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": subject,
        "org_id": organization_id,
        "role": role,
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": exp,
    }

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"
    return {"token": token, "jti": jti, "exp": exp}


def decode_jwt_token(token: str, expected_type: Optional[str] = None) -> Dict[str, Any]:
    """Verify HS256 signature and expiration of a JWT token."""
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("Malformed JWT token.")

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise TokenError("Invalid token signature encoding.") from exc

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise TokenError("Invalid token signature.")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise TokenError("Invalid token payload.") from exc

    now = int(time.time())
    if payload.get("exp", 0) < now:
        raise TokenError("Token has expired.")

    if expected_type and payload.get("type") != expected_type:
        raise TokenError(f"Expected '{expected_type}' token.")

    return payload
