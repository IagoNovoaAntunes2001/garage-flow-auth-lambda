"""CPF customer authentication application service."""

import json
import uuid
from typing import Any, Dict, Optional

from garage_flow_auth.cpf import is_valid_cpf
from garage_flow_auth.jwt_tokens import issue_customer_token

GENERIC_UNAUTHORIZED = "invalid or inactive customer credentials"
MAX_BODY_BYTES = 1024


def authenticate_customer_document(document: object, repository: Any) -> Optional[str]:
    """Return the active customer's technical id, or None for every failure case."""
    if not is_valid_cpf(document):
        return None
    customer = repository.find_by_document(document)
    if customer is None or not customer.active or not _is_uuid(customer.customer_id):
        return None
    return customer.customer_id


def token_response(
    event: Dict[str, Any],
    repository: Any,
    jwt_secret: str,
    issuer: str,
    audience: str,
    ttl_seconds: int,
    now: int,
) -> Dict[str, Any]:
    """Authenticate an API Gateway v2 event and produce a JWT response."""
    document = _document_from_event(event)
    customer_id = authenticate_customer_document(document, repository)
    if customer_id is None:
        return _json_response(401, {"error": GENERIC_UNAUTHORIZED})
    token = issue_customer_token(customer_id, jwt_secret, issuer, audience, ttl_seconds, now)
    return _json_response(
        200,
        {
            "accessToken": token,
            "tokenType": "Bearer",
            "expiresIn": ttl_seconds,
        },
    )


def _document_from_event(event: Dict[str, Any]) -> object:
    try:
        body = event.get("body")
        if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_BODY_BYTES:
            return None
        payload = json.loads(body)
        if not isinstance(payload, dict) or set(payload.keys()) != {"document"}:
            return None
        return payload.get("document")
    except Exception:
        return None


def _json_response(status_code: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload, separators=(",", ":")),
        "isBase64Encoded": False,
    }


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
        return True
    except (ValueError, AttributeError, TypeError):
        return False
