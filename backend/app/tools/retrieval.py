from app.services.retrieval import RetrievalService


class RetrievalTool:
    def __init__(
        self,
        retrieval_service: RetrievalService,
        document_type: str,
    ) -> None:
        self.retrieval_service = retrieval_service
        self.document_type = document_type

    def search_vendor_documents(
        self,
        query: str,
        vendor_id: str,
        limit: int = 5,
    ) -> list[dict[str, str | float]]:
        return self._search(query, limit, vendor_id)

    def search_company_requirements(
        self,
        query: str,
        limit: int = 5,
    ) -> list[dict[str, str | float]]:
        return self._search(query, limit)

    def _search(
        self,
        query: str,
        limit: int,
        vendor_id: str | None = None,
    ) -> list[dict[str, str | float]]:
        results = self.retrieval_service.search(
            query,
            limit,
            self.document_type,
            vendor_id,
        )

        return [
            {
                "document_id": result.document_id,
                "chunk_text": result.chunk_text,
                "distance": result.distance,
            }
            for result in results
        ]
