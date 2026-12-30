from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import settings
from app.core.security import sanitize_control_chars
from app.schemas.audio import AudioProvenanceMetadata, InputSourceType
from app.utils.text_utils import normalize_text


class AnalyzeRequest(BaseModel):
    """Input payload for POST /api/analyze."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_request": (
                    "Build a modern e-commerce website with login and payment functionality."
                )
            }
        }
    )

    project_request: str = Field(
        ...,
        description="Unstructured client project request to analyze into a structured brief.",
        min_length=1,
        max_length=settings.max_request_length,
    )
    conversation_id: UUID | None = Field(
        default=None,
        description="Optional existing conversation ID owned by the authenticated user.",
    )
    input_source: InputSourceType = Field(
        default="text",
        description="Whether this project request originated from pasted text or transcribed audio.",
    )
    audio_metadata: AudioProvenanceMetadata | None = Field(
        default=None,
        description="Optional transcription provenance metadata when input_source is 'audio'.",
    )

    @field_validator("project_request")
    @classmethod
    def validate_non_empty_request(cls, value: str) -> str:
        cleaned = normalize_text(sanitize_control_chars(value))
        if not cleaned:
            raise ValueError("project_request must not be empty or whitespace only.")
        if len(cleaned) > settings.max_request_length:
            raise ValueError(
                f"project_request must not exceed {settings.max_request_length} characters."
            )
        return cleaned
