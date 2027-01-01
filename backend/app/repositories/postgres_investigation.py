import psycopg

from app.models.investigation import Investigation
from app.repositories.investigation import InvestigationRepository


class PostgresInvestigationRepository(InvestigationRepository):
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def get(self, investigation_id: str) -> Investigation:
        with psycopg.connect(
            self.database_url
        ) as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT id, vendor_id, investigation_type, status
                    FROM investigations
                    WHERE id = %s
                    """,
                (investigation_id,),
            )

            row = cursor.fetchone()

        if row is None:
            raise ValueError(f"Investigation {investigation_id} was not found.")

        return Investigation(
            id=row[0],
            vendor_id=row[1],
            investigation_type=row[2],
            status=row[3],
        )
