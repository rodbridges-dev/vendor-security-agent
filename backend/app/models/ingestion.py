from dataclasses import dataclass


@dataclass
class DocumentChunk:
    document_id: str
    chunk_text: str
    embedding: list[float]


@dataclass
class DocumentChunkSearchResult:
    document_id: str
    chunk_text: str
    distance: float
