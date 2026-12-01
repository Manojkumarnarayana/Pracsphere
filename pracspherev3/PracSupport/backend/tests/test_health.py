def test_root(client):
    # Uses the shared session TestClient (conftest.py). Opening a
    # second TestClient here would re-run the app lifespan and rebind
    # the app-global PostgreSQL engine to this test's event loop,
    # breaking every later test that reuses the session client.
    response = client.get("/")

    assert response.status_code == 200

    body = response.json()

    assert body["name"] == "PracSupport API"

    assert body["status"] == "running"


def test_liveness(client):
    response = client.get(
        "/api/v1/health/live"
    )

    assert response.status_code == 200

    assert (
        response.json()["status"]
        == "alive"
    )


def test_health_reports_postgresql(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "healthy"

    assert body["database"]["type"] == "postgresql"

    assert body["database"]["status"] == "connected"
