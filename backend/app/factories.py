import os
from functools import lru_cache

from app.providers.openai_embedding import OpenAIEmbeddingProvider
from app.repositories.postgres_document_chunk import PostgresDocumentChunkRepository
from app.services.retrieval import RetrievalService


@lru_cache(maxsize=1)
def get_embedding_provider() -> OpenAIEmbeddingProvider:
    return OpenAIEmbeddingProvider(
        api_key=os.environ["OPENAI_API_KEY"],
        model="text-embedding-3-small",
    )


@lru_cache(maxsize=1)
def get_retrieval_service() -> RetrievalService:
    database_url = os.environ["DATABASE_URL"]
    chunk_repository = PostgresDocumentChunkRepository(database_url)

    return RetrievalService(
        embedder=get_embedding_provider(),
        chunk_repository=chunk_repository,
    )
