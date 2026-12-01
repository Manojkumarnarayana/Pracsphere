from app.main import app


def test_sales_territory_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/territories/summary",
        "/api/v1/sales/territories",
        "/api/v1/sales/territories/detail/{territory_id}",
        "/api/v1/sales/territories/detail/{territory_id}/assignments",
        "/api/v1/sales/territories/rebuild",
        "/api/v1/sales/territories/performance/list",
        "/api/v1/sales/territories/capacity/list",
        "/api/v1/sales/territories/matches/list",
        "/api/v1/sales/territories/signals",
        "/api/v1/sales/territories/signals/whitespace",
        "/api/v1/sales/territories/signals/coverage-gaps",
        "/api/v1/sales/territories/signals/{signal_id}/resolve",
        "/api/v1/sales/territories/audit",
    }

    assert expected.issubset(
        paths
    )