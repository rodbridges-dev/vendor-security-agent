import psycopg
from psycopg.rows import dict_row

from app.models.document import Document


class PostgresDocumentRepository:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def create(self, document: Document) -> Document:
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                """
                INSERT INTO documents (id, vendor_id, filename, content_type, status, document_type, file_path)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    document.id,
                    document.vendor_id,
                    document.filename,
                    document.content_type,
                    document.status,
                    document.document_type,
                    document.file_path,
                ),
            )

            return document

    def get(self, document_id: str) -> Document | None:
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            cursor.execute(
                """
                SELECT id, vendor_id, filename, content_type, status, document_type, file_path
                FROM documents
                WHERE id = %s;
                """,
                (document_id,),
            )

            row = cursor.fetchone()

            if row is None:
                return None

            return Document(
                row["id"],
                row["vendor_id"],
                row["filename"],
                row["content_type"],
                row["status"],
                row["document_type"],
                row["file_path"],
            )
