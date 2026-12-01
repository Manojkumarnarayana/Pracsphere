from app.main import app


def test_public_security_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/public-security/sites",
        "/api/v1/public-security/sites/{site_id}",
        "/api/v1/public-security/sites/{site_id}/rotate-key",
        "/api/v1/public-security/events",
        "/api/v1/public/website/leads",
    }

    assert expected.issubset(
        paths
    )


def test_website_schema_has_honeypot():

    schema = (
        app.openapi()
        .get(
            "components",
            {},
        )
        .get(
            "schemas",
            {},
        )
        .get(
            "WebsiteLeadRequest",
            {},
        )
    )

    properties = schema.get(
        "properties",
        {},
    )

    assert (
        "website"
        in properties
    )