from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str
    password: str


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
