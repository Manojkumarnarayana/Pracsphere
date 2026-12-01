from app.main import app


def test_public_website_lead_route():
    paths = set(
        app.openapi()
        .get("paths", {})
        .keys()
    )

    assert "/api/v1/public/website/leads" in paths