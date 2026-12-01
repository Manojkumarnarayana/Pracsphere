from app.main import app


def test_revenue_audit_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/revenue-audit/summary",
        "/api/v1/sales/revenue-audit/engagements",
        "/api/v1/sales/revenue-audit/engagements/{engagement_id}",
        "/api/v1/sales/revenue-audit/engagements/{engagement_id}/complete",
        "/api/v1/sales/revenue-audit/engagements/{engagement_id}/workspace",
        "/api/v1/sales/revenue-audit/status/run",
        "/api/v1/sales/revenue-audit/status",
        "/api/v1/sales/revenue-audit/pbc-requests",
        "/api/v1/sales/revenue-audit/pbc-requests/{request_id}",
        "/api/v1/sales/revenue-audit/pbc-requests/{request_id}/assign",
        "/api/v1/sales/revenue-audit/evidence-requests",
        "/api/v1/sales/revenue-audit/evidence-requests/{request_id}",
        "/api/v1/sales/revenue-audit/evidence-requests/{request_id}/assign",
        "/api/v1/sales/revenue-audit/evidence-requests/{request_id}/submissions",
        "/api/v1/sales/revenue-audit/evidence-submissions/{submission_id}/accept",
        "/api/v1/sales/revenue-audit/evidence-submissions/{submission_id}/rework",
        "/api/v1/sales/revenue-audit/auditor-queries",
        "/api/v1/sales/revenue-audit/auditor-queries/{query_id}/assign",
        "/api/v1/sales/revenue-audit/auditor-queries/{query_id}/respond",
        "/api/v1/sales/revenue-audit/auditor-queries/{query_id}/close",
        "/api/v1/sales/revenue-audit/control-samples",
        "/api/v1/sales/revenue-audit/control-samples/{sample_id}/assign",
        "/api/v1/sales/revenue-audit/control-samples/{sample_id}/submit",
        "/api/v1/sales/revenue-audit/control-samples/{sample_id}/accept",
        "/api/v1/sales/revenue-audit/control-samples/{sample_id}/rework",
        "/api/v1/sales/revenue-audit/findings",
        "/api/v1/sales/revenue-audit/findings/{finding_id}/assign",
        "/api/v1/sales/revenue-audit/findings/{finding_id}/close",
        "/api/v1/sales/revenue-audit/management-responses",
        "/api/v1/sales/revenue-audit/management-responses/{response_id}/submit",
        "/api/v1/sales/revenue-audit/management-responses/{response_id}/accept",
        "/api/v1/sales/revenue-audit/management-responses/{response_id}/reject",
        "/api/v1/sales/revenue-audit/audit",
    }

    assert expected.issubset(paths)