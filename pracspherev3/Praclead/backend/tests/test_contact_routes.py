from app.main import app


def test_contact_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    assert (
        "/api/v1/crm/contacts"
        in paths
    )

    assert (
        "/api/v1/crm/contacts/tags"
        in paths
    )

    assert (
        "/api/v1/crm/contacts/{contact_id}"
        in paths
    )

    assert (
        "/api/v1/crm/contacts/{contact_id}/timeline"
        in paths
    )