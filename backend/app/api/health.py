from datetime import datetime, timezone
from fastapi import APIRouter

from app.core.config import get_settings
from app.core.supabase_client import check_supabase_connection
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Check API and database health")
def get_health() -> HealthResponse:
    """Return service status and live Supabase connectivity check."""
    settings = get_settings()
    db_status, db_detail = check_supabase_connection()

    overall_status = "ok" if db_status == "connected" else "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_status=db_status,
        database_detail=db_detail,
        timestamp=datetime.now(timezone.utc),
    )
