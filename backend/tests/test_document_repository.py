import os

import psycopg
import pytest
from dotenv import load_dotenv

from app.models.document import Document
from app.models.vendor import Vendor
from app.repositories.postgres_document import PostgresDocumentRepository
from app.repositories.postgres_vendor import PostgresVendorRepository

load_dotenv()

test_database_url = os.environ["TEST_DATABASE_URL"]


def test_postgres_create_document(cleanup_test_data):
    created_vendor_ids, created_document_ids, _ = cleanup_test_data

    vendor_id = "test-document-vendor"
    document_id = "test-document-01"

    vendor_repository = PostgresVendorRepository(test_database_url)
    vendor_repository.create(Vendor(id=vendor_id, name="Test Document Vendor"))
    created_vendor_ids.append(vendor_id)

    document = Document(
        id=document_id,
        vendor_id=vendor_id,
        filename="Acme_SOC2.pdf",
        content_type="application/pdf",
        status="uploaded",
        file_path="test.pdf",
        document_type="vendor_evidence",
    )

    repository = PostgresDocumentRepository(test_database_url)
    result = repository.create(document)
    created_document_ids.append(document_id)

    assert result == document
    assert repository.get(document_id) == document


def test_postgres_rejects_invalid_vendor(cleanup_test_document):
    repository = PostgresDocumentRepository(test_database_url)

    document = Document(
        id=cleanup_test_document,
        vendor_id="does-not-exist",
        filename="Acme_SOC2.pdf",
        content_type="application/pdf",
        status="uploaded",
        file_path="test.pdf",
        document_type="vendor_evidence",
    )

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        repository.create(document)
