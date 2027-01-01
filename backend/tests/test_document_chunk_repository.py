import os

import psycopg
import pytest
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from app.models.document import Document
from app.models.ingestion import DocumentChunk
from app.models.vendor import Vendor
from app.repositories.postgres_document import PostgresDocumentRepository
from app.repositories.postgres_document_chunk import (
    PostgresDocumentChunkRepository,
)
from app.repositories.postgres_vendor import PostgresVendorRepository
from app.services.retrieval import RetrievalService

load_dotenv()

test_database_url = os.environ["TEST_DATABASE_URL"]


def test_postgres_create_document_chunk(cleanup_test_data):
    created_vendor_ids, created_document_ids, _ = cleanup_test_data

    vendor_id = "test-chunk-vendor"
    document_id = "test-chunk-document"

    vendor_repository = PostgresVendorRepository(test_database_url)
    document_repository = PostgresDocumentRepository(test_database_url)
    chunk_repository = PostgresDocumentChunkRepository(test_database_url)

    vendor = Vendor(
        id=vendor_id,
        name="Test Vendor",
    )

    vendor_repository.create(vendor)
    created_vendor_ids.append(vendor_id)

    document = Document(
        id=document_id,
        vendor_id=vendor_id,
        filename="test.pdf",
        content_type="application/pdf",
        status="uploaded",
        file_path="test.pdf",
        document_type="vendor_evidence",
    )

    document_repository.create(document)
    created_document_ids.append(document_id)

    chunk = DocumentChunk(
        document_id=document_id,
        chunk_text="This is a test chunk.",
        embedding=[0.1] * 1536,
    )

    result = chunk_repository.create(chunk)

    assert result == chunk

    with psycopg.connect(test_database_url) as connection:
        register_vector(connection)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT document_id, chunk_text, embedding
                    FROM document_chunks
                    WHERE document_id = %s;
                    """,
                (document_id,),
            )

            row = cursor.fetchone()

    assert row is not None
    assert row[0] == document_id
    assert row[1] == "This is a test chunk."
    assert row[2].to_list() == pytest.approx([0.1] * 1536)


def test_postgres_search_document_chunks(cleanup_test_data):
    created_vendor_ids, created_document_ids, _ = cleanup_test_data

    vendor_id = "test-search-vendor"
    document_id = "test-search-document"

    vendor_repository = PostgresVendorRepository(test_database_url)
    document_repository = PostgresDocumentRepository(test_database_url)
    chunk_repository = PostgresDocumentChunkRepository(test_database_url)

    vendor = Vendor(
        id=vendor_id,
        name="Test Vendor",
    )

    vendor_repository.create(vendor)
    created_vendor_ids.append(vendor_id)

    document = Document(
        id=document_id,
        vendor_id=vendor_id,
        filename="test.pdf",
        content_type="application/pdf",
        status="uploaded",
        file_path="test.pdf",
        document_type="vendor_evidence",
    )

    document_repository.create(document)
    created_document_ids.append(document_id)

    vector_a = [1.0] + [0.0] * 1535
    chunk_a = DocumentChunk(
        document_id=document_id,
        chunk_text="This is a test chunk a.",
        embedding=vector_a,
    )

    chunk_repository.create(chunk_a)

    vector_b = [0.0, 1.0] + [0.0] * 1534
    chunk_b = DocumentChunk(
        document_id=document_id,
        chunk_text="This is a test chunk b.",
        embedding=vector_b,
    )

    chunk_repository.create(chunk_b)

    vector_c = [0.0, 0.0, 1.0] + [0.0] * 1533
    chunk_c = DocumentChunk(
        document_id=document_id,
        chunk_text="This is a test chunk c.",
        embedding=vector_c,
    )

    chunk_repository.create(chunk_c)

    query_vector = [1.0] + [0.0] * 1535

    results = chunk_repository.search(
        query_vector,
        2,
        document_type="vendor_evidence",
    )

    assert len(results) == 2
    assert results[0].chunk_text == "This is a test chunk a."
    assert results[0].distance == pytest.approx(0.0)


def test_retrieval_service(cleanup_test_data):
    created_vendor_ids, created_document_ids, _ = cleanup_test_data

    vendor_id = "test-retrieval-vendor"
    document_id = "test-retrieval-document"

    vendor_repository = PostgresVendorRepository(test_database_url)
    document_repository = PostgresDocumentRepository(test_database_url)
    chunk_repository = PostgresDocumentChunkRepository(test_database_url)

    vendor_repository.create(
        Vendor(
            id=vendor_id,
            name="Test Vendor",
        )
    )
    created_vendor_ids.append(vendor_id)

    document_repository.create(
        Document(
            id=document_id,
            vendor_id=vendor_id,
            filename="test.pdf",
            content_type="application/pdf",
            status="uploaded",
            file_path="test.pdf",
            document_type="vendor_evidence",
        )
    )
    created_document_ids.append(document_id)

    chunk_repository.create(
        DocumentChunk(
            document_id=document_id,
            chunk_text="The vendor encrypts data at rest.",
            embedding=[1.0] + [0.0] * 1535,
        )
    )

    class FakeEmbeddingProvider:
        def embed(self, text: str) -> list[float]:
            return [1.0] + [0.0] * 1535

    retrieval_service = RetrievalService(
        FakeEmbeddingProvider(),
        chunk_repository,
    )

    results = retrieval_service.search(
        "Does the vendor encrypt data at rest?",
        1,
        document_type="vendor_evidence",
    )

    assert len(results) == 1
    assert results[0].chunk_text == "The vendor encrypts data at rest."
