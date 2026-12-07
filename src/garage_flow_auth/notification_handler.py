"""AWS Lambda entrypoint for the SQS status-notification consumer."""

import json
import time
from typing import Any, Dict, Iterable, List, Optional

from garage_flow_auth.notification_events import parse_status_notification_event, send_email_request
from garage_flow_auth.notification_runtime import load_notification_dependencies
from garage_flow_auth.notification_store import ALREADY_SENT, CLAIMED, IN_PROGRESS


class NotificationClaimInProgress(RuntimeError):
    """Another invocation owns the unexpired idempotency claim."""


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    del context
    dependencies = load_notification_dependencies()
    return process_sqs_event(
        event.get("Records", []),
        dependencies.ses_client,
        dependencies.idempotency_store,
        dependencies.sender,
    )


def process_sqs_event(
    records: Iterable[Dict[str, Any]],
    ses_client: Any,
    idempotency_store: Any,
    sender: str,
    now: Optional[int] = None,
) -> Dict[str, Any]:
    failures: List[Dict[str, str]] = []
    current_time = int(time.time()) if now is None else now
    for record in records:
        message_id = str(record.get("messageId", ""))
        try:
            process_record(record, ses_client, idempotency_store, sender, current_time)
        except Exception as exc:
            _log("notification_processing_failed", message_id=message_id, error_type=exc.__class__.__name__)
            if message_id:
                failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}


def process_record(
    record: Dict[str, Any],
    ses_client: Any,
    idempotency_store: Any,
    sender: str,
    now: int,
) -> None:
    message_id = str(record.get("messageId", ""))
    event = parse_status_notification_event(record.get("body"))
    claim = idempotency_store.claim(event.event_id, now)
    if claim == ALREADY_SENT:
        _log("notification_duplicate_suppressed", message_id=message_id, event_id=event.event_id, status=event.status)
        return
    if claim == IN_PROGRESS:
        raise NotificationClaimInProgress("notification claim is still active")
    if claim != CLAIMED:
        raise RuntimeError("unexpected notification claim result")

    try:
        ses_client.send_email(**send_email_request(event, sender))
    except Exception as exc:
        idempotency_store.mark_failed(event.event_id, now, exc.__class__.__name__)
        raise
    idempotency_store.mark_sent(event.event_id, now)
    _log("notification_email_sent", message_id=message_id, event_id=event.event_id, status=event.status)


def _log(event_type: str, **fields: Any) -> None:
    safe_fields = {key: value for key, value in fields.items() if key not in {"recipient", "body"}}
    print(json.dumps({"event": event_type, **safe_fields}, separators=(",", ":"), sort_keys=True))
