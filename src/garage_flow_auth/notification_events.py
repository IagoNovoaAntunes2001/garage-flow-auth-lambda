"""Payload contract and email rendering for status notification events."""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Tuple
from uuid import UUID

ALLOWED_STATUSES = {
    "RECEIVED",
    "IN_DIAGNOSIS",
    "AWAITING_APPROVAL",
    "IN_EXECUTION",
    "FINISHED",
    "DELIVERED",
}

_EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}$")
_INSTANT_PATTERN = re.compile(
    r"^(?P<base>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})"
    r"(?:\.(?P<fraction>\d{1,9}))?(?P<tz>Z|[+-]\d{2}:\d{2})$"
)


class NotificationPayloadError(ValueError):
    """The event payload is invalid and cannot be rendered safely."""


@dataclass(frozen=True)
class StatusNotificationEvent:
    event_id: str
    order_id: str
    status: str
    occurred_at: str
    recipient: str


def parse_status_notification_event(raw_body: Any) -> StatusNotificationEvent:
    if not isinstance(raw_body, str):
        raise NotificationPayloadError("sqs record body must be a string")
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise NotificationPayloadError("sqs record body must be valid json") from exc
    if not isinstance(payload, dict):
        raise NotificationPayloadError("event payload must be a json object")
    if payload.get("version") != 1:
        raise NotificationPayloadError("event version must be 1")

    event_id = _uuid_field(payload, "eventId")
    order_id = _uuid_field(payload, "orderId")
    status = _string_field(payload, "status")
    occurred_at = _string_field(payload, "occurredAt")
    recipient = _string_field(payload, "recipient")

    if status not in ALLOWED_STATUSES:
        raise NotificationPayloadError("unsupported service order status")
    _parse_instant(occurred_at)
    if len(recipient) > 254 or not _EMAIL_PATTERN.fullmatch(recipient):
        raise NotificationPayloadError("recipient must be a valid email address")

    return StatusNotificationEvent(
        event_id=event_id,
        order_id=order_id,
        status=status,
        occurred_at=occurred_at,
        recipient=recipient,
    )


def render_status_email(event: StatusNotificationEvent) -> Tuple[str, str]:
    subject = "Atualização da ordem de serviço"
    body = f"Ordem de serviço {event.order_id}: situação atual {event.status}."
    return subject, body


def send_email_request(event: StatusNotificationEvent, sender: str) -> Dict[str, Any]:
    subject, body = render_status_email(event)
    return {
        "FromEmailAddress": sender,
        "Destination": {"ToAddresses": [event.recipient]},
        "Content": {
            "Simple": {
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
            }
        },
    }


def _string_field(payload: Dict[str, Any], name: str) -> str:
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip():
        raise NotificationPayloadError(f"missing required field: {name}")
    return value.strip()


def _uuid_field(payload: Dict[str, Any], name: str) -> str:
    value = _string_field(payload, name)
    try:
        return str(UUID(value))
    except (ValueError, AttributeError) as exc:
        raise NotificationPayloadError(f"field {name} must be a uuid") from exc


def _parse_instant(value: str) -> None:
    match = _INSTANT_PATTERN.fullmatch(value)
    if not match:
        raise NotificationPayloadError("occurredAt must be an ISO-8601 timestamp")
    fraction = match.group("fraction") or ""
    if len(fraction) > 6:
        fraction = fraction[:6]
    fraction_part = f".{fraction}" if fraction else ""
    timezone = "+00:00" if match.group("tz") == "Z" else match.group("tz")
    try:
        datetime.fromisoformat(f"{match.group('base')}{fraction_part}{timezone}")
    except ValueError as exc:
        raise NotificationPayloadError("occurredAt must be an ISO-8601 timestamp") from exc
