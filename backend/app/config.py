import os

from dotenv import load_dotenv

load_dotenv()


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = int(raw)
        return value if value > 0 else default
    except ValueError:
        return default


def _parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = float(raw)
        return value if value > 0 else default
    except ValueError:
        return default


class Settings:
    """Application configuration loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "Prompt2Plan API")
    app_env: str = os.getenv("APP_ENV", "development")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    api_prefix: str = os.getenv("API_PREFIX", "/api").rstrip("/")
    max_request_length: int = _parse_int_env("MAX_REQUEST_LENGTH", 10000)
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    ]

    # Gemini AI configuration (never hardcode API key or model name)
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "").strip()
    gemini_timeout_seconds: float = _parse_float_env("GEMINI_TIMEOUT_SECONDS", 45.0)
    ai_cache_max_size: int = _parse_int_env("AI_CACHE_MAX_SIZE", 128)

    # Audio recording upload & transcription configuration
    audio_max_file_size_mb: int = _parse_int_env("AUDIO_MAX_FILE_SIZE_MB", 25)
    audio_inline_threshold_mb: int = _parse_int_env("AUDIO_INLINE_THRESHOLD_MB", 14)
    audio_timeout_seconds: float = _parse_float_env("AUDIO_TIMEOUT_SECONDS", 120.0)
    audio_rate_limit_per_minute: int = _parse_int_env("AUDIO_RATE_LIMIT_PER_MINUTE", 10)

    # Supabase PostgreSQL configuration
    database_url: str = os.getenv("DATABASE_URL", "").strip()
    db_connect_timeout_seconds: int = _parse_int_env("DB_CONNECT_TIMEOUT_SECONDS", 10)

    # Firebase Admin SDK configuration
    firebase_project_id: str = os.getenv("FIREBASE_PROJECT_ID", "").strip()
    google_application_credentials: str = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS", ""
    ).strip()

    # Optional SMTP email sending configuration (backend-only; never expose to frontend)
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = _parse_int_env("SMTP_PORT", 587)
    smtp_user: str = os.getenv("SMTP_USER", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "").strip()
    smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").strip().lower() in (
        "1",
        "true",
        "yes",
    )

    # Google OAuth 2.0 / Gmail API configuration (backend-only; never expose secrets)
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/email/oauth/callback"
    ).strip()
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")
    token_encryption_key: str = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
    oauth_state_ttl_seconds: int = _parse_int_env("OAUTH_STATE_TTL_SECONDS", 600)


settings = Settings()
