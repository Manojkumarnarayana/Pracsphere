from app.main import app


def test_revenue_review_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/revenue-review/summary",
        "/api/v1/sales/revenue-review/cycles",
        "/api/v1/sales/revenue-review/cycles/{cycle_id}",
        "/api/v1/sales/revenue-review/cycles/{cycle_id}/generate-next-session",
        "/api/v1/sales/revenue-review/sessions",
        "/api/v1/sales/revenue-review/sessions/{session_id}/open",
        "/api/v1/sales/revenue-review/sessions/{session_id}/complete",
        "/api/v1/sales/revenue-review/submissions",
        "/api/v1/sales/revenue-review/submissions/{submission_id}/freeze",
        "/api/v1/sales/revenue-review/submissions/{submission_id}/changes",
        "/api/v1/sales/revenue-review/reforecasts",
        "/api/v1/sales/revenue-review/reforecasts/{request_id}/approve",
        "/api/v1/sales/revenue-review/reforecasts/{request_id}/reject",
        "/api/v1/sales/revenue-review/reforecasts/{request_id}/implement",
        "/api/v1/sales/revenue-review/sessions/{session_id}/variances/rebuild",
        "/api/v1/sales/revenue-review/variances",
        "/api/v1/sales/revenue-review/variances/{variance_id}",
        "/api/v1/sales/revenue-review/decisions",
        "/api/v1/sales/revenue-review/actions",
        "/api/v1/sales/revenue-review/actions/{action_id}",
        "/api/v1/sales/revenue-review/actions/sync-command-center",
        "/api/v1/sales/revenue-review/accuracy/evaluate",
        "/api/v1/sales/revenue-review/accuracy",
        "/api/v1/sales/revenue-review/audit",
    }

    assert expected.issubset(paths)