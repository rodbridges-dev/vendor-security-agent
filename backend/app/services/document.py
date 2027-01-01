from uuid import uuid4

from fastapi import HTTPException

from app.models.document import Document, DocumentResponse
from app.repositories.document import DocumentRepository
from app.services.ingestion import IngestionServiceProtocol
from app.storage.file_storage import FileStorage


class DocumentService:
    def __init__(
        self,
        document_repository: DocumentRepository,
        file_storage: FileStorage,
        ingestion_service: IngestionServiceProtocol,
    ) -> None:
        self.document_repository = document_repository
        self.file_storage = file_storage
        self.ingestion_service = ingestion_service

    def create_document(
        self,
        vendor_id: str | None,
        filename: str,
        content_type: str,
        content: bytes,
        document_type: str,
    ) -> DocumentResponse:

        file_path = self.file_storage.save(filename, content)

        new_document = self.document_repository.create(
            Document(
                id=str(uuid4()),
                vendor_id=vendor_id,
                filename=filename,
                content_type=content_type,
                status="uploaded",
                file_path=file_path,
                document_type=document_type,
            )
        )

        self.ingestion_service.ingest_pdf(new_document.id, new_document.file_path)

        return DocumentResponse(
            id=new_document.id,
            vendor_id=new_document.vendor_id,
            filename=new_document.filename,
            content_type=new_document.content_type,
            status=new_document.status,
            file_path=new_document.file_path,
            document_type=new_document.document_type,
        )

    def get_document(self, document_id: str) -> DocumentResponse:

        retrieved_document = self.document_repository.get(document_id)

        if retrieved_document is None:
            raise HTTPException(status_code=404, detail="Document not found")

        return DocumentResponse(
            id=retrieved_document.id,
            vendor_id=retrieved_document.vendor_id,
            filename=retrieved_document.filename,
            content_type=retrieved_document.content_type,
            status=retrieved_document.status,
            file_path=retrieved_document.file_path,
            document_type=retrieved_document.document_type,
        )
