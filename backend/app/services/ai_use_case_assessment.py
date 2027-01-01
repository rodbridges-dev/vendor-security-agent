from langchain_core.runnables import Runnable

from app.models.ai_use_case_assessment import AIUseCaseAssessment
from app.models.ai_use_case_submission import AIUseCaseSubmission


def build_assessment_prompt() -> str:
    return """
    You are conducting an AI Use-Case Risk Assessment.

    Evaluate the submitted AI use case and produce a structured
    assessment using the AIUseCaseAssessment schema.

    Identify risks across these categories:
    - Privacy
    - Security
    - Operational
    - Human Oversight
    - AI Reliability
    - Governance

    For each finding, provide a description, severity,
    confidence, supporting information, and recommendation.

    Evaluate the overall risk and provide an advisory
    approval recommendation.

    Base conclusions on the submitted information.
    Distinguish reported claims from established facts.
    Do not invent evidence or treat missing information
    as proof that a control does not exist.

    The organization retains final approval authority.
    
    Distinguish the absence of information in a submission
    from evidence that a control does not exist.

    Assess the risk of missing information separately from
    the risk of a confirmed control deficiency.
    
    Severity measures the potential impact of a risk.
    Confidence measures how strongly the submitted information
    supports the finding. Do not use missing information alone
    to justify high severity.
    """


class AIUseCaseAssessmentService:
    def __init__(
        self,
        assessment_model: Runnable,
        prompt: str,
    ):
        self.assessment_model = assessment_model
        self.prompt = prompt

    def assess(
        self,
        submission: AIUseCaseSubmission,
    ) -> AIUseCaseAssessment:
        messages = [
            ("system", self.prompt),
            ("human", submission.model_dump_json()),
        ]

        return self.assessment_model.invoke(messages)
