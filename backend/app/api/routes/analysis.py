from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.firebase_auth import get_current_user
from app.database.models import User
from app.database.session import get_db
from app.models.request import AnalyzeRequest
from app.models.response import AnalyzeResponse, ErrorResponse
from app.schemas.analysis import GeneratedBrief
from app.services.brief_service import build_analysis_response, generate_project_brief
from app.services.conversation_service import (
    get_owned_conversation,
    persist_analysis_turn,
)

router = APIRouter(tags=["analysis"])


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    status_code=status.HTTP_200_OK,
    summary="Analyze a client project request and persist to conversation",
    description=(
        "Verifies the Firebase ID token, validates ownership of `conversation_id` "
        "(or creates a new conversation), runs live AI analysis and verification, "
        "and atomically saves the user message and assistant response to PostgreSQL."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid request payload.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Missing or invalid Firebase authentication token.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Specified conversation was not found for this user.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Validation error (empty, whitespace-only, or overly long input).",
        },
        status.HTTP_429_TOO_MANY_REQUESTS: {
            "model": ErrorResponse,
            "description": "AI provider rate limit exceeded.",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponse,
            "description": "AI provider error or invalid structured output.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "AI, auth verification, or database unavailable.",
        },
        status.HTTP_504_GATEWAY_TIMEOUT: {
            "model": ErrorResponse,
            "description": "AI provider request timed out.",
        },
    },
)
def analyze_request(
    payload: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyzeResponse:
    """Run verified AI analysis and save user/assistant messages atomically."""
    # Verify ownership BEFORE spending an AI call if continuing a conversation.
    if payload.conversation_id is not None:
        get_owned_conversation(
            db,
            user=current_user,
            conversation_id=payload.conversation_id,
        )

    analysis = build_analysis_response(payload.project_request)

    # Persist ONLY after AI analysis succeeds so failed runs never store fake output.
    conversation, user_msg, assistant_msg = persist_analysis_turn(
        db,
        user=current_user,
        project_request=payload.project_request,
        analysis=analysis,
        conversation_id=payload.conversation_id,
        input_source=payload.input_source,
        audio_metadata=(
            payload.audio_metadata.model_dump(mode="json", exclude_none=True)
            if payload.audio_metadata is not None
            else None
        ),
    )

    return analysis.model_copy(
        update={
            "conversation_id": conversation.id,
            "conversation_title": conversation.title,
            "user_message_id": user_msg.id,
            "assistant_message_id": assistant_msg.id,
        }
    )


@router.post(
    "/brief/generate",
    response_model=GeneratedBrief,
    status_code=status.HTTP_200_OK,
    summary="Generate an editable project brief from verified analysis",
    description=(
        "Builds a clean 10-section editable project brief strictly from verified "
        "confirmed findings, keeping unclear/missing items separated and marking "
        "unspecified fields as 'To be confirmed'."
    ),
)
def generate_brief_endpoint(analysis: AnalyzeResponse) -> GeneratedBrief:
    """Generate a fresh editable brief from a verified AnalyzeResponse."""
    return generate_project_brief(analysis)
