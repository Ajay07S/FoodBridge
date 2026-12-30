from datetime import datetime

from fastapi.testclient import TestClient

from main import create_app


def test_health_endpoint_healthy_with_isolated_db(isolated_client: TestClient) -> None:
    response = isolated_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "FoodBridge API"
    assert body["version"] == "0.1.0"
    assert body["environment"] == "development"
    parsed_ts = datetime.fromisoformat(body["timestamp"].replace("Z", "+00:00"))
    assert parsed_ts.tzinfo is not None

    db = body["database"]
    assert db["configured"] is True
    assert db["connected"] is True
    assert db["dialect"] == "sqlite"
    assert db["error"] is None


def test_health_endpoint_reports_degraded_when_db_unavailable(
    degraded_db_client: TestClient,
) -> None:
    response = degraded_db_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["connected"] is False
    assert body["database"]["error"] == "OperationalError"


def test_unknown_route_returns_404(isolated_client: TestClient) -> None:
    response = isolated_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"


def test_unsupported_method_returns_405(isolated_client: TestClient) -> None:
    for method in ("post", "put", "delete"):
        response = getattr(isolated_client, method)("/api/v1/health")
        assert response.status_code == 405
        assert "GET" in response.headers.get("allow", "")


def test_unhandled_exception_returns_500_without_traceback() -> None:
    app = create_app()

    @app.get("/api/v1/_test_error")
    def _boom() -> dict[str, str]:
        raise RuntimeError("sensitive internal details")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/_test_error")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "sensitive internal details" not in response.text
