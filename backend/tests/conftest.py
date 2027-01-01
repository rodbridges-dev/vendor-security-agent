import os

import psycopg
import pytest
from dotenv import load_dotenv

load_dotenv()

test_database_url = os.environ["TEST_DATABASE_URL"]


@pytest.fixture
def cleanup_test_vendor_by_name():
    vendor_name = "test-get-existing-vendor"
    yield vendor_name

    with (
        psycopg.connect(test_database_url) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            "DELETE FROM vendors WHERE name = %s;",
            (vendor_name,),
        )


@pytest.fixture
def cleanup_test_vendor():
    vendor_id = "test-create-01"

    yield vendor_id

    with (
        psycopg.connect(test_database_url) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("DELETE FROM vendors WHERE id = %s;", (vendor_id,))


@pytest.fixture
def cleanup_test_document():
    document_id = "test-document-01"

    yield document_id

    with (
        psycopg.connect(test_database_url) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute(
            "DELETE FROM document_chunks WHERE document_id = %s;",
            (document_id,),
        )
        cursor.execute(
            "DELETE FROM documents WHERE id = %s;",
            (document_id,),
        )


@pytest.fixture
def cleanup_test_data():
    created_vendor_ids = []
    created_document_ids = []
    created_investigation_ids = []

    yield (
        created_vendor_ids,
        created_document_ids,
        created_investigation_ids,
    )

    with (
        psycopg.connect(test_database_url) as connection,
        connection.cursor() as cursor,
    ):
        for investigation_id in created_investigation_ids:
            cursor.execute(
                "DELETE FROM investigations WHERE id = %s;",
                (investigation_id,),
            )

        for document_id in created_document_ids:
            cursor.execute(
                "DELETE FROM document_chunks WHERE document_id = %s;",
                (document_id,),
            )

        for document_id in created_document_ids:
            cursor.execute(
                "DELETE FROM documents WHERE id = %s;",
                (document_id,),
            )

        for vendor_id in created_vendor_ids:
            cursor.execute(
                "DELETE FROM vendors WHERE id = %s;",
                (vendor_id,),
            )
