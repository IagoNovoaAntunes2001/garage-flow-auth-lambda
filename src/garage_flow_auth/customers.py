"""Customer lookup boundaries for CPF authentication."""

from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Customer:
    customer_id: str
    active: bool


class PostgresCustomerRepository:
    """Read-only customer lookup using an injected DB-API connection factory.

    The query is parameterized and returns only the technical identifier and
    active flag. It deliberately does not select or log the document value.
    """

    def __init__(self, connection_factory: Callable[[], Any]):
        self._connection_factory = connection_factory

    def find_by_document(self, document: str) -> Optional[Customer]:
        connection = self._connection_factory()
        try:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT id, active FROM customers "
                    "WHERE document_type = %s AND document_value = %s LIMIT 1",
                    ("CPF", document),
                )
                row = cursor.fetchone()
            finally:
                close = getattr(cursor, "close", None)
                if close is not None:
                    close()
        finally:
            connection.close()

        if row is None:
            return None
        return Customer(customer_id=str(row[0]), active=bool(row[1]))
