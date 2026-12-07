"""Runtime wiring for the status notification consumer Lambda."""

import importlib
import os
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from garage_flow_auth.notification_store import DynamoDbNotificationIdempotencyStore


@dataclass(frozen=True)
class NotificationRuntimeDependencies:
    ses_client: Any
    idempotency_store: DynamoDbNotificationIdempotencyStore
    sender: str


def load_notification_dependencies(
    environ: Optional[Mapping[str, str]] = None,
    boto3_module: Optional[Any] = None,
) -> NotificationRuntimeDependencies:
    env = environ if environ is not None else os.environ
    sender = _required(env, "NOTIFICATION_SENDER_EMAIL")
    table_name = _required(env, "NOTIFICATION_IDEMPOTENCY_TABLE")

    boto3 = boto3_module if boto3_module is not None else importlib.import_module("boto3")
    ses_client = boto3.client("sesv2")
    table = boto3.resource("dynamodb").Table(table_name)
    return NotificationRuntimeDependencies(
        ses_client=ses_client,
        idempotency_store=DynamoDbNotificationIdempotencyStore(table),
        sender=sender,
    )


def _required(values: Mapping[str, str], key: str) -> str:
    value = values.get(key)
    if value in (None, ""):
        raise ValueError(f"missing required configuration: {key}")
    return value
