from datetime import datetime, timezone
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import DatabaseUnavailableError, ResourceNotFoundError
from app.database.models import Conversation, Message, User
from app.models.response import AnalyzeResponse
from app.schemas.conversation import ConversationResponse, MessageResponse

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def derive_conversation_title(text: str, *, fallback: str = "New Project Analysis") -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return fallback
    return cleaned if len(cleaned) <= 72 else f"{cleaned[:69].rstrip()}..."


def _to_conversation_response(conversation: Conversation) -> ConversationResponse:
    messages = list(conversation.messages or [])
    last_preview: str | None = None
    latest_analysis: AnalyzeResponse | None = None

    if messages:
        last_msg = messages[-1]
        snippet = " ".join(last_msg.content.split()).strip()
        last_preview = snippet if len(snippet) <= 140 else f"{snippet[:137].rstrip()}..."

        for msg in reversed(messages):
            if msg.role == "assistant" and isinstance(msg.message_metadata, dict):
                try:
                    latest_analysis = AnalyzeResponse.model_validate(msg.message_metadata)
                    break
                except Exception:
                    continue

    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=len(messages),
        last_message_preview=last_preview,
        latest_analysis=latest_analysis,
    )


def get_owned_conversation(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    load_messages: bool = False,
) -> Conversation:
    """Fetch a conversation only if it belongs to `user`; otherwise raise 404."""
    try:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
        if load_messages:
            stmt = stmt.options(selectinload(Conversation.messages))
        conversation = db.execute(stmt).scalar_one_or_none()
    except SQLAlchemyError as exc:
        logger.warning("Database error fetching conversation (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    if conversation is None:
        raise ResourceNotFoundError("Conversation not found.")
    return conversation


def create_conversation(
    db: Session,
    *,
    user: User,
    title: str = "New Project Analysis",
) -> Conversation:
    now = _utcnow()
    conversation = Conversation(
        user_id=user.id,
        title=title.strip()[:255] or "New Project Analysis",
        created_at=now,
        updated_at=now,
    )
    try:
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error creating conversation (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def list_user_conversations(db: Session, *, user: User) -> list[ConversationResponse]:
    try:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .options(selectinload(Conversation.messages))
            .order_by(desc(Conversation.updated_at))
        )
        conversations = db.execute(stmt).scalars().all()
        return [_to_conversation_response(c) for c in conversations]
    except SQLAlchemyError as exc:
        logger.warning("Database error listing conversations (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def list_conversation_messages(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> tuple[ConversationResponse, list[MessageResponse]]:
    conversation = get_owned_conversation(
        db,
        user=user,
        conversation_id=conversation_id,
        load_messages=True,
    )
    messages = [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,  # type: ignore[arg-type]
            content=m.content,
            metadata=m.message_metadata,
            created_at=m.created_at,
        )
        for m in conversation.messages
    ]
    return _to_conversation_response(conversation), messages


def add_message(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    role: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> Message:
    conversation = get_owned_conversation(db, user=user, conversation_id=conversation_id)
    now = _utcnow()
    msg = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
        message_metadata=metadata,
        created_at=now,
    )
    conversation.updated_at = now
    try:
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error saving message (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def rename_conversation(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    title: str,
) -> ConversationResponse:
    conversation = get_owned_conversation(
        db,
        user=user,
        conversation_id=conversation_id,
        load_messages=True,
    )
    conversation.title = title.strip()[:255]
    conversation.updated_at = _utcnow()
    try:
        db.commit()
        db.refresh(conversation)
        return _to_conversation_response(conversation)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error renaming conversation (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def delete_conversation(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> None:
    conversation = get_owned_conversation(db, user=user, conversation_id=conversation_id)
    try:
        db.delete(conversation)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error deleting conversation (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def persist_analysis_turn(
    db: Session,
    *,
    user: User,
    project_request: str,
    analysis: AnalyzeResponse,
    conversation_id: UUID | None = None,
    input_source: str = "text",
    audio_metadata: dict[str, Any] | None = None,
) -> tuple[Conversation, Message, Message]:
    """Atomically persist user request and verified assistant analysis.

    Called ONLY after AI analysis succeeds so fake or failed responses are never saved.
    """
    now = _utcnow()
    is_new_conversation = conversation_id is None
    if conversation_id is not None:
        conversation = get_owned_conversation(
            db,
            user=user,
            conversation_id=conversation_id,
            load_messages=True,
        )
    else:
        initial_title = analysis.summary.title.strip() or derive_conversation_title(
            project_request
        )
        conversation = Conversation(
            user_id=user.id,
            title=initial_title[:255],
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        db.flush()

    user_message_meta: dict[str, Any] | None = None
    if input_source == "audio" or audio_metadata is not None:
        user_message_meta = {
            "input_source": input_source,
            **(audio_metadata or {}),
        }

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        input_source=input_source if input_source in ("text", "audio") else "text",
        content=project_request,
        message_metadata=user_message_meta,
        created_at=now,
    )
    assistant_content = (
        analysis.summary.overview.strip()
        or f"Completed analysis for {analysis.summary.title}."
    )
    assistant_metadata = analysis.model_dump(mode="json")
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=assistant_content,
        message_metadata=assistant_metadata,
        created_at=_utcnow(),
    )

    if not is_new_conversation and conversation.title == "New Project Analysis":
        conversation.title = (
            analysis.summary.title.strip()[:255]
            or derive_conversation_title(project_request)
        )
    conversation.updated_at = assistant_message.created_at

    try:
        db.add(user_message)
        db.add(assistant_message)
        db.commit()
        db.refresh(conversation)
        db.refresh(user_message)
        db.refresh(assistant_message)
        return conversation, user_message, assistant_message
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error persisting analysis turn (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc
