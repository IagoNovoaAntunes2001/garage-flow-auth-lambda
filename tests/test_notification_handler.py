import json
import unittest

from garage_flow_auth.notification_handler import process_sqs_event
from garage_flow_auth.notification_store import ALREADY_SENT, CLAIMED, IN_PROGRESS

EVENT_ID = "11111111-1111-4111-8111-111111111111"
ORDER_ID = "22222222-2222-4222-8222-222222222222"


def payload():
    return json.dumps({
        "version": 1,
        "eventId": EVENT_ID,
        "orderId": ORDER_ID,
        "status": "IN_DIAGNOSIS",
        "occurredAt": "2026-12-06T18:00:00Z",
        "recipient": "customer@example.com",
    })


def record(body=None, message_id="message-1"):
    return {"messageId": message_id, "body": payload() if body is None else body}


class MemoryStore:
    def __init__(self):
        self.items = {}

    def claim(self, event_id, now):
        status = self.items.get(event_id, {}).get("status")
        if status == "SENT":
            return ALREADY_SENT
        if status == "PROCESSING":
            return IN_PROGRESS
        self.items[event_id] = {"status": "PROCESSING"}
        return CLAIMED

    def mark_sent(self, event_id, now):
        self.items[event_id]["status"] = "SENT"
        self.items[event_id]["sent_at"] = now

    def mark_failed(self, event_id, now, error_type):
        self.items[event_id]["status"] = "FAILED"
        self.items[event_id]["error_type"] = error_type


class SesClient:
    def __init__(self, failures_before_success=0):
        self.calls = []
        self.failures_before_success = failures_before_success

    def send_email(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) <= self.failures_before_success:
            raise RuntimeError("ses unavailable")
        return {"MessageId": "ses-message"}


class NotificationHandlerTest(unittest.TestCase):
    def test_valid_payload_sends_email_and_returns_no_batch_failures(self):
        store = MemoryStore()
        ses = SesClient()

        response = process_sqs_event([record()], ses, store, "sender@example.com", now=100)

        self.assertEqual({"batchItemFailures": []}, response)
        self.assertEqual(1, len(ses.calls))
        call = ses.calls[0]
        self.assertEqual("sender@example.com", call["FromEmailAddress"])
        self.assertEqual(["customer@example.com"], call["Destination"]["ToAddresses"])
        content = call["Content"]["Simple"]
        self.assertEqual("Atualização da ordem de serviço", content["Subject"]["Data"])
        self.assertIn(ORDER_ID, content["Body"]["Text"]["Data"])
        self.assertEqual("SENT", store.items[EVENT_ID]["status"])

    def test_malformed_payload_is_returned_as_batch_item_failure_without_sending(self):
        store = MemoryStore()
        ses = SesClient()

        response = process_sqs_event([record(body="{")], ses, store, "sender@example.com", now=100)

        self.assertEqual({"batchItemFailures": [{"itemIdentifier": "message-1"}]}, response)
        self.assertEqual([], ses.calls)
        self.assertEqual({}, store.items)

    def test_duplicate_already_sent_is_acknowledged_without_second_email(self):
        store = MemoryStore()
        ses = SesClient()
        first = process_sqs_event([record()], ses, store, "sender@example.com", now=100)
        second = process_sqs_event([record(message_id="message-2")], ses, store, "sender@example.com", now=101)

        self.assertEqual({"batchItemFailures": []}, first)
        self.assertEqual({"batchItemFailures": []}, second)
        self.assertEqual(1, len(ses.calls))

    def test_ses_failure_is_retryable_and_later_reprocessing_succeeds(self):
        store = MemoryStore()
        ses = SesClient(failures_before_success=1)

        first = process_sqs_event([record()], ses, store, "sender@example.com", now=100)
        self.assertEqual({"batchItemFailures": [{"itemIdentifier": "message-1"}]}, first)
        self.assertEqual("FAILED", store.items[EVENT_ID]["status"])

        second = process_sqs_event([record(message_id="message-2")], ses, store, "sender@example.com", now=200)
        self.assertEqual({"batchItemFailures": []}, second)
        self.assertEqual(2, len(ses.calls))
        self.assertEqual("SENT", store.items[EVENT_ID]["status"])

    def test_active_claim_is_retryable_not_acknowledged(self):
        store = MemoryStore()
        store.items[EVENT_ID] = {"status": "PROCESSING"}
        ses = SesClient()

        response = process_sqs_event([record()], ses, store, "sender@example.com", now=100)

        self.assertEqual({"batchItemFailures": [{"itemIdentifier": "message-1"}]}, response)
        self.assertEqual([], ses.calls)


if __name__ == "__main__":
    unittest.main()
