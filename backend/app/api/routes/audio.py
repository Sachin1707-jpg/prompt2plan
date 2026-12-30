from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.firebase_auth import get_current_user
from app.database.models import User
from app.models.response import ErrorResponse
from app.schemas.audio import (
    AudioTranscribeResponse,
    CleanProjectRequestInput,
    CleanProjectRequestResponse,
)
from app.services.audio_service import (
    check_audio_rate_limit,
    convert_transcript_to_project_request,
    transcribe_uploaded_audio,
)

router = APIRouter(prefix="/audio", tags=["audio"])


@router.post(
    "/transcribe",
    response_model=AudioTranscribeResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe an uploaded audio recording using Gemini",
    description=(
        "Verifies Firebase authentication, validates audio extension, MIME type, "
        "magic bytes, and size limit, processes the recording via the configured "
        "Gemini model (inline base64 or Files API), returns the verbatim transcript "
        "preserving original language, and deletes temporary files immediately."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "Invalid, empty, or unsupported audio file."},
        401: {"model": ErrorResponse, "description": "Missing or invalid Firebase token."},
        413: {"model": ErrorResponse, "description": "Audio file exceeds maximum size limit."},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded."},
        502: {"model": ErrorResponse, "description": "AI provider error or invalid response."},
        503: {"model": ErrorResponse, "description": "AI model or credentials unavailable."},
        504: {"model": ErrorResponse, "description": "Transcription timed out."},
    },
)
async def transcribe_audio_endpoint(
    file: UploadFile = File(...),
    language: str | None = Form(default="auto"),
    current_user: User = Depends(get_current_user),
) -> AudioTranscribeResponse:
    return await transcribe_uploaded_audio(
        upload=file,
        language=language,
        user_key=str(current_user.id),
    )


@router.post(
    "/clean-request",
    response_model=CleanProjectRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Convert an approved transcript into a clean project request",
    description=(
        "Uses the existing Gemini client to rewrite an approved (and optionally user-edited) "
        "transcript into a faithful, readable project request without adding unmentioned details."
    ),
    responses={
        401: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
def clean_request_endpoint(
    payload: CleanProjectRequestInput,
    current_user: User = Depends(get_current_user),
) -> CleanProjectRequestResponse:
    check_audio_rate_limit(f"clean:{current_user.id}")
    return convert_transcript_to_project_request(
        transcript=payload.transcript,
        language=payload.language,
    )
