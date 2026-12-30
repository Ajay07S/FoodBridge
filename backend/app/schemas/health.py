from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Database connectivity status reported by the health endpoint."""

    configured: bool
    connected: bool
    dialect: str
    error: str | None = None


class HealthResponse(BaseModel):
    """Standard response payload for GET /api/v1/health."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime = Field(description="Current UTC timestamp in ISO-8601 format.")
    database: DatabaseHealth
