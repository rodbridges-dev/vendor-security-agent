from enum import Enum

from pydantic import BaseModel


class RiskCategory(str, Enum):
    PRIVACY = "privacy"
    SECURITY = "security"
    OPERATIONAL = "operational"
    HUMAN_OVERSIGHT = "human_oversight"
    AI_RELIABILITY = "ai_reliability"
    GOVERNANCE = "governance"


class RiskSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FindingConfidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RiskFinding(BaseModel):
    title: str
    risk_category: RiskCategory
    description: str
    severity: RiskSeverity
    finding_confidence: FindingConfidence
    supporting_information: list[str]
    recommendation: str


class ApprovalRecommendation(str, Enum):
    APPROVE = "approve"
    APPROVE_WITH_CONDITIONS = "approve_with_conditions"
    DO_NOT_APPROVE = "do_not_approve"


class AIUseCaseAssessment(BaseModel):
    executive_summary: str
    use_case_description: str
    overall_risk: RiskSeverity
    findings: list[RiskFinding]
    governance_gaps: list[str]
    recommendations: list[str]
    approval_recommendation: ApprovalRecommendation
