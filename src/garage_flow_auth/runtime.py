"""Runtime dependency wiring for AWS Lambda.

Imports of boto3/pg8000 are lazy so unit tests and local static validation do not
require AWS credentials, network access or a database.
"""

import importlib
import json
import os
import ssl
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from garage_flow_auth.customers import PostgresCustomerRepository
from garage_flow_auth.jwt_tokens import DEFAULT_AUDIENCE, DEFAULT_ISSUER, DEFAULT_TTL_SECONDS


@dataclass(frozen=True)
class RuntimeDependencies:
    repository: PostgresCustomerRepository
    jwt_secret: str
    issuer: str
    audience: str
    ttl_seconds: int


def load_runtime_dependencies(
    environ: Optional[Mapping[str, str]] = None,
    boto3_module: Optional[Any] = None,
    pg8000_module: Optional[Any] = None,
) -> RuntimeDependencies:
    env = environ if environ is not None else os.environ
    jwt_secret_arn = _required(env, "JWT_SECRET_ARN")
    database_secret_arn = _required(env, "DATABASE_SECRET_ARN")
    ca_bundle = _required(env, "DATABASE_CA_BUNDLE_PATH")
    ssl_context = ssl.create_default_context(cafile=ca_bundle)

    boto3 = boto3_module if boto3_module is not None else importlib.import_module("boto3")
    pg8000 = pg8000_module if pg8000_module is not None else importlib.import_module("pg8000.dbapi")
    secrets = boto3.client("secretsmanager")

    jwt_secret = secrets.get_secret_value(SecretId=jwt_secret_arn)["SecretString"]
    database_secret = json.loads(secrets.get_secret_value(SecretId=database_secret_arn)["SecretString"])

    username = _required(database_secret, "username")
    password = _required(database_secret, "password")
    host = env.get("DATABASE_HOST") or _required(database_secret, "host")
    database = env.get("DATABASE_NAME") or database_secret.get("dbname") or _required(database_secret, "database")
    port = int(env.get("DATABASE_PORT") or database_secret.get("port") or 5432)

    def connection_factory() -> Any:
        return pg8000.connect(
            user=username,
            password=password,
            host=host,
            port=port,
            database=database,
            ssl_context=ssl_context,
        )

    ttl_seconds = int(env.get("TOKEN_TTL_SECONDS") or DEFAULT_TTL_SECONDS)
    return RuntimeDependencies(
        repository=PostgresCustomerRepository(connection_factory),
        jwt_secret=jwt_secret,
        issuer=env.get("JWT_ISSUER") or DEFAULT_ISSUER,
        audience=env.get("JWT_AUDIENCE") or DEFAULT_AUDIENCE,
        ttl_seconds=ttl_seconds,
    )


def _required(values: Mapping[str, Any], key: str) -> Any:
    value = values.get(key)
    if value in (None, ""):
        raise ValueError(f"missing required configuration: {key}")
    return value
