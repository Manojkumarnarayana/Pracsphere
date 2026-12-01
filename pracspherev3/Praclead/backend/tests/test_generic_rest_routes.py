from app.main import app


def test_generic_rest_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/integrations/rest/summary",
        "/api/v1/integrations/rest/endpoints",
        "/api/v1/integrations/rest/endpoints/{endpoint_id}",
        "/api/v1/integrations/rest/bindings",
        "/api/v1/integrations/rest/test",
        "/api/v1/integrations/rest/jobs/{job_id}/execute",
        "/api/v1/integrations/rest/executions",
        "/api/v1/integrations/rest/executions/{execution_id}",
        "/api/v1/integrations/rest/audit",
    }

    assert expected.issubset(
        paths
    )