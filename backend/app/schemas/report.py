from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ChecklistTaskStatus = Literal["pending", "in_progress", "completed", "blocked"]
TaskPriority = Literal["high", "medium", "low"]
DecisionStatus = Literal["confirmed", "unresolved"]
ClarificationStatus = Literal[
    "unanswered", "answered", "needs_more_info", "pending_approval"
]
RequirementClassification = Literal["confirmed", "unclear", "missing"]
RiskType = Literal["identified", "possible"]

TBC = "To Be Confirmed"


class ReportConfirmedItem(BaseModel):
    id: str
    title: str
    category: str
    evidence: str | None = None
    source: str
    description: str


class ReportUnclearItem(BaseModel):
    id: str
    title: str
    category: str
    what_is_unclear: str
    evidence: str | None = None
    resolution_question: str


class ReportMissingItem(BaseModel):
    id: str
    topic: str
    category: str
    reason: str
    priority: TaskPriority


class ReportWorkItem(BaseModel):
    id: str
    title: str
    category: str
    status: str
    source: str | None = None


class ReportDecisionItem(BaseModel):
    id: UUID | None = None
    source_key: str
    topic: str
    statement: str
    status: DecisionStatus
    evidence: str | None = None
    decided_by: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)
    updated_at: datetime | None = None


class ConversationAnalysisSection(BaseModel):
    total_messages: int
    user_messages: int
    assistant_messages: int
    original_request: str
    conversation_highlights: list[str]
    confirmed_requirements: list[ReportConfirmedItem]
    unclear_requirements: list[ReportUnclearItem]
    missing_information: list[ReportMissingItem]
    completed_work: list[ReportWorkItem]
    pending_work: list[ReportWorkItem]
    confirmed_decisions: list[ReportDecisionItem]
    unresolved_decisions: list[ReportDecisionItem]


class ProjectOverviewSection(BaseModel):
    project_name: str
    project_type: str
    description: str
    problem_statement: str
    objectives: list[str]
    target_users: list[str]
    main_functionalities: list[str]
    user_roles: list[str]
    project_modules: list[str]
    expected_deliverables: list[str]
    technical_requirements: list[str]
    constraints: list[str]
    dependencies: list[str]
    assumptions: list[str]
    out_of_scope_items: list[str]


class RequirementBreakdownRow(BaseModel):
    id: str
    name: str
    description: str
    category: str
    priority: TaskPriority
    status: RequirementClassification
    evidence: str
    remaining_clarification: str


class ProjectScopeSection(BaseModel):
    must_be_built: list[str]
    explicitly_included: list[str]
    explicitly_excluded: list[str]
    needs_client_approval: list[str]
    not_yet_decided: list[str]
    confirmed_scope: list[str]
    proposed_scope: list[str]


class RoadmapTask(BaseModel):
    task_id: str
    phase: str
    name: str
    description: str
    priority: TaskPriority
    dependencies: list[str]
    status: ChecklistTaskStatus
    timeline: str = TBC
    expected_output: str
    completion_criteria: str


class DevelopmentRoadmapSection(BaseModel):
    timeline_status: str = TBC
    phases: list[str]
    tasks: list[RoadmapTask]


class ChecklistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_key: str
    title: str
    description: str | None = None
    category: str
    phase: str
    priority: TaskPriority
    status: ChecklistTaskStatus
    completion_source: str | None = None
    sort_order: int
    updated_at: datetime


class ChecklistProgress(BaseModel):
    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    pending_tasks: int
    blocked_tasks: int
    completion_percentage: float


class ChecklistSection(BaseModel):
    progress: ChecklistProgress
    items: list[ChecklistItemResponse]


class ClarificationItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question_id: str
    question_text: str
    category: str
    priority: TaskPriority
    status: ClarificationStatus
    answer_text: str | None = None
    source: str | None = None
    updated_at: datetime


class ClientClarificationSection(BaseModel):
    answered: list[ClarificationItemResponse]
    unanswered: list[ClarificationItemResponse]
    needs_more_info: list[ClarificationItemResponse]
    pending_approval: list[ClarificationItemResponse]
    email_communications_summary: list[str]


class ReportRiskItem(BaseModel):
    id: str
    risk_type: RiskType
    description: str
    why_it_matters: str
    potential_impact: str
    priority: TaskPriority
    suggested_mitigation: str


class RiskDependencySection(BaseModel):
    identified_risks: list[ReportRiskItem]
    possible_risks: list[ReportRiskItem]
    dependencies: list[str]


class FinalProjectBriefSection(BaseModel):
    project_overview: str
    objectives: list[str]
    confirmed_scope: list[str]
    features: list[str]
    modules: list[str]
    deliverables: list[str]
    technical_requirements: list[str]
    constraints: list[str]
    acceptance_criteria: list[str]
    unresolved_decisions: list[str]
    timeline: str = TBC
    responsibilities_client: list[str]
    responsibilities_team: list[str]


class ProjectReportPayload(BaseModel):
    project_name: str
    generated_at: datetime
    version: int
    readiness: str
    completeness_score: int | None = None
    completeness_notes: str | None = None
    conversation_analysis: ConversationAnalysisSection
    project_overview: ProjectOverviewSection
    requirements_breakdown: list[RequirementBreakdownRow]
    project_scope: ProjectScopeSection
    development_roadmap: DevelopmentRoadmapSection
    checklist: ChecklistSection
    client_clarification: ClientClarificationSection
    risks_and_dependencies: RiskDependencySection
    final_project_brief: FinalProjectBriefSection
    next_actions: list[str]
    data_warnings: list[str] = Field(default_factory=list)


class ProjectReportResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    version: int
    title: str
    source_message_count: int
    created_at: datetime
    updated_at: datetime
    report: ProjectReportPayload


class ProjectReportVersionSummary(BaseModel):
    id: UUID
    version: int
    title: str
    source_message_count: int
    created_at: datetime


class GenerateReportRequest(BaseModel):
    include_ai_note: bool = False


class UpdateChecklistItemRequest(BaseModel):
    status: ChecklistTaskStatus | None = None
    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority | None = None
    completion_source: str | None = Field(default=None, max_length=255)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Task title must not be empty.")
        return cleaned


class CreateChecklistItemRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="General", min_length=1, max_length=100)
    phase: str = Field(default="Requirement Finalization", min_length=1, max_length=120)
    priority: TaskPriority = "medium"

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Task title must not be empty.")
        return cleaned


class UpdateClarificationAnswerRequest(BaseModel):
    answer_text: str | None = Field(default=None, max_length=4000)
    status: ClarificationStatus | None = None
    source: str | None = Field(default="Manual entry", max_length=120)


class UpdateDecisionRequest(BaseModel):
    statement: str | None = Field(default=None, min_length=1, max_length=3000)
    status: DecisionStatus | None = None
    evidence: str | None = Field(default=None, max_length=2000)
    decided_by: str | None = Field(default=None, max_length=120)
