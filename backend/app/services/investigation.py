from app.models.investigation import Investigation
from app.repositories.investigation import InvestigationRepository


class InvestigationService:
    def __init__(self, repository: InvestigationRepository) -> None:
        self.repository = repository

    def get_investigation(self, investigation_id: str) -> Investigation:
        return self.repository.get(investigation_id)
