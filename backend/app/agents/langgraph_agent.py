import os
from functools import lru_cache
from typing import Any

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.agents.vendor_security_assessment import (
    VendorSecurityAssessmentAgent,
)
from app.clients.eric import EricClient
from app.models.assessment import VendorSecurityAssessment
from app.repositories.postgres_investigation import PostgresInvestigationRepository
from app.services.investigation import InvestigationService

load_dotenv()


@lru_cache(maxsize=1)
def initialize_agent(eric_client=None):
    database_url = os.environ["DATABASE_URL"]
    api_key = os.environ["OPENAI_API_KEY"]

    investigation_repository = PostgresInvestigationRepository(database_url)
    investigation_service = InvestigationService(investigation_repository)

    model = ChatOpenAI(
        model="gpt-5.4-mini-2026-03-17",
        api_key=SecretStr(api_key),
    )

    if eric_client is None:
        eric_client = EricClient()

    assessment_model = ChatOpenAI(
        model="gpt-5.4-mini-2026-03-17",
        api_key=SecretStr(api_key),
    ).with_structured_output(VendorSecurityAssessment)

    return VendorSecurityAssessmentAgent(
        investigation_service=investigation_service,
        eric_client=eric_client,
        model=model,
        assessment_model=assessment_model,
    )


def run_investigation(investigation_id: str) -> dict[str, Any]:
    agent = initialize_agent()
    return agent.run(investigation_id)
