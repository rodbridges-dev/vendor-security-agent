from dataclasses import dataclass

from pydantic import BaseModel


@dataclass
class Document:
    id: str
    vendor_id: str | None
    filename: str
    content_type: str
    status: str
    document_type: str
    file_path: str


class DocumentCreate(BaseModel):
    filename: str
    content_type: str


class DocumentResponse(BaseModel):
    id: str
    vendor_id: str | None = None
    filename: str
    content_type: str
    status: str
    document_type: str
    file_path: str
