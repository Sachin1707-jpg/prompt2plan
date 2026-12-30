from typing import Literal

from pydantic import BaseModel, Field

RequirementStatus = Literal["confirmed", "unclear", "missing"]
PriorityLevel = Literal["high", "medium", "low"]
SeverityLevel = Literal["high", "medium", "low"]
CompletenessLevel = Literal["low", "medium", "high"]

TO_BE_CONFIRMED = "To be confirmed"


class Requirement(BaseModel):
    id: str = Field(..., examples=["req-001"])
    text: str = Field(..., examples=["Payment functionality"])
    category: str = Field(..., examples=["Payments"])
    status: RequirementStatus = Field(..., examples=["confirmed"])
    evidence: str | None = Field(
        default=None,
        description="Verbatim quote from original_request when status is confirmed or unclear.",
        examples=["payment functionality"],
    )
    reason: str = Field(
        ...,
        examples=["Explicitly requested in the original project brief."],
    )


class VagueTerm(BaseModel):
    term: str = Field(..., examples=["modern"])
    excerpt: str = Field(
        ...,
        examples=["Build a modern e-commerce website with login and payment functionality."],
    )
    issue: str = Field(
        ...,
        examples=["Subjective design descriptor without visual references or brand guidelines."],
    )
    suggestion: str = Field(
        ...,
        examples=["Share 2–3 reference websites or existing brand guidelines."],
    )


class ProjectSummary(BaseModel):
    title: str
    project_type: str
    overview: str
    readiness: Literal["needs_clarification", "partially_defined", "ready_to_scope"]


class Responsibilities(BaseModel):
    client: list[str]
    team: list[str]


class ClientQuestion(BaseModel):
    id: str
    question: str
    priority: PriorityLevel
    category: str
    reason: str


class ChecklistItem(BaseModel):
    id: str
    text: str
    category: str
    completed: bool = False


class ScopeRisk(BaseModel):
    id: str
    title: str
    category: str
    severity: SeverityLevel
    description: str
    mitigation: str


class CompletenessScore(BaseModel):
    score: int = Field(..., ge=0, le=100)
    level: CompletenessLevel
    confirmed_count: int = Field(..., ge=0)
    unclear_count: int = Field(..., ge=0)
    missing_count: int = Field(..., ge=0)
    notes: str
    breakdown: dict[str, float] = Field(
        default_factory=dict,
        description="Deterministic 0.0–1.0 score per applicable project-information category.",
    )
    not_applicable_categories: list[str] = Field(
        default_factory=list,
        description="Conditional categories excluded from the denominator because they do not apply to this request.",
    )


class BriefOverview(BaseModel):
    title: str
    project_type: str
    summary: str


class BriefTimeline(BaseModel):
    deadline: str = TO_BE_CONFIRMED
    notes: str = TO_BE_CONFIRMED


class BriefUnresolvedDecision(BaseModel):
    id: str
    text: str
    status: Literal["unclear", "missing"]
    reason: str
    resolved: bool = False


class GeneratedBrief(BaseModel):
    """Clean, editable 10-section project brief generated from verified analysis.

    Always kept distinct from original AI findings so user edits never overwrite
    the verified source analysis.
    """

    project_overview: BriefOverview
    confirmed_requirements: list[str]
    deliverables: list[str]
    features: list[str]
    constraints: list[str]
    responsibilities: Responsibilities
    timeline: BriefTimeline
    unresolved_decisions: list[BriefUnresolvedDecision]
    client_questions: list[ClientQuestion]
    acceptance_criteria: list[str]
    checklist: list[ChecklistItem]
