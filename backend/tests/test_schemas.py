from datetime import datetime, timezone

from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, ValidationError
import pytest

from app.core.config import Settings
from app.schemas.health import DatabaseHealth, HealthResponse
from main import create_app


def test_health_response_schema_valid() -> None:
    payload = HealthResponse(
        status="ok",
        service="FoodBridge API",
        version="0.1.0",
        environment="test",
        timestamp=datetime.now(timezone.utc),
        database=DatabaseHealth(
            configured=True,
            connected=True,
            dialect="postgresql",
            error=None,
        ),
    )
    assert payload.status == "ok"
    assert payload.database.connected is True


def test_health_response_schema_rejects_invalid_inputs() -> None:
    with pytest.raises(ValidationError):
        HealthResponse(
            status="healthy",  # type: ignore[arg-type]  # invalid literal
            service="FoodBridge API",
            version="0.1.0",
            environment="test",
            timestamp=datetime.now(timezone.utc),
            database=DatabaseHealth(configured=True, connected=True, dialect="postgresql"),
        )

    with pytest.raises(ValidationError):
        HealthResponse(
            status="ok",
            service="FoodBridge API",
            version="0.1.0",
            environment="test",
            timestamp="not-a-timestamp",  # type: ignore[arg-type]
            database=DatabaseHealth(configured=True, connected=True, dialect="postgresql"),
        )

    with pytest.raises(ValidationError):
        DatabaseHealth(configured="maybe", connected=True, dialect="postgresql")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        HealthResponse(status="ok")  # type: ignore[call-arg]


def test_settings_cors_origins_parsing() -> None:
    comma_parsed = Settings(CORS_ORIGINS="http://localhost:3000, https://app.example.com")
    assert comma_parsed.CORS_ORIGINS == ["http://localhost:3000", "https://app.example.com"]

    json_parsed = Settings(CORS_ORIGINS='["http://localhost:3000","http://localhost:3001"]')
    assert json_parsed.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:3001"]

    empty_parsed = Settings(CORS_ORIGINS="   ")
    assert empty_parsed.CORS_ORIGINS == []


def test_settings_rejects_invalid_values() -> None:
    with pytest.raises(ValidationError):
        Settings(PORT="not-a-port")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        Settings(DB_CONNECT_TIMEOUT="fast")  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        Settings(CORS_ORIGINS='["unclosed-json')


def test_fastapi_rejects_invalid_request_payload_with_422() -> None:
    class _ValidationProbe(BaseModel):
        food_name: str = Field(min_length=2)
        quantity: int = Field(gt=0)

    app = create_app()

    @app.post("/api/v1/_validation_probe")
    def _probe(payload: _ValidationProbe) -> dict[str, object]:
        return payload.model_dump()

    with TestClient(app) as client:
        valid_resp = client.post(
            "/api/v1/_validation_probe",
            json={"food_name": "Bread", "quantity": 12},
        )
        assert valid_resp.status_code == 200
        assert valid_resp.json() == {"food_name": "Bread", "quantity": 12}

        invalid_resp = client.post(
            "/api/v1/_validation_probe",
            json={"food_name": "A", "quantity": -5},
        )
        assert invalid_resp.status_code == 422
        error_fields = {tuple(err["loc"]) for err in invalid_resp.json()["detail"]}
        assert ("body", "food_name") in error_fields
        assert ("body", "quantity") in error_fields

        malformed_resp = client.post(
            "/api/v1/_validation_probe",
            content="{invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert malformed_resp.status_code == 422
