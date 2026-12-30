from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.core.firebase_auth import get_current_user
from app.database.models import User
from app.database.session import get_db
from app.models.response import ErrorResponse
from app.schemas.email import (
    EmailDraftResponse,
    EmailDraftUpdateRequest,
    EmailGenerateRequest,
    EmailProviderStatusResponse,
    EmailSendRequest,
    GmailConnectResponse,
    GmailStatusResponse,
)
from app.services.email_service import (
    generate_client_email_draft,
    list_conversation_email_drafts,
    send_approved_email_draft,
    update_email_draft,
)
from app.services.gmail_oauth_service import (
    create_authorization_url,
    disconnect_gmail,
    get_user_gmail_connection,
    handle_oauth_callback,
    is_google_oauth_configured,
)

router = APIRouter(prefix="/email", tags=["email"])


@router.get(
    "/status",
    response_model=EmailProviderStatusResponse,
    summary="Check email sending provider availability for the authenticated user",
)
def email_provider_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailProviderStatusResponse:
    connection = get_user_gmail_connection(db, user=current_user)
    if connection is not None and is_google_oauth_configured():
        return EmailProviderStatusResponse(configured=True, provider="gmail_api")
    return EmailProviderStatusResponse(configured=False, provider="mailto_fallback")


@router.get(
    "/oauth/connect",
    response_model=GmailConnectResponse,
    summary="Start Google OAuth 2.0 authorization for Gmail sending",
    responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
def oauth_connect_endpoint(
    redirect_path: str = Query(default="/dashboard/new"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailConnectResponse:
    auth_url = create_authorization_url(
        db,
        user=current_user,
        redirect_path=redirect_path,
    )
    return GmailConnectResponse(authorization_url=auth_url)


@router.get(
    "/oauth/callback",
    summary="Google OAuth 2.0 callback handler",
    include_in_schema=True,
)
def oauth_callback_endpoint(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    _connection, redirect_path, error_code = handle_oauth_callback(
        db,
        code=code,
        state=state,
        oauth_error=error,
    )
    if error_code:
        query = urlencode({"gmail": "error", "reason": error_code})
    else:
        query = urlencode({"gmail": "connected"})
    return RedirectResponse(
        url=f"{settings.frontend_url}{redirect_path}?{query}",
        status_code=status.HTTP_302_FOUND,
    )


@router.get(
    "/oauth/status",
    response_model=GmailStatusResponse,
    summary="Get authenticated user's Gmail OAuth connection status",
    responses={401: {"model": ErrorResponse}},
)
def oauth_status_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailStatusResponse:
    connection = get_user_gmail_connection(db, user=current_user)
    return GmailStatusResponse(
        oauth_configured=is_google_oauth_configured(),
        connected=connection is not None,
        google_email=connection.google_email if connection is not None else None,
    )


@router.delete(
    "/oauth/disconnect",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect authenticated user's Gmail account and delete stored tokens",
    responses={401: {"model": ErrorResponse}},
)
def oauth_disconnect_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    disconnect_gmail(db, user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/drafts/{conversation_id}",
    response_model=list[EmailDraftResponse],
    summary="List saved email drafts for an owned conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def get_conversation_drafts_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmailDraftResponse]:
    drafts = list_conversation_email_drafts(
        db, user=current_user, conversation_id=conversation_id
    )
    return [EmailDraftResponse.model_validate(d) for d in drafts]


@router.post(
    "/generate",
    response_model=EmailDraftResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a client clarification email draft from verified analysis",
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
def generate_email_endpoint(
    payload: EmailGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailDraftResponse:
    draft = generate_client_email_draft(
        db,
        user=current_user,
        conversation_id=payload.conversation_id,
        recipient_email=payload.recipient_email,
        regenerate=payload.regenerate,
    )
    return EmailDraftResponse.model_validate(draft)


@router.patch(
    "/drafts/{draft_id}",
    response_model=EmailDraftResponse,
    summary="Save user edits to an owned email draft",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def update_email_draft_endpoint(
    draft_id: UUID,
    payload: EmailDraftUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailDraftResponse:
    draft = update_email_draft(
        db,
        user=current_user,
        draft_id=draft_id,
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        body=payload.body,
    )
    return EmailDraftResponse.model_validate(draft)


@router.post(
    "/send",
    response_model=EmailDraftResponse,
    summary="Send an explicitly approved email draft via the user's connected Gmail account",
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def send_email_endpoint(
    payload: EmailSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailDraftResponse:
    draft = send_approved_email_draft(
        db,
        user=current_user,
        draft_id=payload.draft_id,
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        body=payload.body,
        confirm_send=payload.confirm_send,
    )
    return EmailDraftResponse.model_validate(draft)
