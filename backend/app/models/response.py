from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import (
    ChecklistItem,
    ClientQuestion,
    CompletenessScore,
    GeneratedBrief,
    ProjectSummary,
    Requirement,
    Responsibilities,
    ScopeRisk,
    VagueTerm,
)


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class AnalyzeResponse(BaseModel):
    """Structured project brief analysis returned by POST /api/analyze."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "original_request": "Build a modern e-commerce website with login and payment functionality.",
                "summary": {
                    "title": "E-Commerce Website Brief",
                    "project_type": "E-Commerce",
                    "overview": "Structured baseline brief derived from the submitted request.",
                    "readiness": "needs_clarification",
                },
                "requirements": [
                    {
                        "id": "req-001",
                        "text": "E-commerce website / storefront",
                        "category": "Core Product",
                        "status": "confirmed",
                        "evidence": "e-commerce website",
                        "reason": "Explicitly stated in the original project request.",
                    },
                ],
                "vague_terms": [],
                "deliverables": ["Responsive e-commerce storefront"],
                "responsibilities": {"client": [], "team": []},
                "constraints": [],
                "questions": [],
                "checklist": [],
                "completeness": {
                    "score": 45,
                    "level": "medium",
                    "confirmed_count": 1,
                    "unclear_count": 0,
                    "missing_count": 0,
                    "notes": "Evaluated across applicable categories.",
                },
                "scope_risks": [],
            }
        }
    )

    original_request: str
    summary: ProjectSummary
    requirements: list[Requirement]
    vague_terms: list[VagueTerm]
    deliverables: list[str]
    responsibilities: Responsibilities
    constraints: list[str]
    questions: list[ClientQuestion]
    checklist: list[ChecklistItem]
    completeness: CompletenessScore
    scope_risks: list[ScopeRisk]
    generated_brief: GeneratedBrief | None = None
    conversation_id: UUID | None = None
    conversation_title: str | None = None
    user_message_id: UUID | None = None
    assistant_message_id: UUID | None = None
