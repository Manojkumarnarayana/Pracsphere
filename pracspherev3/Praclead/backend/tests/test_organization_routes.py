from app.main import app


def test_organization_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    assert (
        "/api/v1/crm/organizations"
        in paths
    )

    assert (
        "/api/v1/crm/organizations/{organization_id}"
        in paths
    )

    assert (
        "/api/v1/crm/organizations/{organization_id}/addresses"
        in paths
    )

    assert (
        "/api/v1/crm/organizations/{organization_id}/addresses/{address_id}"
        in paths
    )

    assert (
        "/api/v1/crm/organizations/{organization_id}/timeline"
        in paths
    )