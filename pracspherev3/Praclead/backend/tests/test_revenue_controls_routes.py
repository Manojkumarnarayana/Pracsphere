from app.main import app


def test_revenue_control_routes_registered():
    paths = set(app.openapi().get("paths", {}).keys())

    expected = {
        "/api/v1/sales/revenue-controls/summary",
        "/api/v1/sales/revenue-controls/rules/seed",
        "/api/v1/sales/revenue-controls/rules",
        "/api/v1/sales/revenue-controls/rules/{rule_id}",
        "/api/v1/sales/revenue-controls/rules/{rule_id}/owner",
        "/api/v1/sales/revenue-controls/runs",
        "/api/v1/sales/revenue-controls/scorecards",
        "/api/v1/sales/revenue-controls/exceptions",
        "/api/v1/sales/revenue-controls/exceptions/{exception_id}",
        "/api/v1/sales/revenue-controls/exceptions/{exception_id}/evidence",
        "/api/v1/sales/revenue-controls/exceptions/{exception_id}/remediations",
        "/api/v1/sales/revenue-controls/remediations/{remediation_id}",
        "/api/v1/sales/revenue-controls/audit",
    }

    assert expected.issubset(paths)