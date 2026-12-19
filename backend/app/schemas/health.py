from datetime import datetime
from typing import Literal
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response model for the /health endpoint."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    database_status: Literal["connected", "not_configured", "error"]
    database_detail: str
    timestamp: datetime
