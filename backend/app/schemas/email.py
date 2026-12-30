from datetime import datetime
import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import sanitize_control_chars
from app.utils.text_utils import normalize_text

EmailDraftStatus = Literal["draft", "sent", "failed"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email_address(value: str) -> str:
    cleaned = value.strip()
    if not cleaned or len(cleaned) > 320 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid recipient email address.")
    return cleaned


class EmailProviderStatusResponse(BaseModel):
    configured: bool
    provider: Literal["gmail_api", "smtp", "mailto_fallback"]


class GmailConnectResponse(BaseModel):
    authorization_url: str


class GmailStatusResponse(BaseModel):
    oauth_configured: bool
    connected: bool
    google_email: str | None = None


class EmailDraftPayload(BaseModel):
    """Structured JSON schema requested from the AI model for drafting an email."""

    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1, max_length=10000)


class EmailGenerateRequest(BaseModel):
    conversation_id: UUID
    recipient_email: str = Field(..., min_length=3, max_length=320)
    regenerate: bool = False

    @field_validator("recipient_email")
    @classmethod
    def check_recipient(cls, value: str) -> str:
        return validate_email_address(value)


class EmailDraftUpdateRequest(BaseModel):
    recipient_email: str | None = Field(default=None, min_length=3, max_length=320)
    subject: str | None = Field(default=None, min_length=1, max_length=255)
    body: str | None = Field(default=None, min_length=1, max_length=10000)

    @field_validator("recipient_email")
    @classmethod
    def check_recipient(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_email_address(value)

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("Email subject must not be empty.")
        return cleaned[:255]

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_control_chars(value).replace("\r\n", "\n").strip()
        if not cleaned:
            raise ValueError("Email body must not be empty.")
        return cleaned


class EmailSendRequest(BaseModel):
    draft_id: UUID
    recipient_email: str = Field(..., min_length=3, max_length=320)
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1, max_length=10000)
    confirm_send: bool = Field(
        ...,
        description="Must be explicitly true to approve sending the email to the client.",
    )

    @field_validator("recipient_email")
    @classmethod
    def check_recipient(cls, value: str) -> str:
        return validate_email_address(value)

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, value: str) -> str:
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("Email subject must not be empty.")
        return cleaned[:255]

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str) -> str:
        cleaned = sanitize_control_chars(value).replace("\r\n", "\n").strip()
        if not cleaned:
            raise ValueError("Email body must not be empty.")
        return cleaned


class EmailDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    recipient_email: str
    subject: str
    body: str
    status: EmailDraftStatus
    created_at: datetime
    updated_at: datetime
    sent_at: datetime | None = None
