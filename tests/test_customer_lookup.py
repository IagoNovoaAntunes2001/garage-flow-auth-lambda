import unittest

from garage_flow_auth.authentication import authenticate_customer_document
from garage_flow_auth.customers import Customer, PostgresCustomerRepository

CUSTOMER_ID = "123e4567-e89b-42d3-a456-426614174000"


class FakeRepository:
    def __init__(self, customer):
        self.customer = customer
        self.calls = []

    def find_by_document(self, document):
        self.calls.append(document)
        return self.customer


class Cursor:
    def __init__(self, row):
        self.row = row
        self.executed = None
        self.closed = False

    def execute(self, query, parameters):
        self.executed = (query, parameters)

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class Connection:
    def __init__(self, row):
        self.cursor_instance = Cursor(row)
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def close(self):
        self.closed = True


class CustomerLookupTest(unittest.TestCase):
    def test_active_existing_customer_returns_technical_id(self):
        repository = FakeRepository(Customer(CUSTOMER_ID, True))
        self.assertEqual(CUSTOMER_ID, authenticate_customer_document("52998224725", repository))

    def test_missing_or_inactive_customer_is_rejected_with_same_none_result(self):
        for customer in [None, Customer(CUSTOMER_ID, False)]:
            repository = FakeRepository(customer)
            self.assertIsNone(authenticate_customer_document("52998224725", repository))

    def test_invalid_cpf_does_not_call_repository(self):
        repository = FakeRepository(Customer(CUSTOMER_ID, True))
        self.assertIsNone(authenticate_customer_document("123", repository))
        self.assertEqual([], repository.calls)

    def test_postgres_repository_uses_parameterized_read_only_lookup(self):
        connection = Connection((CUSTOMER_ID, True))
        repository = PostgresCustomerRepository(lambda: connection)
        customer = repository.find_by_document("52998224725")

        self.assertEqual(Customer(CUSTOMER_ID, True), customer)
        query, parameters = connection.cursor_instance.executed
        self.assertIn("SELECT id, active FROM customers", query)
        self.assertNotIn("document_value ||", query)
        self.assertEqual(("CPF", "52998224725"), parameters)
        self.assertTrue(connection.closed)


if __name__ == "__main__":
    unittest.main()
