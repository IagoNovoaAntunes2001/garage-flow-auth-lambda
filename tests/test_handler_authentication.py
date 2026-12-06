import json
import unittest

from garage_flow_auth.authentication import GENERIC_UNAUTHORIZED, token_response
from garage_flow_auth.customers import Customer
from garage_flow_auth.jwt_tokens import verify_customer_token

SECRET = "0123456789abcdef0123456789abcdef"
CUSTOMER_ID = "123e4567-e89b-42d3-a456-426614174000"
ISSUER = "garage-flow-customer"
AUDIENCE = "garage-flow-api"


class Repository:
    def __init__(self, customer):
        self.customer = customer
        self.calls = 0

    def find_by_document(self, document):
        self.calls += 1
        return self.customer


def event(document):
    return {"body": json.dumps({"document": document})}


def authenticate(event_value, repository):
    return token_response(event_value, repository, SECRET, ISSUER, AUDIENCE, 900, 100)


class HandlerAuthenticationTest(unittest.TestCase):
    def test_valid_active_customer_receives_signed_customer_token(self):
        response = authenticate(event("52998224725"), Repository(Customer(CUSTOMER_ID, True)))

        self.assertEqual(200, response["statusCode"])
        body = json.loads(response["body"])
        self.assertEqual("Bearer", body["tokenType"])
        self.assertEqual(900, body["expiresIn"])
        valid, claims = verify_customer_token(body["accessToken"], SECRET, ISSUER, AUDIENCE, 101)
        self.assertTrue(valid)
        self.assertEqual(CUSTOMER_ID, claims["sub"])
        self.assertNotIn("52998224725", json.dumps(response))

    def test_invalid_inexistent_and_inactive_receive_same_generic_response(self):
        cases = [
            ("123", Repository(Customer(CUSTOMER_ID, True))),
            ("52998224725", Repository(None)),
            ("52998224725", Repository(Customer(CUSTOMER_ID, False))),
        ]
        responses = [authenticate(event(document), repository) for document, repository in cases]

        self.assertEqual([401, 401, 401], [response["statusCode"] for response in responses])
        bodies = [json.loads(response["body"]) for response in responses]
        self.assertEqual([{"error": GENERIC_UNAUTHORIZED}] * 3, bodies)
        self.assertEqual(0, cases[0][1].calls)

    def test_malformed_body_and_oversized_body_are_rejected_without_lookup(self):
        repository = Repository(Customer(CUSTOMER_ID, True))
        events = [
            {"body": "not-json"},
            {"body": json.dumps({"document": "5" * 2000})},
            {"body": json.dumps({"document": "52998224725", "extra": True})},
        ]
        for test_event in events:
            response = authenticate(test_event, repository)
            self.assertEqual(401, response["statusCode"])
        self.assertEqual(0, repository.calls)


if __name__ == "__main__":
    unittest.main()
