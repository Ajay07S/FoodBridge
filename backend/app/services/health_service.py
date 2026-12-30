from datetime import datetime, timezone

from app.core.config import Settings
from app.database.session import check_database_connection, engine
from app.schemas.health import DatabaseHealth, HealthResponse


def get_health_status(settings: Settings) -> HealthResponse:
    """Build a live health status payload including database connectivity."""
    db_connected, db_error = check_database_connection()
    overall_status = "ok" if db_connected else "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(timezone.utc),
        database=DatabaseHealth(
            configured=bool(settings.DATABASE_URL),
            connected=db_connected,
            dialect=engine.dialect.name,
            error=db_error,
        ),
    )
