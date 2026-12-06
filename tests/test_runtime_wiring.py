import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from garage_flow_auth.runtime import load_runtime_dependencies

JWT_SECRET = "0123456789abcdef0123456789abcdef"
DB_SECRET = json.dumps(
    {"username": "readonly", "password": "secret", "host": "db.internal", "port": 5432, "dbname": "garage"}
)


class Secrets:
    def get_secret_value(self, SecretId):
        if SecretId == "jwt-arn":
            return {"SecretString": JWT_SECRET}
        if SecretId == "db-arn":
            return {"SecretString": DB_SECRET}
        raise AssertionError("unexpected secret")


class RuntimeWiringTest(unittest.TestCase):
    def test_loads_secrets_and_builds_readonly_repository_factory(self):
        connections = []

        def connect(**kwargs):
            connections.append(kwargs)
            return object()

        boto3 = SimpleNamespace(client=lambda service: Secrets())
        pg8000 = SimpleNamespace(connect=connect)
        env = {
            "JWT_SECRET_ARN": "jwt-arn", "DATABASE_SECRET_ARN": "db-arn",
            "DATABASE_CA_BUNDLE_PATH": "/var/task/certs/global-bundle.pem", "TOKEN_TTL_SECONDS": "600",
        }

        with patch("garage_flow_auth.runtime.ssl.create_default_context", return_value="verified-tls") as context:
            dependencies = load_runtime_dependencies(env, boto3, pg8000)
        context.assert_called_once_with(cafile="/var/task/certs/global-bundle.pem")

        self.assertEqual(JWT_SECRET, dependencies.jwt_secret)
        self.assertEqual(600, dependencies.ttl_seconds)
        dependencies.repository._connection_factory()
        self.assertEqual(
            [{
                "user": "readonly", "password": "secret", "host": "db.internal",
                "port": 5432, "database": "garage", "ssl_context": "verified-tls",
            }],
            connections,
        )

    def test_missing_required_configuration_fails_closed(self):
        with self.assertRaises(ValueError):
            load_runtime_dependencies({}, SimpleNamespace(), SimpleNamespace())

    def test_ca_bundle_is_required_before_accessing_secrets(self):
        with self.assertRaises(ValueError):
            load_runtime_dependencies(
                {"JWT_SECRET_ARN": "jwt-arn", "DATABASE_SECRET_ARN": "db-arn"},
                SimpleNamespace(), SimpleNamespace(),
            )


if __name__ == "__main__":
    unittest.main()
