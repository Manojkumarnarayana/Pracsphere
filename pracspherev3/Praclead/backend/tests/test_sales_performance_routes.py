from app.main import app


def test_sales_performance_routes_registered():
    paths = set(app.openapi().get("paths", {}).keys())

    expected = {
        "/api/v1/sales/performance/plans",
        "/api/v1/sales/performance/plans/{plan_id}",
        "/api/v1/sales/performance/plans/{plan_id}/allocations",
        "/api/v1/sales/performance/run",
        "/api/v1/sales/performance/summary/{plan_id}",
        "/api/v1/sales/performance/scorecards/{plan_id}",
        "/api/v1/sales/performance/leaderboard/{plan_id}",
        "/api/v1/sales/performance/alerts",
        "/api/v1/sales/performance/alerts/{alert_id}/resolve",
        "/api/v1/sales/performance/audit",
    }

    assert expected.issubset(paths)