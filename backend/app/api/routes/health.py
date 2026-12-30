from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.config import settings
from app.database.connection import check_database_connection
from app.models.response import HealthResponse
from app.schemas.conversation import DatabaseHealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Returns current API status, version, and environment.",
)
def health_check() -> HealthResponse:
    """Return service health status."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    summary="Database health check",
    description="Executes SELECT 1 against PostgreSQL without exposing credentials.",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": DatabaseHealthResponse,
            "description": "Database is unreachable.",
        }
    },
)
def database_health_check() -> DatabaseHealthResponse | JSONResponse:
    """Verify database connectivity via SELECT 1."""
    if check_database_connection():
        return DatabaseHealthResponse(status="ok", database="reachable")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "error", "database": "unreachable"},
    )
