from fastapi.testclient import TestClient

from app.main import app


def test_health():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"]
    assert body["version"]
    assert response.headers["X-Request-Id"]


def test_liveness():
    response = TestClient(app).get("/api/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_metrics_contract():
    response = TestClient(app).get("/api/health/metrics")
    assert response.status_code == 200
    body = response.json()
    assert "requests_total" in body
    assert "server_errors_total" in body
    assert "request_duration" in body
