from app.main import app


def test_revenue_improvement_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/revenue-improvement/summary",
        "/api/v1/sales/revenue-improvement/issues/sync",
        "/api/v1/sales/revenue-improvement/issues",
        "/api/v1/sales/revenue-improvement/issues/{issue_id}",
        "/api/v1/sales/revenue-improvement/issues/{issue_id}/close",
        "/api/v1/sales/revenue-improvement/issues/{issue_id}/workspace",
        "/api/v1/sales/revenue-improvement/ownership-rules",
        "/api/v1/sales/revenue-improvement/ownership/apply",
        "/api/v1/sales/revenue-improvement/action-classifications",
        "/api/v1/sales/revenue-improvement/redesign-proposals",
        "/api/v1/sales/revenue-improvement/redesign-proposals/{proposal_id}/submit",
        "/api/v1/sales/revenue-improvement/redesign-proposals/{proposal_id}/approve",
        "/api/v1/sales/revenue-improvement/redesign-proposals/{proposal_id}/reject",
        "/api/v1/sales/revenue-improvement/redesign-proposals/{proposal_id}/implement",
        "/api/v1/sales/revenue-improvement/preventive-actions",
        "/api/v1/sales/revenue-improvement/preventive-actions/{action_id}",
        "/api/v1/sales/revenue-improvement/recurrence/run",
        "/api/v1/sales/revenue-improvement/recurrence",
        "/api/v1/sales/revenue-improvement/dependencies",
        "/api/v1/sales/revenue-improvement/backlog",
        "/api/v1/sales/revenue-improvement/backlog/{backlog_id}",
        "/api/v1/sales/revenue-improvement/effectiveness-reviews",
        "/api/v1/sales/revenue-improvement/trends/run",
        "/api/v1/sales/revenue-improvement/trends",
        "/api/v1/sales/revenue-improvement/audit",
    }

    assert expected.issubset(paths)