"""Skeleton Lambda entrypoint.

The real CPF authentication flow is implemented in later tasks. This handler is
intentionally safe if deployed prematurely: it does not query a database, does
not issue tokens and does not echo user input.
"""

import json
from typing import Any, Dict


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Return an explicit non-functional response until T014-T021 are implemented."""
    del event, context
    return {
        "statusCode": 501,
        "headers": {"content-type": "application/json"},
        "body": json.dumps({"error": "customer authentication is not implemented"}),
    }
