from pydantic import BaseModel, Field


class BusinessPurpose(BaseModel):
    use_case_name: str
    business_purpose: str
    expected_benefit: str | None = None


class AIFunctionality(BaseModel):
    ai_capabilities: list[str]
    input_sources: list[str]
    output_description: str


class DataDescription(BaseModel):
    data_categories: list[str]
    data_sensitivity: list[str]
    data_sources: list[str]
    data_retention: str | None = None


class UsersAndAffectedParties(BaseModel):
    direct_users: list[str]
    affected_parties: list[str]


class AutonomyAndOversight(BaseModel):
    decision_authority: str
    human_oversight: str
    human_approval_required: bool
    autonomous_actions: list[str] = Field(default_factory=list)


class Integrations(BaseModel):
    connected_systems: list[str]
    access_permissions: list[str]
    external_actions: list[str] = Field(default_factory=list)


class AIUseCaseSubmission(BaseModel):
    business_purpose: BusinessPurpose
    ai_functionality: AIFunctionality
    data: DataDescription
    users: UsersAndAffectedParties
    autonomy: AutonomyAndOversight
    integrations: Integrations
