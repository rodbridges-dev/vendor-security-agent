from typing import Protocol

from app.models.ingestion import DocumentChunk, DocumentChunkSearchResult


class DocumentChunkRepository(Protocol):
    def create(self, chunk: DocumentChunk) -> DocumentChunk: ...

    def search(
        self,
        query_embedding: list[float],
        limit: int,
        document_type: str,
        vendor_id: str | None = None,
    ) -> list[DocumentChunkSearchResult]: ...
