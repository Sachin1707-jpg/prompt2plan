import logging

from pydantic import BaseModel, ValidationError

from app.core.exceptions import AIOutputError
from app.models.response import AnalyzeResponse
from app.schemas.analysis import (
    ChecklistItem,
    ClientQuestion,
    CompletenessScore,
    ProjectSummary,
    Requirement,
    Responsibilities,
    ScopeRisk,
    VagueTerm,
)
from app.verification import (
    analyze_scope_risks,
    calculate_completeness,
    verify_and_normalize_requirements,
    verify_vague_terms,
)

logger = logging.getLogger(__name__)


class AIAnalysisPayload(BaseModel):
    """Structured JSON schema requested from the AI model.

    `original_request` is intentionally omitted here so the server always preserves
    the exact validated user input instead of asking the model to echo it.
    """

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


def parse_and_validate_ai_output(
    raw_output: str | None,
    original_request: str,
) -> AnalyzeResponse:
    """Parse JSON from the model and run the independent verification pipeline."""
    if not raw_output or not raw_output.strip():
        raise AIOutputError("AI model returned an empty response.")

    try:
        payload = AIAnalysisPayload.model_validate_json(raw_output)
    except ValidationError as exc:
        logger.warning(
            "AI structured output failed Pydantic validation (%d errors).",
            exc.error_count(),
        )
        details = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "message": str(err.get("msg", "Invalid field.")),
            }
            for err in exc.errors()[:10]
        ]
        raise AIOutputError(
            "AI model returned JSON that did not match the expected Prompt2Plan schema.",
            details=details,
        ) from exc

    # 1. Verify requirements, verbatim evidence, unique IDs, and canonical categories.
    verified_requirements, report = verify_and_normalize_requirements(
        payload.requirements,
        original_request,
    )
    if not report.is_valid:
        logger.info(
            "Verification layer resolved %d requirement issue(s).",
            len(report.issues),
        )

    # 2. Verify vague term quotes verbatim.
    verified_vague_terms = verify_vague_terms(payload.vague_terms, original_request)

    # 3. Reset checklist completion state (all items start unchecked).
    normalized_checklist = [
        item.model_copy(update={"completed": False}) for item in payload.checklist
    ]

    # 4. Merge grounded deterministic scope risks without duplicating AI risks.
    scope_risks = analyze_scope_risks(
        original_request=original_request,
        requirements=verified_requirements,
        deliverables=payload.deliverables,
        responsibilities=payload.responsibilities,
        vague_terms=verified_vague_terms,
        existing_risks=payload.scope_risks,
    )

    # 5. Compute deterministic completeness score (caps conflicting requests honestly).
    completeness = calculate_completeness(
        original_request=original_request,
        summary=payload.summary,
        requirements=verified_requirements,
        deliverables=payload.deliverables,
        responsibilities=payload.responsibilities,
        constraints=payload.constraints,
        scope_risks=scope_risks,
    )

    return AnalyzeResponse(
        original_request=original_request,
        summary=payload.summary,
        requirements=verified_requirements,
        vague_terms=verified_vague_terms,
        deliverables=payload.deliverables,
        responsibilities=payload.responsibilities,
        constraints=payload.constraints,
        questions=payload.questions,
        checklist=normalized_checklist,
        completeness=completeness,
        scope_risks=scope_risks,
    )
