from app.models.document import DocumentCreate
from app.repositories.in_memory_document import InMemoryDocumentRepository
from app.services.document import DocumentService


class FakeFileStorage:
    def save(self, filename: str, content: bytes) -> str:
        return f"uploads/{filename}"


class FakeIngestionService:
    def ingest_pdf(self, document_id: str, file_path: str):
        return []


def test_in_memory_document_service():
    repository = InMemoryDocumentRepository()
    file_storage = FakeFileStorage()
    ingestion_service = FakeIngestionService()

    document_service = DocumentService(repository, file_storage, ingestion_service)

    document_create = DocumentCreate(
        filename="Acme_SOC2.pdf",
        content_type="application/pdf",
    )

    result = document_service.create_document(
        vendor_id="123",
        filename=document_create.filename,
        content_type=document_create.content_type,
        content=b"test pdf content",
        document_type="vendor_evidence",
    )

    assert result.vendor_id == "123"
    assert result.content_type == "application/pdf"
    assert result.status == "uploaded"
    assert result.id

    get_result = repository.get(document_id=result.id)
    assert get_result is not None
    assert get_result.id == result.id
    assert get_result.vendor_id == "123"
    assert get_result.filename == document_create.filename
    assert get_result.content_type == document_create.content_type
    assert get_result.status == "uploaded"
