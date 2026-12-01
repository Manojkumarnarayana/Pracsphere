from app.main import app


def test_linkedin_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/integrations/linkedin/summary",
        "/api/v1/integrations/linkedin/connections",
        "/api/v1/integrations/linkedin/connections/{connection_id}/health",
        "/api/v1/integrations/linkedin/forms",
        "/api/v1/integrations/linkedin/forms/sync",
        "/api/v1/integrations/linkedin/notifications",
        "/api/v1/integrations/linkedin/notifications/{subscription_id}/submit",
        "/api/v1/integrations/linkedin/notifications/test",
        "/api/v1/integrations/linkedin/leads/retrieve",
        "/api/v1/integrations/linkedin/sync",
        "/api/v1/integrations/linkedin/attribution",
        "/api/v1/integrations/linkedin/audit",
        "/api/v1/integrations/linkedin/test",
    }

    assert expected.issubset(
        paths
    )