import unittest

from garage_flow_auth.notification_store import ALREADY_SENT, CLAIMED, IN_PROGRESS, DynamoDbNotificationIdempotencyStore


class ConditionalError(Exception):
    pass


class FakeTable:
    def __init__(self, item=None, fail_conditional=False):
        self.item = item
        self.fail_conditional = fail_conditional
        self.put_calls = []

    def put_item(self, **kwargs):
        self.put_calls.append(kwargs)
        if self.fail_conditional:
            exc = ConditionalError("duplicate")
            exc.response = {"Error": {"Code": "ConditionalCheckFailedException"}}
            raise exc

    def get_item(self, Key):
        return {"Item": self.item} if self.item else {}


class NotificationStoreTest(unittest.TestCase):
    def test_successful_conditional_put_claims_event_with_expiring_claim(self):
        table = FakeTable()
        result = DynamoDbNotificationIdempotencyStore(table).claim("event-1", 100)

        self.assertEqual(CLAIMED, result)
        item = table.put_calls[0]["Item"]
        self.assertEqual("event-1", item["event_id"])
        self.assertEqual("PROCESSING", item["status"])
        self.assertEqual(220, item["claim_expires_at"])
        self.assertGreater(item["expires_at"], item["claim_expires_at"])
        self.assertIn("attribute_not_exists(event_id)", table.put_calls[0]["ConditionExpression"])

    def test_conditional_conflict_with_sent_item_is_idempotent_duplicate(self):
        table = FakeTable(item={"status": "SENT"}, fail_conditional=True)
        result = DynamoDbNotificationIdempotencyStore(table).claim("event-1", 100)
        self.assertEqual(ALREADY_SENT, result)

    def test_conditional_conflict_without_sent_item_is_retryable_in_progress(self):
        table = FakeTable(item={"status": "PROCESSING"}, fail_conditional=True)
        result = DynamoDbNotificationIdempotencyStore(table).claim("event-1", 100)
        self.assertEqual(IN_PROGRESS, result)


if __name__ == "__main__":
    unittest.main()
