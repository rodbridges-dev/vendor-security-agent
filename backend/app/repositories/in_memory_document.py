from app.models.document import Document


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self.documents = {}

    def create(self, document: Document) -> Document:
        self.documents[document.id] = document
        return document

    def get(self, document_id: str) -> Document | None:
        return self.documents.get(document_id)
