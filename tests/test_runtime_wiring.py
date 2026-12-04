import json
import unittest
from types import SimpleNamespace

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
        env = {"JWT_SECRET_ARN": "jwt-arn", "DATABASE_SECRET_ARN": "db-arn", "TOKEN_TTL_SECONDS": "600"}

        dependencies = load_runtime_dependencies(env, boto3, pg8000)

        self.assertEqual(JWT_SECRET, dependencies.jwt_secret)
        self.assertEqual(600, dependencies.ttl_seconds)
        dependencies.repository._connection_factory()
        self.assertEqual(
            [{"user": "readonly", "password": "secret", "host": "db.internal", "port": 5432, "database": "garage"}],
            connections,
        )

    def test_missing_required_configuration_fails_closed(self):
        with self.assertRaises(ValueError):
            load_runtime_dependencies({}, SimpleNamespace(), SimpleNamespace())


if __name__ == "__main__":
    unittest.main()
