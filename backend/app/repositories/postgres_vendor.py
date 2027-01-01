import psycopg
from psycopg.rows import dict_row

from app.models.vendor import Vendor


class PostgresVendorRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def create(self, vendor: Vendor) -> Vendor:
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                """
                INSERT INTO vendors (id, name)
                VALUES (%s, %s);
                """,
                (
                    vendor.id,
                    vendor.name,
                ),
            )

            return vendor

    def get(self, vendor_id: str) -> Vendor | None:
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            cursor.execute(
                """
                    SELECT id, name
                    FROM vendors
                    WHERE id = %s;
                    """,
                (vendor_id,),
            )

            row = cursor.fetchone()

            if row is None:
                return None

            return Vendor(id=row["id"], name=row["name"])
