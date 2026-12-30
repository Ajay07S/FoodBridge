from fastapi.testclient import TestClient
import pytest

from app.core import config as config_module
from main import create_app


def test_app_metadata_and_routes() -> None:
    app = create_app()
    assert app.title == config_module.settings.APP_NAME
    assert app.version == config_module.settings.APP_VERSION
    route_paths = set(app.openapi()["paths"].keys())
    assert "/" in route_paths
    assert "/api/v1/health" in route_paths


def test_root_endpoint(isolated_client: TestClient) -> None:
    response = isolated_client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "FoodBridge API"
    assert body["version"] == "0.1.0"
    assert body["docs"] == "/docs"
    assert body["health"] == "/api/v1/health"


def test_openapi_and_docs_enabled_in_debug(isolated_client: TestClient) -> None:
    openapi_resp = isolated_client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    schema = openapi_resp.json()
    assert schema["info"]["title"] == "FoodBridge API"
    assert "/api/v1/health" in schema["paths"]

    docs_resp = isolated_client.get("/docs")
    assert docs_resp.status_code == 200
    assert "text/html" in docs_resp.headers["content-type"]


def test_docs_disabled_when_debug_is_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config_module.settings, "DEBUG", False)
    prod_app = create_app()
    with TestClient(prod_app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.json()["docs"] == "disabled"


def test_cors_allows_configured_origin_and_preflight(isolated_client: TestClient) -> None:
    resp = isolated_client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert resp.headers.get("access-control-allow-credentials") == "true"

    preflight = isolated_client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_does_not_allow_untrusted_origin(isolated_client: TestClient) -> None:
    resp = isolated_client.get(
        "/api/v1/health",
        headers={"Origin": "https://malicious.example.com"},
    )
    assert resp.status_code == 200
    assert "access-control-allow-origin" not in resp.headers
