from typing import Protocol

from app.models.document import Document


class DocumentRepository(Protocol):
    def create(self, document: Document) -> Document: ...

    def get(self, document_id: str) -> Document | None: ...
