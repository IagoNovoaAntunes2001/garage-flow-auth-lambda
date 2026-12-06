import json
import unittest
from unittest.mock import patch

from garage_flow_auth.handler import lambda_handler


class LambdaEntrypointTest(unittest.TestCase):
    def test_invalid_document_fails_before_runtime_dependencies_and_does_not_echo_input(self):
        with patch("garage_flow_auth.handler.load_runtime_dependencies") as load:
            response = lambda_handler({"body": json.dumps({"document": "123"})}, None)

        self.assertEqual(401, response["statusCode"])
        self.assertFalse(load.called)
        self.assertNotIn("123", json.dumps(response))

    def test_runtime_failure_is_generic(self):
        response = lambda_handler({"body": json.dumps({"document": "52998224725"})}, None)

        self.assertEqual(500, response["statusCode"])
        self.assertEqual({"error": "customer authentication unavailable"}, json.loads(response["body"]))
        self.assertNotIn("52998224725", json.dumps(response))


if __name__ == "__main__":
    unittest.main()
