import base64
import logging
from pathlib import Path
from typing import Any

import httpx
import httpx2
from google import genai
from google.genai import _interactions_errors as interactions_errors
from google.genai import errors

from app.config import settings
from app.core.exceptions import (
    AIAuthenticationError,
    AIModelUnavailableError,
    AIOutputError,
    AIRateLimitError,
    AIServiceError,
    AITimeoutError,
)

logger = logging.getLogger(__name__)


def _redact_secret(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


class GeminiClient:
    """Thin wrapper around the official google-genai SDK with safe error mapping."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self._model = (model if model is not None else settings.gemini_model).strip()
        self._timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.gemini_timeout_seconds
        )
        self._client: genai.Client | None = None

    @property
    def model(self) -> str:
        return self._model

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise AIAuthenticationError(
                "GEMINI_API_KEY is not configured on the server."
            )
        if not self._model:
            raise AIModelUnavailableError(
                "GEMINI_MODEL is not configured on the server."
            )
        if self._client is None:
            self._client = genai.Client(
                api_key=self._api_key,
                http_options={"retry_options": {"attempts": 2}},
            )
        return self._client

    def generate_structured_json(
        self,
        *,
        prompt: str,
        system_instruction: str,
        json_schema: dict[str, Any],
    ) -> str:
        """Call Gemini Interactions API requesting strict JSON schema output."""
        client = self._get_client()

        try:
            interaction = client.interactions.create(
                model=self._model,
                input=prompt,
                system_instruction=system_instruction,
                store=False,
                timeout=self._timeout_seconds,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": json_schema,
                },
            )
        except (
            interactions_errors.APITimeoutError,
            httpx.TimeoutException,
            httpx2.TimeoutException,
            TimeoutError,
        ) as exc:
            logger.warning("Gemini request timed out after %.1fs.", self._timeout_seconds)
            raise AITimeoutError() from exc
        except (
            interactions_errors.AuthenticationError,
            interactions_errors.PermissionDeniedError,
        ) as exc:
            logger.warning("Gemini authentication/permission error.")
            raise AIAuthenticationError(
                "AI provider rejected the configured API key or permissions."
            ) from exc
        except interactions_errors.RateLimitError as exc:
            logger.warning("Gemini rate limit exceeded.")
            raise AIRateLimitError() from exc
        except interactions_errors.NotFoundError as exc:
            logger.warning("Gemini model '%s' not found or unavailable.", self._model)
            raise AIModelUnavailableError(
                f"Configured AI model '{self._model}' is unavailable or not supported."
            ) from exc
        except interactions_errors.BadRequestError as exc:
            safe_msg = _redact_secret(str(exc), self._api_key).lower()
            logger.warning("Gemini bad request error.")
            if "schema" in safe_msg or "response_format" in safe_msg or "json" in safe_msg:
                raise AIOutputError(
                    "The configured AI model rejected the structured output schema."
                ) from exc
            if "api key" in safe_msg:
                raise AIAuthenticationError(
                    "AI provider rejected the configured API key or permissions."
                ) from exc
            raise AIServiceError(
                "The AI provider rejected the analysis request."
            ) from exc
        except interactions_errors.APIStatusError as exc:
            logger.warning(
                "Gemini API status error (status=%s).",
                getattr(exc, "status_code", None),
            )
            raise AIServiceError(
                "The AI provider encountered an error while analyzing the request."
            ) from exc
        except interactions_errors.APIError as exc:
            logger.warning("Gemini API error: %s", type(exc).__name__)
            raise AIServiceError(
                "Failed to communicate with the AI provider."
            ) from exc
        except errors.APIError as exc:
            self._handle_api_error(exc)
        except Exception as exc:
            safe_msg = _redact_secret(str(exc), self._api_key)
            if "timeout" in safe_msg.lower():
                logger.warning("Gemini request timed out (transport error).")
                raise AITimeoutError() from exc
            logger.error("Unexpected Gemini client error: %s", type(exc).__name__)
            raise AIServiceError(
                "Failed to communicate with the AI provider."
            ) from exc

        output_text = getattr(interaction, "output_text", None)
        if not output_text or not isinstance(output_text, str):
            logger.warning("Gemini interaction returned no text output.")
            raise AIOutputError("AI model returned no structured text output.")
        return output_text

    def generate_structured_json_with_audio(
        self,
        *,
        file_path: str | Path,
        mime_type: str,
        prompt: str,
        system_instruction: str,
        json_schema: dict[str, Any],
        use_files_api: bool = False,
        timeout_seconds: float | None = None,
    ) -> str:
        """Process an audio file through Gemini Interactions API returning structured JSON.

        Uses inline base64 data for smaller files and the Gemini Files API for larger
        files (> `audio_inline_threshold_mb`), deleting remote uploaded files in `finally`.
        """
        client = self._get_client()
        timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.audio_timeout_seconds
        )
        path = Path(file_path)
        uploaded_file: Any = None

        try:
            if use_files_api:
                uploaded_file = client.files.upload(
                    file=str(path),
                    config={"mime_type": mime_type},
                )
                audio_block: dict[str, Any] = {
                    "type": "audio",
                    "uri": uploaded_file.uri,
                    "mime_type": getattr(uploaded_file, "mime_type", None) or mime_type,
                }
            else:
                audio_b64 = base64.b64encode(path.read_bytes()).decode("ascii")
                audio_block = {
                    "type": "audio",
                    "data": audio_b64,
                    "mime_type": mime_type,
                }

            interaction = client.interactions.create(
                model=self._model,
                input=[
                    {"type": "text", "text": prompt},
                    audio_block,
                ],
                system_instruction=system_instruction,
                store=False,
                timeout=timeout,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": json_schema,
                },
            )
        except (
            interactions_errors.APITimeoutError,
            httpx.TimeoutException,
            httpx2.TimeoutException,
            TimeoutError,
        ) as exc:
            logger.warning("Gemini audio request timed out after %.1fs.", timeout)
            raise AITimeoutError("Audio transcription timed out. Please retry with a shorter clip.") from exc
        except (
            interactions_errors.AuthenticationError,
            interactions_errors.PermissionDeniedError,
        ) as exc:
            logger.warning("Gemini authentication/permission error during audio processing.")
            raise AIAuthenticationError(
                "AI provider rejected the configured API key or permissions."
            ) from exc
        except interactions_errors.RateLimitError as exc:
            logger.warning("Gemini rate limit exceeded during audio processing.")
            raise AIRateLimitError() from exc
        except interactions_errors.NotFoundError as exc:
            logger.warning("Gemini model '%s' not found for audio request.", self._model)
            raise AIModelUnavailableError(
                f"Configured AI model '{self._model}' is unavailable or not supported for audio."
            ) from exc
        except interactions_errors.BadRequestError as exc:
            safe_msg = _redact_secret(str(exc), self._api_key).lower()
            logger.warning("Gemini bad request error during audio processing.")
            if "mime" in safe_msg or "audio" in safe_msg or "unsupported" in safe_msg or "corrupt" in safe_msg:
                raise AIOutputError(
                    "The AI model could not decode this audio recording. Please verify the file is valid and try again."
                ) from exc
            if "schema" in safe_msg or "response_format" in safe_msg or "json" in safe_msg:
                raise AIOutputError(
                    "The configured AI model rejected the transcription output schema."
                ) from exc
            raise AIServiceError(
                "The AI provider rejected the audio transcription request."
            ) from exc
        except interactions_errors.APIStatusError as exc:
            logger.warning(
                "Gemini API status error during audio processing (status=%s).",
                getattr(exc, "status_code", None),
            )
            raise AIServiceError(
                "The AI provider encountered an error while processing the audio."
            ) from exc
        except interactions_errors.APIError as exc:
            logger.warning("Gemini API error during audio processing: %s", type(exc).__name__)
            raise AIServiceError(
                "Failed to communicate with the AI provider for transcription."
            ) from exc
        except errors.APIError as exc:
            self._handle_api_error(exc)
        except Exception as exc:
            safe_msg = _redact_secret(str(exc), self._api_key)
            if "timeout" in safe_msg.lower():
                logger.warning("Gemini audio request timed out (transport error).")
                raise AITimeoutError("Audio transcription timed out. Please try again.") from exc
            logger.error("Unexpected Gemini audio error: %s", type(exc).__name__)
            raise AIServiceError(
                "Failed to process audio with the AI provider."
            ) from exc
        finally:
            if uploaded_file is not None and getattr(uploaded_file, "name", None):
                try:
                    client.files.delete(name=uploaded_file.name)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Failed to delete remote Gemini audio file (%s).",
                        type(cleanup_exc).__name__,
                    )

        output_text = getattr(interaction, "output_text", None)
        if not output_text or not isinstance(output_text, str):
            logger.warning("Gemini audio interaction returned no text output.")
            raise AIOutputError("AI model returned an empty transcription response.")
        return output_text

    def _handle_api_error(self, exc: errors.APIError) -> None:
        code = getattr(exc, "code", None)
        safe_message = _redact_secret(str(getattr(exc, "message", "")), self._api_key)
        lower_msg = safe_message.lower()

        logger.warning(
            "Gemini API error (status=%s, api_status=%s).",
            code,
            getattr(exc, "status", None),
        )

        if code in (401, 403) or "api key" in lower_msg or "unauthenticated" in lower_msg:
            raise AIAuthenticationError(
                "AI provider rejected the configured API key or permissions."
            ) from exc

        if code == 429 or "rate limit" in lower_msg or "quota" in lower_msg or "resource_exhausted" in lower_msg:
            raise AIRateLimitError() from exc

        if code == 404 or ("model" in lower_msg and ("not found" in lower_msg or "unavailable" in lower_msg or "unsupported" in lower_msg)):
            raise AIModelUnavailableError(
                f"Configured AI model '{self._model}' is unavailable or not supported."
            ) from exc

        if code in (408, 504) or "deadline" in lower_msg or "timeout" in lower_msg:
            raise AITimeoutError() from exc

        if code == 400 and ("schema" in lower_msg or "response_format" in lower_msg or "json" in lower_msg):
            raise AIOutputError(
                "The configured AI model rejected the structured output schema."
            ) from exc

        raise AIServiceError(
            "The AI provider encountered an error while analyzing the request."
        ) from exc
