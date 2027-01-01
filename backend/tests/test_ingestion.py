from app.models.ingestion import DocumentChunk
from app.services.ingestion import IngestionService


def fake_parser(file_path: str) -> str:
    return "ABCDEFGHIJ"


class FakeDocumentChunkRepository:
    def create(self, chunk: DocumentChunk) -> DocumentChunk:
        return chunk


class FakeEmbeddingProvider:
    def embed(self, text: str) -> list[float]:
        return [0.1, 0.2, 0.3]


def test_ingestion():
    fake_embedder = FakeEmbeddingProvider()
    fake_chunk_repository = FakeDocumentChunkRepository()

    ingestion_service = IngestionService(
        fake_embedder, fake_parser, fake_chunk_repository, 4, 1
    )

    result = ingestion_service.ingest_pdf("document-123", "test.pdf")

    assert result == [
        DocumentChunk(
            document_id="document-123",
            chunk_text="ABCD",
            embedding=[0.1, 0.2, 0.3],
        ),
        DocumentChunk(
            document_id="document-123",
            chunk_text="DEFG",
            embedding=[0.1, 0.2, 0.3],
        ),
        DocumentChunk(
            document_id="document-123",
            chunk_text="GHIJ",
            embedding=[0.1, 0.2, 0.3],
        ),
    ]
