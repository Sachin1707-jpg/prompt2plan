from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class Prompt2PlanError(Exception):
    """Base application exception with HTTP status and error code."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "application_error",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or []


class InvalidRequestError(Prompt2PlanError):
    """Raised when a client payload violates domain validation rules."""

    def __init__(
        self,
        message: str,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            message,
            code="invalid_request",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class AIServiceError(Prompt2PlanError):
    """Base error for upstream AI provider failures."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "ai_service_error",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
            details=details,
        )


class AIAuthenticationError(AIServiceError):
    """Raised when the AI API key is missing or rejected upstream."""

    def __init__(self, message: str = "AI provider authentication failed.") -> None:
        super().__init__(
            message,
            code="ai_authentication_error",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class AIRateLimitError(AIServiceError):
    """Raised when the AI provider rate limit or quota is exceeded."""

    def __init__(
        self,
        message: str = "AI provider rate limit exceeded. Please retry shortly.",
    ) -> None:
        super().__init__(
            message,
            code="ai_rate_limit",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class AITimeoutError(AIServiceError):
    """Raised when the AI provider request times out."""

    def __init__(
        self,
        message: str = "AI analysis timed out. Please try again.",
    ) -> None:
        super().__init__(
            message,
            code="ai_timeout",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class AIModelUnavailableError(AIServiceError):
    """Raised when the configured AI model is missing, invalid, or unavailable."""

    def __init__(
        self,
        message: str = "Configured AI model is unavailable.",
    ) -> None:
        super().__init__(
            message,
            code="ai_model_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class AIOutputError(AIServiceError):
    """Raised when the AI model returns invalid or unsupported structured output."""

    def __init__(
        self,
        message: str = "AI model returned an invalid structured response.",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            message,
            code="ai_invalid_output",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


class AuthUnauthorizedError(Prompt2PlanError):
    """Raised when a Firebase ID token is missing, malformed, or invalid."""

    def __init__(
        self,
        message: str = "Authentication required. Please provide a valid Firebase ID token.",
    ) -> None:
        super().__init__(
            message,
            code="unauthorized",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class AuthUnavailableError(Prompt2PlanError):
    """Raised when Firebase Admin token verification is not configured."""

    def __init__(
        self,
        message: str = "Firebase token verification is unavailable on the server.",
    ) -> None:
        super().__init__(
            message,
            code="auth_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class ResourceNotFoundError(Prompt2PlanError):
    """Raised when a requested resource does not exist or is not owned by the caller."""

    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(
            message,
            code="not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class DatabaseUnavailableError(Prompt2PlanError):
    """Raised when the database cannot be reached or a query fails safely."""

    def __init__(
        self,
        message: str = "Database is currently unavailable. Please try again shortly.",
    ) -> None:
        super().__init__(
            message,
            code="database_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class EmailProviderNotConfiguredError(Prompt2PlanError):
    """Raised when direct email sending is requested without a backend provider."""

    def __init__(
        self,
        message: str = (
            "No backend email sending provider is configured yet. "
            "Use 'Open in Mail App' to send this draft from your email client."
        ),
    ) -> None:
        super().__init__(
            message,
            code="email_provider_not_configured",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class EmailSendError(Prompt2PlanError):
    """Raised when the configured email sending provider fails to deliver."""

    def __init__(
        self,
        message: str = "Failed to send email through the configured provider.",
    ) -> None:
        super().__init__(
            message,
            code="email_send_failed",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


class GmailConfigError(Prompt2PlanError):
    """Raised when Google OAuth / Gmail API credentials or encryption key are missing."""

    def __init__(
        self,
        message: str = "Gmail OAuth is not configured on the server.",
    ) -> None:
        super().__init__(
            message,
            code="gmail_not_configured",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class GmailAuthError(Prompt2PlanError):
    """Raised when the user's Gmail connection is missing, expired, or revoked."""

    def __init__(
        self,
        message: str = "Gmail authorization is invalid or has been revoked. Please reconnect Gmail.",
        *,
        code: str = "gmail_reauth_required",
        status_code: int = status.HTTP_401_UNAUTHORIZED,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
        )


class GmailQuotaError(Prompt2PlanError):
    """Raised when Gmail API rate limit or daily sending quota is exceeded."""

    def __init__(
        self,
        message: str = "Gmail sending limit or API rate limit reached. Please try again later.",
    ) -> None:
        super().__init__(
            message,
            code="gmail_quota_exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class ConflictError(Prompt2PlanError):
    """Raised when an action conflicts with current resource state (e.g., duplicate send)."""

    def __init__(
        self,
        message: str = "This action conflicts with the current resource state.",
    ) -> None:
        super().__init__(
            message,
            code="conflict",
            status_code=status.HTTP_409_CONFLICT,
        )


class AudioValidationError(Prompt2PlanError):
    """Raised when an uploaded audio file is empty, corrupt, or unsupported."""

    def __init__(self, message: str = "Invalid or unsupported audio file.") -> None:
        super().__init__(
            message,
            code="invalid_audio_file",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class AudioTooLargeError(Prompt2PlanError):
    """Raised when an uploaded audio file exceeds the configured size limit."""

    def __init__(self, message: str = "Audio file exceeds the maximum allowed size.") -> None:
        super().__init__(
            message,
            code="audio_file_too_large",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )


class RateLimitExceededError(Prompt2PlanError):
    """Raised when a user exceeds the allowed API request rate."""

    def __init__(
        self,
        message: str = "Too many requests. Please wait a moment and try again.",
    ) -> None:
        super().__init__(
            message,
            code="rate_limit_exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


def _error_payload(
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register consistent JSON error handlers on the FastAPI instance."""

    @app.exception_handler(Prompt2PlanError)
    async def handle_prompt2plan_error(
        _request: Request,
        exc: Prompt2PlanError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details: list[dict[str, Any]] = []
        for err in exc.errors():
            field = ".".join(str(part) for part in err.get("loc", ()) if part != "body")
            details.append(
                {
                    "field": field or "body",
                    "message": str(err.get("msg", "Invalid value.")),
                    "type": str(err.get("type", "value_error")),
                }
            )
        primary_message = details[0]["message"] if details else "Invalid request payload."
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload("validation_error", primary_message, details),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(f"http_{exc.status_code}", str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request,
        _exc: Exception,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "internal_server_error",
                "An unexpected error occurred while processing the request.",
            ),
        )
