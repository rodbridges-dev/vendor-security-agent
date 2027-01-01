from enum import Enum

from pydantic import BaseModel


class FindingStatus(str, Enum):
    SUPPORTED = "Supported"
    NOT_SUPPORTED = "Not supported"
    CANNOT_BE_DETERMINED = "Cannot be determined"


class Finding(BaseModel):
    title: str
    description: str
    evidence: str
    status: FindingStatus
    risk: str


class VendorSecurityAssessment(BaseModel):
    summary: str
    findings: list[Finding]
    recommendations: list[str]
