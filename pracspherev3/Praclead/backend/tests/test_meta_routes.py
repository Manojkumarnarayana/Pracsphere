from app.main import app


def test_meta_routes_registered():
    paths = set(app.openapi().get("paths",{}).keys())

    expected = {
        "/api/v1/integrations/meta/summary",
        "/api/v1/integrations/meta/connections",
        "/api/v1/integrations/meta/connections/{connection_id}/health",
        "/api/v1/integrations/meta/pages",
        "/api/v1/integrations/meta/forms",
        "/api/v1/integrations/meta/webhook/test",
        "/api/v1/integrations/meta/leads/retrieve",
        "/api/v1/integrations/meta/sync",
    }

    assert expected.issubset(paths)