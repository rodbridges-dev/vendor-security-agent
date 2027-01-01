import os

from dotenv import load_dotenv

from app.models.vendor import Vendor
from app.repositories.in_memory_vendor import InMemoryVendorRepository
from app.repositories.postgres_vendor import PostgresVendorRepository

load_dotenv()

test_database_url = os.environ["TEST_DATABASE_URL"]


def test_in_memory_vendor_repository():
    repository = InMemoryVendorRepository()

    vendor = Vendor(id="123", name="Acme Corporation")

    result = repository.create(vendor)
    assert result == vendor

    result = repository.get("123")
    assert result == vendor

    result = repository.get("does-not-exist")
    assert result is None


def test_postgres_vendor_repository(cleanup_test_vendor):
    repository = PostgresVendorRepository(test_database_url)

    vendor = Vendor(
        id=cleanup_test_vendor,
        name="Acme Corporation",
    )

    created = repository.create(vendor)
    assert created == vendor

    result = repository.get(cleanup_test_vendor)
    assert result == vendor

    missing = repository.get("does-not-exist")
    assert missing is None


def test_postgres_create(cleanup_test_vendor):
    repository = PostgresVendorRepository(test_database_url)

    vendor = Vendor(id=cleanup_test_vendor, name="Test Vendor")

    result = repository.create(vendor)
    assert result == vendor

    result = repository.get(cleanup_test_vendor)
    assert result == vendor
