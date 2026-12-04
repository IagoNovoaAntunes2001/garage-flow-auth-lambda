import json
import unittest

from garage_flow_auth.handler import lambda_handler


class HandlerSkeletonTest(unittest.TestCase):
    def test_skeleton_is_explicitly_not_implemented_and_does_not_echo_document(self):
        response = lambda_handler({"body": json.dumps({"document": "12345678901"})}, None)

        self.assertEqual(501, response["statusCode"])
        body = json.loads(response["body"])
        self.assertIn("not implemented", body["error"])
        self.assertNotIn("12345678901", json.dumps(response))


if __name__ == "__main__":
    unittest.main()
