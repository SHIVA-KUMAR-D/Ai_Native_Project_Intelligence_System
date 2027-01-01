from datetime import datetime
import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_email(value: str) -> str:
    normalized = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


class LoginRequest(BaseModel):
    email: str
    password: str


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=255)
    email: str = Field(max_length=255)
    password: str = Field(min_length=12, max_length=72)
    role: Literal["pm", "developer", "tester", "client"]
    invite_code: str | None = Field(default=None, min_length=20, max_length=128)
    company_name: str | None = Field(default=None, min_length=2, max_length=255)
    project_name: str | None = Field(default=None, min_length=2, max_length=255)
    project_description: str | None = Field(default=None, min_length=10, max_length=10000)
    job_title: str | None = Field(default=None, max_length=255)
    specialization: Literal[
        "frontend", "backend", "full_stack", "mobile", "data_ai", "devops", "other"
    ] | None = None
    technology_stack: list[str] = Field(default_factory=list, max_length=20)
    testing_focus: Literal[
        "functional", "automation", "performance", "security", "accessibility", "other"
    ] | None = None
    testing_tools: list[str] = Field(default_factory=list, max_length=20)
    client_organization: str | None = Field(default=None, max_length=255)
    client_project_reference: str | None = Field(default=None, max_length=255)

    @field_validator(
        "full_name",
        "company_name",
        "project_name",
        "project_description",
        "job_title",
        "client_organization",
        "client_project_reference",
        mode="before",
    )
    @classmethod
    def trim_text_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def limit_bcrypt_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value

    @model_validator(mode="after")
    def validate_role_fields(self):
        if self.role == "pm":
            if not self.company_name or not self.project_name or not self.project_description:
                raise ValueError("PM registration requires a company and initial project.")
            if self.invite_code:
                raise ValueError("PM accounts create a workspace and cannot use invite codes.")
        else:
            if not self.invite_code:
                raise ValueError("A PM-issued invite code is required for this role.")
            if self.role == "developer" and not self.specialization:
                raise ValueError("Developer registration requires a specialization.")
            if self.role == "tester" and not self.testing_focus:
                raise ValueError("Tester registration requires a testing focus.")
            if self.role == "client" and not self.client_organization:
                raise ValueError("Client registration requires an organization.")
        return self


class RegistrationInviteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["developer", "tester", "client"]
    email: str | None = Field(default=None, max_length=255)
    expires_in_days: int = Field(default=7, ge=1, le=30)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _normalize_email(value) if value else None


class RegistrationInviteResponse(BaseModel):
    invite_code: str
    role: Literal["developer", "tester", "client"]
    email: str | None
    expires_at: datetime


class RequirementCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=10000)
    category: Literal["FUNCTIONAL", "NON_FUNCTIONAL"]
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    module_id: UUID | None = None


class RequirementReview(BaseModel):
    status: Literal["APPROVED", "REJECTED"]
    title: str | None = Field(default=None, max_length=255)
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] | None = None


class RequirementAnalysisRequest(BaseModel):
    additional_context: str | None = Field(default=None, max_length=10000)


class GeneratedRequirement(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=10000)
    category: Literal["FUNCTIONAL", "NON_FUNCTIONAL"]
    priority: Literal["HIGH", "MEDIUM", "LOW"]
    clarification_needed: str | None = None


class RequirementAnalysisOutput(BaseModel):
    project_summary: str
    requirements: list[GeneratedRequirement]


class ModuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=3, max_length=10000)


class DecisionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=10000)


class DecisionUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    status: Literal["PROPOSED", "APPROVED", "REJECTED"] | None = None


class DocumentUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=100000)


class TaskCreate(BaseModel):
    module_id: UUID
    requirement_id: UUID | None = None
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(default="", max_length=10000)
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    due_date: datetime | None = None
    estimated_hours: float | None = Field(default=None, ge=0)


class TaskUpdate(BaseModel):
    status: Literal["todo", "in_progress", "in_review", "blocked", "done"]


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: "UserResponse"


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    language: Literal["English", "Hindi", "Telugu", "German"] | None = None


class Citation(BaseModel):
    source_type: str
    source_id: str
    title: str
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    requires_approval: bool


class ChatAnswer(BaseModel):
    answer: str


class ImpactItem(BaseModel):
    entity_type: Literal["MODULE", "TASK", "TEST"]
    entity_id: str
    impact_reason: str
    recommended_action: str


class ImpactAnalysis(BaseModel):
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    estimated_delay_days: int
    summary: str
    affected_items: list[ImpactItem]
    requires_retesting: bool


class ImpactRequest(BaseModel):
    proposed_description: str = Field(min_length=5, max_length=10000)
    proposed_title: str | None = Field(default=None, max_length=255)
    client_request_id: UUID | None = None


class ProjectImpactRequest(ImpactRequest):
    requirement_id: UUID


class ChangeDecision(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    rationale: str = Field(min_length=3, max_length=4000)


class ClientRequestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=10000)
    language: Literal["English", "Hindi", "Telugu", "German"] = "English"


class SimulatedCommit(BaseModel):
    task_id: UUID
    repo_name: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=3, max_length=2000)


class SimulatedTest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=1, max_length=255)
    status: Literal["PASSED", "FAILED"]
    task_id: UUID | None = None
    requirement_id: UUID | None = None


class DecisionRequest(BaseModel):
    status: Literal["APPROVE", "REJECT"]
    rationale: str = Field(min_length=3, max_length=4000)


class ReportRequest(BaseModel):
    audience: Literal["CLIENT", "EXECUTIVE", "TECHNICAL_TEAM"] = "EXECUTIVE"
    language: Literal["English", "Hindi", "Telugu", "German"] | None = None


class LanguageRequest(BaseModel):
    language: Literal["English", "Hindi", "Telugu", "German"] = "English"


class PresentationOutput(BaseModel):
    slide_number: int
    title: str
    bullets: list[str]
    speaker_notes: str


class ReportOutput(BaseModel):
    audience: Literal["CLIENT", "EXECUTIVE", "TECHNICAL_TEAM"]
    status_report_markdown: str
    slides: list[PresentationOutput]


class AssistantHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message: str
    answer: str
    citations: list[Citation]
    created_at: datetime


TokenResponse.model_rebuild()
