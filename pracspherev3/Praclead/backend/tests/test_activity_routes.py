from app.main import app


def test_activity_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/crm/activities",
        "/api/v1/crm/activities/recent",
        "/api/v1/crm/activities/{activity_id}",
    }

    assert expected.issubset(
        paths
    )