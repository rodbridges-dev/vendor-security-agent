from typing import Protocol

from app.models.investigation import Investigation


class InvestigationRepository(Protocol):
    def get(self, investigation_id: str) -> Investigation: ...
