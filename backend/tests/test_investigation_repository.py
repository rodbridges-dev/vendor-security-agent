import os
from uuid import uuid4

import psycopg
from dotenv import load_dotenv

from app.models.investigation import Investigation
from app.models.vendor import Vendor
from app.repositories.postgres_investigation import (
    PostgresInvestigationRepository,
)
from app.repositories.postgres_vendor import PostgresVendorRepository

load_dotenv()

test_database_url = os.environ["TEST_DATABASE_URL"]


def test_get_investigation(cleanup_test_data):
    created_vendor_ids, _, created_investigation_ids = cleanup_test_data

    vendor_id = f"test-investigation-vendor-{uuid4()}"
    investigation_id = str(uuid4())

    vendor_repository = PostgresVendorRepository(test_database_url)
    vendor_repository.create(Vendor(id=vendor_id, name="Test Investigation Vendor"))
    created_vendor_ids.append(vendor_id)

    expected = Investigation(
        id=investigation_id,
        vendor_id=vendor_id,
        investigation_type="vendor_security_assessment",
        status="running",
    )

    with psycopg.connect(
        test_database_url
    ) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
                INSERT INTO investigations (
                    id, vendor_id, investigation_type, status
                )
                VALUES (%s, %s, %s, %s)
                """,
            (
                investigation_id,
                vendor_id,
                expected.investigation_type,
                expected.status,
            ),
        )

    created_investigation_ids.append(investigation_id)

    repository = PostgresInvestigationRepository(test_database_url)
    result = repository.get(investigation_id)

    assert str(result.id) == expected.id
    assert result.vendor_id == expected.vendor_id
    assert result.investigation_type == expected.investigation_type
    assert result.status == expected.status
