from __future__ import annotations

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.bootstrap import create_app
from app.core.problem_details import AppError


def test_liveness_and_request_context_headers() -> None:
    app = create_app()

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/system/health/live",
            headers={"X-Request-ID": "pw002-test-request"},
        )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "pw002-test-request"
    assert response.headers["X-Correlation-ID"] == "pw002-test-request"
    assert "X-Response-Time-Ms" in response.headers


def test_system_info_contains_safe_runtime_metadata() -> None:
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "PracWorkOS"
    assert payload["api_version"] == "v1"
    assert "database_url" not in payload
    assert "redis_url" not in payload


def test_not_found_uses_problem_details() -> None:
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    payload = response.json()
    assert payload["status"] == 404
    assert payload["code"] == "NOT_FOUND"
    assert payload["type"].startswith("https://pracworkos/errors/")
    assert "request_id" in payload


def test_app_error_uses_stable_machine_code() -> None:
    app = create_app()
    router = APIRouter()

    @router.get("/pw002-test-error")
    async def test_error() -> None:
        raise AppError(
            code="PW002_TEST_ERROR",
            title="PW002 Test Error",
            detail="Expected test error.",
            status_code=409,
        )

    app.include_router(router, prefix="/api/v1")

    with TestClient(app) as client:
        response = client.get("/api/v1/pw002-test-error")

    assert response.status_code == 409
    payload = response.json()
    assert payload["code"] == "PW002_TEST_ERROR"
    assert payload["status"] == 409
