from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.firebase_auth import get_current_user
from app.database.models import User
from app.database.session import get_db
from app.models.response import ErrorResponse
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationRenameRequest,
    ConversationResponse,
    MessageCreateRequest,
    MessageResponse,
    UserProfileResponse,
)
from app.services.conversation_service import (
    add_message,
    create_conversation,
    delete_conversation,
    list_conversation_messages,
    list_user_conversations,
    rename_conversation,
)

router = APIRouter(tags=["conversations"])


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    return UserProfileResponse.model_validate(current_user)


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation",
    responses={401: {"model": ErrorResponse}},
)
def create_conversation_endpoint(
    payload: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationResponse:
    conversation = create_conversation(db, user=current_user, title=payload.title)
    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=0,
        last_message_preview=None,
        latest_analysis=None,
    )


@router.get(
    "/conversations",
    response_model=list[ConversationResponse],
    summary="List authenticated user's conversations",
    responses={401: {"model": ErrorResponse}},
)
def list_conversations_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationResponse]:
    return list_user_conversations(db, user=current_user)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationDetailResponse,
    summary="Get messages for an owned conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def get_messages_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    conversation, messages = list_conversation_messages(
        db, user=current_user, conversation_id=conversation_id
    )
    return ConversationDetailResponse(conversation=conversation, messages=messages)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a message in an owned conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def create_message_endpoint(
    conversation_id: UUID,
    payload: MessageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    msg = add_message(
        db,
        user=current_user,
        conversation_id=conversation_id,
        role=payload.role,
        content=payload.content,
        metadata=payload.metadata,
    )
    return MessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,  # type: ignore[arg-type]
        content=msg.content,
        metadata=msg.message_metadata,
        created_at=msg.created_at,
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Rename an owned conversation",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def rename_conversation_endpoint(
    conversation_id: UUID,
    payload: ConversationRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationResponse:
    return rename_conversation(
        db,
        user=current_user,
        conversation_id=conversation_id,
        title=payload.title,
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned conversation and its messages",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def delete_conversation_endpoint(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_conversation(db, user=current_user, conversation_id=conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
