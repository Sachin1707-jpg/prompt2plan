from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_control_chars

AudioLanguageOption = Literal["auto", "en", "hi", "hinglish", "other"]
InputSourceType = Literal["text", "audio"]


class AudioTranscriptionPayload(BaseModel):
    """Structured JSON schema requested from Gemini for audio transcription."""

    transcript: str = Field(
        ...,
        description="Verbatim transcript preserving original spoken language (Hindi, English, Hinglish, etc.).",
    )
    detected_language: str | None = Field(
        default=None,
        description="Detected primary spoken language (e.g., English, Hindi, Hinglish).",
    )
    duration_seconds: float | None = Field(
        default=None,
        ge=0,
        description="Estimated audio duration in seconds if determinable, else null.",
    )
    speech_detected: bool = Field(
        default=True,
        description="False when the recording contains only silence, music, or unintelligible noise.",
    )
    quality_notes: str | None = Field(
        default=None,
        description="Optional short warning about background noise, overlapping voices, or unclear audio.",
    )


class AudioTranscribeResponse(BaseModel):
    transcript: str
    detected_language: str | None = None
    duration_seconds: float | None = None
    speech_detected: bool = True
    quality_notes: str | None = None
    model: str
    status: Literal["completed", "no_speech"]
    filename: str
    mime_type: str
    size_bytes: int
    transfer_mode: Literal["inline", "files_api"]


class CleanRequestPayload(BaseModel):
    """Structured JSON schema requested from Gemini to clean an approved transcript."""

    clean_project_request: str = Field(
        ...,
        min_length=1,
        description="Readable, faithful client project request derived strictly from the approved transcript.",
    )


class CleanProjectRequestInput(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=25000)
    language: str | None = Field(default=None, max_length=64)

    @field_validator("transcript")
    @classmethod
    def clean_transcript(cls, value: str) -> str:
        cleaned = sanitize_control_chars(value).strip()
        if not cleaned:
            raise ValueError("Transcript must not be empty.")
        return cleaned


class CleanProjectRequestResponse(BaseModel):
    clean_project_request: str
    model: str


class AudioProvenanceMetadata(BaseModel):
    """Validated provenance stored in messages.metadata (no raw audio bytes)."""

    original_transcript: str | None = Field(default=None, max_length=30000)
    edited_transcript: str | None = Field(default=None, max_length=30000)
    approved_project_request: str | None = Field(default=None, max_length=15000)
    transcription_model: str | None = Field(default=None, max_length=120)
    detected_language: str | None = Field(default=None, max_length=80)
    audio_duration_seconds: float | None = Field(default=None, ge=0)
    audio_filename: str | None = Field(default=None, max_length=255)
    audio_mime_type: str | None = Field(default=None, max_length=80)
    transcribed_at: str | None = Field(default=None, max_length=64)
