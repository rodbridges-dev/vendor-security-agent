from app.models.ingestion import DocumentChunkSearchResult
from app.providers.embedding import EmbeddingProvider
from app.repositories.document_chunk import DocumentChunkRepository


class RetrievalService:
    def __init__(
        self, embedder: EmbeddingProvider, chunk_repository: DocumentChunkRepository
    ) -> None:
        self.embedder = embedder
        self.chunk_repository = chunk_repository

    def search(
        self, query: str, limit: int, document_type: str, vendor_id: str | None = None
    ) -> list[DocumentChunkSearchResult]:

        embedded_query = self.embedder.embed(query)

        results = self.chunk_repository.search(
            embedded_query, limit, document_type, vendor_id
        )

        return results
