from app.main import app


def test_lead_source_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/marketing/lead-sources",
        "/api/v1/marketing/lead-sources/categories",
        "/api/v1/marketing/lead-sources/performance",
        "/api/v1/marketing/lead-sources/resolve-utm",
        "/api/v1/marketing/lead-sources/{source_id}",
        "/api/v1/marketing/lead-sources/{source_id}/utm-mappings",
        "/api/v1/marketing/lead-sources/{source_id}/utm-mappings/{mapping_id}",
    }

    assert expected.issubset(
        paths
    )