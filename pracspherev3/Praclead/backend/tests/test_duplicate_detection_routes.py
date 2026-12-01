from app.main import app


def test_duplicate_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/crm/duplicates/summary",
        "/api/v1/crm/duplicates/rules",
        "/api/v1/crm/duplicates/rules/{rule_id}",
        "/api/v1/crm/duplicates/scan",
        "/api/v1/crm/duplicates/candidates",
        "/api/v1/crm/duplicates/candidates/{candidate_id}",
        "/api/v1/crm/duplicates/candidates/{candidate_id}/ignore",
        "/api/v1/crm/duplicates/candidates/{candidate_id}/reopen",
        "/api/v1/crm/duplicates/candidates/{candidate_id}/merge",
        "/api/v1/crm/duplicates/audit",
    }

    assert expected.issubset(
        paths
    )