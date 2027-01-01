import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.models.ingestion import DocumentChunk, DocumentChunkSearchResult


class PostgresDocumentChunkRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def create(self, chunk: DocumentChunk) -> DocumentChunk:
        with psycopg.connect(self.database_url) as connection:
            register_vector(connection)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                                INSERT INTO document_chunks (document_id, chunk_text, embedding)
                                VALUES (%s, %s, %s);
                                """,
                    (chunk.document_id, chunk.chunk_text, chunk.embedding),
                )

        return chunk

    def search(
        self,
        query_embedding: list[float],
        limit: int,
        document_type: str,
        vendor_id: str | None = None,
    ) -> list[DocumentChunkSearchResult]:
        search_result: list[DocumentChunkSearchResult] = []

        with psycopg.connect(self.database_url) as connection:
            register_vector(connection)

            query_vector = Vector(query_embedding)

            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT document_id, chunk_text, embedding <=> %s AS distance
                    FROM document_chunks
                    JOIN documents
                    ON documents.id = document_chunks.document_id
                    WHERE documents.document_type = %s
                    AND (%s::text IS NULL OR documents.vendor_id = %s)
                    ORDER BY document_chunks.embedding <=> %s
                    LIMIT %s;
                    """,
                    (
                        query_vector,
                        document_type,
                        str(vendor_id) if vendor_id is not None else None,
                        str(vendor_id) if vendor_id is not None else None,
                        query_vector,
                        limit,
                    ),
                )

                results = cursor.fetchall()

                for row in results:
                    search_result.append(
                        DocumentChunkSearchResult(
                            row["document_id"], row["chunk_text"], row["distance"]
                        )
                    )

        return search_result
