from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.analysis import router as analysis_router
from app.api.routes.audio import router as audio_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.email import router as email_router
from app.api.routes.health import router as health_router
from app.api.routes.reports import router as reports_router
from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.security import SecurityHeadersMiddleware


def create_app() -> FastAPI:
    """Create and configure the Prompt2Plan FastAPI application."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API for converting unstructured client project requests into "
            "structured, editable project briefs."
        ),
        openapi_tags=[
            {"name": "health", "description": "Service and database health checks."},
            {
                "name": "analysis",
                "description": "Project request classification and brief structuring endpoints.",
            },
            {
                "name": "audio",
                "description": "Audio recording upload, Gemini transcription, and transcript-to-request formatting.",
            },
            {
                "name": "conversations",
                "description": "Authenticated conversation and message persistence endpoints.",
            },
            {
                "name": "email",
                "description": "AI-powered client clarification email drafting and sending.",
            },
            {
                "name": "reports",
                "description": "Versioned final project report generation, persistent checklists, clarifications, decisions, and PDF export.",
            },
        ],
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(application)

    application.include_router(health_router)
    application.include_router(analysis_router, prefix=settings.api_prefix)
    application.include_router(audio_router, prefix=settings.api_prefix)
    application.include_router(conversations_router, prefix=settings.api_prefix)
    application.include_router(email_router, prefix=settings.api_prefix)
    application.include_router(reports_router, prefix=settings.api_prefix)

    return application


app = create_app()
