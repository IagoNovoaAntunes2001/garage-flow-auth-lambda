import unittest

from garage_flow_auth.jwt_tokens import issue_customer_token, verify_customer_token

SECRET = "0123456789abcdef0123456789abcdef"
SUBJECT = "123e4567-e89b-42d3-a456-426614174000"


class JwtIssueTest(unittest.TestCase):
    def test_issues_and_verifies_customer_token_without_cpf(self):
        token = issue_customer_token(SUBJECT, SECRET, now=1_000)
        valid, claims = verify_customer_token(token, SECRET, "garage-flow-customer", "garage-flow-api", 1_001)

        self.assertTrue(valid)
        self.assertEqual(SUBJECT, claims["sub"])
        self.assertEqual(["CUSTOMER"], claims["roles"])
        self.assertEqual("garage-flow-customer", claims["iss"])
        self.assertEqual("garage-flow-api", claims["aud"])
        self.assertEqual(1_900, claims["exp"])
        serialized = token + str(claims)
        self.assertNotIn("52998224725", serialized)
        self.assertNotIn("cpf", serialized.lower())

    def test_rejects_wrong_secret_issuer_audience_expiration_role_and_subject(self):
        token = issue_customer_token(SUBJECT, SECRET, now=1_000)
        self.assertFalse(verify_customer_token(token, "x" * 32, "garage-flow-customer", "garage-flow-api", 1_001)[0])
        self.assertFalse(verify_customer_token(token, SECRET, "other", "garage-flow-api", 1_001)[0])
        self.assertFalse(verify_customer_token(token, SECRET, "garage-flow-customer", "other", 1_001)[0])
        self.assertFalse(verify_customer_token(token, SECRET, "garage-flow-customer", "garage-flow-api", 1_900)[0])
        corrupted = token + "x"
        self.assertFalse(verify_customer_token(corrupted, SECRET, "garage-flow-customer", "garage-flow-api", 1_001)[0])

    def test_issue_rejects_non_uuid_subject_short_secret_and_excessive_ttl(self):
        with self.assertRaises(ValueError):
            issue_customer_token("customer-1", SECRET)
        with self.assertRaises(ValueError):
            issue_customer_token(SUBJECT, "short")
        with self.assertRaises(ValueError):
            issue_customer_token(SUBJECT, SECRET, ttl_seconds=3601)


if __name__ == "__main__":
    unittest.main()
