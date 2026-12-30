from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import settings
from app.core.security import sanitize_control_chars
from app.models.response import AnalyzeResponse
from app.utils.text_utils import normalize_text


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Project Analysis", min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("title must not be empty.")
        return cleaned[:255]


class ConversationRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("title must not be empty.")
        return cleaned[:255]


class MessageCreateRequest(BaseModel):
    role: Literal["user", "assistant"] = "user"
    content: str = Field(..., min_length=1, max_length=settings.max_request_length)
    metadata: dict[str, Any] | None = None

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("content must not be empty.")
        return cleaned


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant"]
    content: str
    metadata: dict[str, Any] | None = None
    created_at: datetime


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    last_message_preview: str | None = None
    latest_analysis: AnalyzeResponse | None = None


class ConversationDetailResponse(BaseModel):
    conversation: ConversationResponse
    messages: list[MessageResponse]


class DatabaseHealthResponse(BaseModel):
    status: Literal["ok", "error"]
    database: Literal["reachable", "unreachable"]


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    firebase_uid: str
    email: str | None = None
    name: str | None = None
    profile_picture: str | None = None
    created_at: datetime
    updated_at: datetime
