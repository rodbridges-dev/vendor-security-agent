from collections.abc import Callable
from typing import Protocol

from app.models.ingestion import DocumentChunk
from app.providers.embedding import EmbeddingProvider
from app.services.chunking import chunk_text


class IngestionServiceProtocol(Protocol):
    def ingest_pdf(self, document_id: str, file_path: str) -> list[DocumentChunk]: ...


class ChunkWriter(Protocol):
    def create(self, chunk: DocumentChunk) -> DocumentChunk: ...


class IngestionService:
    def __init__(
        self,
        embedder: EmbeddingProvider,
        parser: Callable[[str], str],
        chunk_repository: ChunkWriter,
        chunk_size: int,
        overlap: int,
    ) -> None:
        self.embedder = embedder
        self.parser = parser
        self.chunk_repository = chunk_repository
        self.chunk_size = chunk_size
        self.overlap = overlap

    def ingest_pdf(self, document_id: str, file_path: str) -> list[DocumentChunk]:
        parsed_text = self.parser(file_path)
        chunked_text = chunk_text(parsed_text, self.chunk_size, self.overlap)

        responses: list[DocumentChunk] = []

        for chunk in chunked_text:
            embedded = self.embedder.embed(chunk)

            document_chunk = DocumentChunk(
                document_id=document_id,
                chunk_text=chunk,
                embedding=embedded,
            )

            self.chunk_repository.create(document_chunk)
            responses.append(document_chunk)

        return responses
