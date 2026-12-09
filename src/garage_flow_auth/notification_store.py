"""DynamoDB-backed idempotency store for notification events."""

from typing import Any

PROCESSING = "PROCESSING"
FAILED = "FAILED"
SENT = "SENT"
CLAIMED = "claimed"
ALREADY_SENT = "already_sent"
IN_PROGRESS = "in_progress"

# The claim must expire before the SQS visibility timeout (180 seconds). If the
# consumer crashes after claiming but before reporting the result, the retried
# message can therefore claim the event again instead of being acknowledged as a
# false duplicate.
CLAIM_TTL_SECONDS = 120
RECORD_TTL_SECONDS = 7 * 24 * 60 * 60


class DynamoDbNotificationIdempotencyStore:
    """Small protocol-like wrapper around a boto3 DynamoDB Table resource.

    A successful claim means this invocation owns the right to attempt one e-mail
    send. A record already marked SENT is acknowledged without sending again.
    An unexpired PROCESSING claim is treated as retryable by the handler: either
    the original attempt is still running, or the claim will have expired before
    SQS makes the message visible again. As every queue delivery is
    at-least-once, this store reduces duplicates but cannot promise exactly-once
    delivery.
    """

    def __init__(self, table: Any):
        self.table = table

    def claim(self, event_id: str, now: int) -> str:
        try:
            self.table.put_item(
                Item={
                    "event_id": event_id,
                    "status": PROCESSING,
                    "created_at": now,
                    "claim_expires_at": now + CLAIM_TTL_SECONDS,
                    "expires_at": now + RECORD_TTL_SECONDS,
                },
                ConditionExpression=(
                    "attribute_not_exists(event_id) OR #status = :failed "
                    "OR (#status = :processing AND claim_expires_at < :now)"
                ),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":failed": FAILED,
                    ":processing": PROCESSING,
                    ":now": now,
                },
            )
            return CLAIMED
        except Exception as exc:
            if not _is_conditional_check_failed(exc):
                raise

        current = self.table.get_item(Key={"event_id": event_id}).get("Item") or {}
        if current.get("status") == SENT:
            return ALREADY_SENT
        return IN_PROGRESS

    def mark_sent(self, event_id: str, now: int) -> None:
        self.table.update_item(
            Key={"event_id": event_id},
            UpdateExpression="SET #status = :sent, sent_at = :now",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":sent": SENT, ":now": now},
        )

    def mark_failed(self, event_id: str, now: int, error_type: str) -> None:
        self.table.update_item(
            Key={"event_id": event_id},
            UpdateExpression="SET #status = :failed, failed_at = :now, error_type = :error_type",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":failed": FAILED,
                ":now": now,
                ":error_type": error_type[:80],
            },
        )


def _is_conditional_check_failed(exc: Exception) -> bool:
    response = getattr(exc, "response", {})
    return response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"
