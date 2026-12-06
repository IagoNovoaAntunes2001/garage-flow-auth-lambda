import unittest
from unittest.mock import patch

from garage_flow_auth.authorizer import authorize, lambda_handler
from garage_flow_auth.jwt_tokens import issue_customer_token

ADMIN_SECRET = "a" * 32
CUSTOMER_SECRET = "b" * 32
ENV = {
    "JWT_ADMIN_SECRET_ARN": "admin-secret",
    "JWT_CUSTOMER_SECRET_ARN": "customer-secret",
    "JWT_ADMIN_ISSUER": "garage-flow",
    "JWT_CUSTOMER_ISSUER": "garage-flow-customer",
    "JWT_CUSTOMER_AUDIENCE": "garage-flow-api",
}


class FakeSecrets:
    def __init__(self):
        self.calls = []

    def get_secret_value(self, SecretId):
        self.calls.append(SecretId)
        return {"SecretString": ADMIN_SECRET if SecretId == "admin-secret" else CUSTOMER_SECRET}


def event(route, token):
    return {"routeKey": route, "headers": {"Authorization": "Bearer " + token}}


class AuthorizerTest(unittest.TestCase):
    def test_customer_only_on_customer_routes(self):
        import base64
        import hashlib
        import hmac
        import json

        def encode(value):
            return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

        header = encode({"alg": "HS256"})
        claims = encode({"iss": "garage-flow", "sub": "admin", "exp": 200, "roles": ["ADMIN"]})
        signature = hmac.new(ADMIN_SECRET.encode(), f"{header}.{claims}".encode(), hashlib.sha256).digest()
        admin = f"{header}.{claims}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}"
        customer = issue_customer_token(
            "d6508a11-cbcf-42ee-9721-18dc74db6e15", CUSTOMER_SECRET, now=100
        )
        secrets = FakeSecrets()
        routes = (
            "GET /api/v1/customer/service-orders",
            "GET /api/v1/customer/service-orders/{serviceOrderId}",
        )
        for route in routes:
            self.assertTrue(authorize(event(route, customer), secrets, ENV, 101))
            self.assertFalse(authorize(event(route, admin), secrets, ENV, 101))
        self.assertTrue(authorize(event("ANY /api/v1/admin/{proxy+}", admin), secrets, ENV, 101))
        self.assertFalse(authorize(event("ANY /api/v1/admin/{proxy+}", customer), secrets, ENV, 101))
        self.assertFalse(authorize(event(routes[0], customer), secrets, ENV, 1000))
        self.assertEqual(secrets.calls[:2], ["customer-secret", "customer-secret"])

        before = len(secrets.calls)
        for route in ("$default", "GET /api/v1/tracking/service-orders/{id}", ""):
            self.assertFalse(authorize(event(route, customer), secrets, ENV, 101))
        self.assertEqual(before, len(secrets.calls))

    def test_handler_fails_closed_when_secrets_unavailable(self):
        with patch("garage_flow_auth.authorizer.importlib.import_module", side_effect=RuntimeError("down")):
            self.assertEqual(
                lambda_handler({"routeKey": "GET /api/v1/customer/service-orders"}, None),
                {"isAuthorized": False},
            )


if __name__ == "__main__":
    unittest.main()
