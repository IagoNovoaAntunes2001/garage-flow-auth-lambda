"""AWS Lambda entrypoint for customer CPF authentication."""

import json
import time
from typing import Any, Dict

from garage_flow_auth.authentication import GENERIC_UNAUTHORIZED, _document_from_event, token_response
from garage_flow_auth.cpf import is_valid_cpf
from garage_flow_auth.runtime import load_runtime_dependencies


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Authenticate a customer, failing closed without echoing input or secrets."""
    del context
    document = _document_from_event(event)
    if not is_valid_cpf(document):
        return _json_response(401, {"error": GENERIC_UNAUTHORIZED})
    try:
        dependencies = load_runtime_dependencies()
        return token_response(
            event,
            dependencies.repository,
            dependencies.jwt_secret,
            dependencies.issuer,
            dependencies.audience,
            dependencies.ttl_seconds,
            int(time.time()),
        )
    except Exception:
        return _json_response(500, {"error": "customer authentication unavailable"})


def _json_response(status_code: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload, separators=(",", ":")),
        "isBase64Encoded": False,
    }
