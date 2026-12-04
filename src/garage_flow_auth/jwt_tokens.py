"""Minimal HS256 JWT issuer/verifier for CUSTOMER tokens.

Implemented with the Python standard library so the core behavior can be tested
locally without external services. Secrets must be provided by the deployment
wiring and are never logged or included in claims.
"""

import base64
import hashlib
import hmac
import json
import uuid
from typing import Any, Dict, Tuple

DEFAULT_ISSUER = "garage-flow-customer"
DEFAULT_AUDIENCE = "garage-flow-api"
DEFAULT_TTL_SECONDS = 900
MIN_SECRET_BYTES = 32
MAX_TOKEN_BYTES = 8192


def issue_customer_token(
    subject: str,
    secret: str,
    issuer: str = DEFAULT_ISSUER,
    audience: str = DEFAULT_AUDIENCE,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    now: int = 0,
) -> str:
    """Issue a short-lived CUSTOMER JWT with a technical UUID subject and no CPF."""
    _validate_uuid_subject(subject)
    _validate_secret(secret)
    if not issuer or not audience:
        raise ValueError("issuer and audience are required")
    if ttl_seconds < 60 or ttl_seconds > 3600:
        raise ValueError("customer token ttl must be between 60 and 3600 seconds")

    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "roles": ["CUSTOMER"],
        "iat": now,
        "nbf": now,
        "exp": now + ttl_seconds,
    }
    signing_input = _encode_json(header) + "." + _encode_json(claims)
    signature = hmac.new(secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return signing_input + "." + _encode_bytes(signature)


def verify_customer_token(token: str, secret: str, issuer: str, audience: str, now: int) -> Tuple[bool, Dict[str, Any]]:
    """Verify a CUSTOMER token and return (valid, claims). Claims are empty when invalid."""
    try:
        _validate_secret(secret)
        if not isinstance(token, str) or len(token.encode("utf-8")) > MAX_TOKEN_BYTES:
            return False, {}
        parts = token.split(".")
        if len(parts) != 3:
            return False, {}
        header = json.loads(_decode_part(parts[0]))
        claims = json.loads(_decode_part(parts[1]))
        if not isinstance(header, dict) or not isinstance(claims, dict) or header.get("alg") != "HS256":
            return False, {}
        signing_input = (parts[0] + "." + parts[1]).encode("ascii")
        expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _decode_bytes(parts[2])):
            return False, {}
        valid = (
            claims.get("iss") == issuer
            and claims.get("aud") == audience
            and isinstance(claims.get("sub"), str)
            and _is_uuid(claims["sub"])
            and claims.get("roles") == ["CUSTOMER"]
            and type(claims.get("exp")) is int
            and claims["exp"] > now
            and type(claims.get("nbf")) is int
            and claims["nbf"] <= now
            and type(claims.get("iat")) is int
            and claims["iat"] <= now
        )
        return (valid, claims if valid else {})
    except Exception:
        return False, {}


def _encode_json(value: Dict[str, Any]) -> str:
    return _encode_bytes(json.dumps(value, separators=(",", ":")).encode("utf-8"))


def _encode_bytes(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_part(value: str) -> bytes:
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


def _decode_bytes(value: str) -> bytes:
    return _decode_part(value)


def _validate_secret(secret: str) -> None:
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < MIN_SECRET_BYTES:
        raise ValueError("customer JWT secret must contain at least 32 bytes")


def _validate_uuid_subject(subject: str) -> None:
    if not _is_uuid(subject):
        raise ValueError("customer token subject must be a UUID")


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
        return True
    except (ValueError, AttributeError, TypeError):
        return False
