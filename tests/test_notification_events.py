import json
import unittest

from garage_flow_auth.notification_events import (
    NotificationPayloadError,
    parse_status_notification_event,
    render_status_email,
)

EVENT_ID = "11111111-1111-4111-8111-111111111111"
ORDER_ID = "22222222-2222-4222-8222-222222222222"


def payload(**overrides):
    event = {
        "version": 1,
        "eventId": EVENT_ID,
        "orderId": ORDER_ID,
        "status": "IN_DIAGNOSIS",
        "occurredAt": "2026-12-06T18:00:00Z",
        "recipient": "customer@example.com",
    }
    event.update(overrides)
    return json.dumps(event)


class NotificationEventsTest(unittest.TestCase):
    def test_valid_payload_is_parsed_and_rendered_without_extra_personal_data(self):
        event = parse_status_notification_event(payload())

        self.assertEqual(EVENT_ID, event.event_id)
        self.assertEqual(ORDER_ID, event.order_id)
        subject, body = render_status_email(event)
        self.assertEqual("Atualização da ordem de serviço", subject)
        self.assertIn(ORDER_ID, body)
        self.assertIn("IN_DIAGNOSIS", body)
        self.assertNotIn("customer@example.com", body)

    def test_malformed_json_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event("not-json")

    def test_missing_required_field_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event(payload(recipient=""))

    def test_invalid_uuid_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event(payload(eventId="not-a-uuid"))

    def test_nanosecond_iso8601_instant_is_accepted(self):
        event = parse_status_notification_event(payload(occurredAt="2026-12-06T18:00:00.123456789Z"))
        self.assertEqual("2026-12-06T18:00:00.123456789Z", event.occurred_at)

    def test_invalid_instant_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event(payload(occurredAt="not-a-date"))

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event(payload(status="UNKNOWN"))

    def test_invalid_recipient_is_rejected(self):
        with self.assertRaises(NotificationPayloadError):
            parse_status_notification_event(payload(recipient="not-an-email"))


if __name__ == "__main__":
    unittest.main()
