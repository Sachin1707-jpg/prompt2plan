import re
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.firebase_auth import get_current_user
from app.database.models import User
from app.database.session import get_db
from app.models.response import ErrorResponse
from app.schemas.report import (
    ChecklistItemResponse,
    ClarificationItemResponse,
    CreateChecklistItemRequest,
    ProjectReportResponse,
    ProjectReportVersionSummary,
    ReportDecisionItem,
    UpdateChecklistItemRequest,
    UpdateClarificationAnswerRequest,
    UpdateDecisionRequest,
)
from app.services.pdf_service import render_project_report_pdf
from app.services.report_service import (
    create_checklist_item,
    generate_project_report,
    get_latest_project_report,
    get_project_report_by_id,
    list_project_report_versions,
    update_checklist_item,
    update_clarification_answer,
    update_decision,
)

router = APIRouter(prefix="/reports", tags=["reports"])


def _safe_filename(title: str, version: int) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
    slug = slug[:60] or "project-report"
    return f"{slug}-v{version}.pdf"


@router.post(
    "/conversations/{conversation_id}/generate",
    response_model=ProjectReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and save a new versioned final project report",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def generate_report_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectReportResponse:
    return generate_project_report(db, user=current_user, conversation_id=conversation_id)


@router.get(
    "/conversations/{conversation_id}/latest",
    response_model=ProjectReportResponse,
    summary="Fetch the latest saved project report with live checklist/decision statuses",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def get_latest_report_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectReportResponse:
    return get_latest_project_report(db, user=current_user, conversation_id=conversation_id)


@router.get(
    "/conversations/{conversation_id}/versions",
    response_model=list[ProjectReportVersionSummary],
    summary="List saved report versions for an owned conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def list_report_versions_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectReportVersionSummary]:
    return list_project_report_versions(
        db, user=current_user, conversation_id=conversation_id
    )


@router.get(
    "/{report_id}",
    response_model=ProjectReportResponse,
    summary="Fetch a specific versioned project report owned by the authenticated user",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def get_report_by_id_endpoint(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectReportResponse:
    return get_project_report_by_id(db, user=current_user, report_id=report_id)


@router.get(
    "/{report_id}/pdf",
    summary="Download the complete project report as a multi-page PDF",
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
def download_report_pdf_endpoint(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    report_resp = get_project_report_by_id(db, user=current_user, report_id=report_id)
    pdf_bytes = render_project_report_pdf(report_resp.report)
    filename = _safe_filename(report_resp.title, report_resp.version)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.post(
    "/conversations/{conversation_id}/checklist",
    response_model=ChecklistItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a manual checklist item to a project conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def create_checklist_item_endpoint(
    conversation_id: UUID,
    payload: CreateChecklistItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChecklistItemResponse:
    return create_checklist_item(
        db,
        user=current_user,
        conversation_id=conversation_id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        phase=payload.phase,
        priority=payload.priority,
    )


@router.patch(
    "/checklist/{item_id}",
    response_model=ChecklistItemResponse,
    summary="Update a checklist item's status or details in PostgreSQL",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def update_checklist_item_endpoint(
    item_id: UUID,
    payload: UpdateChecklistItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChecklistItemResponse:
    return update_checklist_item(
        db,
        user=current_user,
        item_id=item_id,
        status=payload.status,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        completion_source=payload.completion_source,
    )


@router.patch(
    "/clarifications/{clarification_id}",
    response_model=ClarificationItemResponse,
    summary="Save or edit a client clarification answer",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def update_clarification_endpoint(
    clarification_id: UUID,
    payload: UpdateClarificationAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClarificationItemResponse:
    return update_clarification_answer(
        db,
        user=current_user,
        clarification_id=clarification_id,
        answer_text=payload.answer_text,
        status=payload.status,
        source=payload.source,
    )


@router.patch(
    "/decisions/{decision_id}",
    response_model=ReportDecisionItem,
    summary="Update a project decision and append to its history",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def update_decision_endpoint(
    decision_id: UUID,
    payload: UpdateDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportDecisionItem:
    return update_decision(
        db,
        user=current_user,
        decision_id=decision_id,
        statement=payload.statement,
        status=payload.status,
        evidence=payload.evidence,
        decided_by=payload.decided_by,
    )
