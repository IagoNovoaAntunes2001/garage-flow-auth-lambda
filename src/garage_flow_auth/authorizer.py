"""Route-scoped HTTP API Lambda authorizer for ADMIN and CUSTOMER tokens."""

import base64
import hashlib
import hmac
import importlib
import json
import os
import time
from typing import Any, Mapping

from garage_flow_auth.jwt_tokens import verify_customer_token

ADMIN_ROUTES = {"ANY /api/v1/admin", "ANY /api/v1/admin/{proxy+}"}
CUSTOMER_ROUTES = {
    "GET /api/v1/customer/service-orders",
    "GET /api/v1/customer/service-orders/{serviceOrderId}",
}


def _verify_admin(token: str, secret: str, issuer: str, now: int) -> bool:
    try:
        if len(token) > 8192 or len(secret.encode("utf-8")) < 32:
            return False
        parts = token.split(".")
        if len(parts) != 3:
            return False
        header = json.loads(_decode(parts[0]))
        claims = json.loads(_decode(parts[1]))
        if not isinstance(header, dict) or header.get("alg") != "HS256" or not isinstance(claims, dict):
            return False
        signature = hmac.new(
            secret.encode("utf-8"), f"{parts[0]}.{parts[1]}".encode("ascii"), hashlib.sha256
        ).digest()
        return (
            hmac.compare_digest(signature, _decode(parts[2]))
            and claims.get("iss") == issuer
            and isinstance(claims.get("sub"), str) and bool(claims["sub"])
            and isinstance(claims.get("roles"), list) and "ADMIN" in claims["roles"]
            and type(claims.get("exp")) is int and claims["exp"] > now
            and type(claims.get("nbf", 0)) is int and claims.get("nbf", 0) <= now
        )
    except (ValueError, TypeError, UnicodeError, KeyError):
        return False


def _decode(part: str) -> bytes:
    return base64.b64decode(part + "=" * (-len(part) % 4), altchars=b"-_", validate=True)


def authorize(
    event: Mapping[str, Any],
    secrets: Any,
    environ: Mapping[str, str],
    now: int,
) -> bool:
    route = event.get("routeKey")
    if route not in ADMIN_ROUTES and route not in CUSTOMER_ROUTES:
        return False
    headers = event.get("headers") or {}
    if not isinstance(headers, dict):
        return False
    authorization = next(
        (value for key, value in headers.items() if isinstance(key, str) and key.lower() == "authorization"), ""
    )
    if not isinstance(authorization, str):
        return False
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    if route in ADMIN_ROUTES:
        secret = secrets.get_secret_value(SecretId=environ["JWT_ADMIN_SECRET_ARN"])["SecretString"]
        return _verify_admin(parts[1], secret, environ["JWT_ADMIN_ISSUER"], now)

    secret = secrets.get_secret_value(SecretId=environ["JWT_CUSTOMER_SECRET_ARN"])["SecretString"]
    valid, _ = verify_customer_token(
        parts[1], secret, environ["JWT_CUSTOMER_ISSUER"], environ["JWT_CUSTOMER_AUDIENCE"], now
    )
    return valid


def lambda_handler(event: Mapping[str, Any], context: Any) -> dict[str, bool]:
    del context
    try:
        boto3 = importlib.import_module("boto3")
        return {"isAuthorized": authorize(event, boto3.client("secretsmanager"), os.environ, int(time.time()))}
    except Exception:
        return {"isAuthorized": False}
