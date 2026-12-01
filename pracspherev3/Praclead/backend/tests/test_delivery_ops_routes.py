from app.main import app


def test_delivery_ops_routes_registered():

    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/marketing/delivery-ops/summary",
        "/api/v1/marketing/delivery-ops/policies",
        "/api/v1/marketing/delivery-ops/policies/{channel}",
        "/api/v1/marketing/delivery-ops/providers/runtime",
        "/api/v1/marketing/delivery-ops/providers/{provider_id}/runtime",
        "/api/v1/marketing/delivery-ops/providers/{provider_id}/circuit/reset",
        "/api/v1/marketing/delivery-ops/worker/run-once",
        "/api/v1/marketing/delivery-ops/worker/runs",
        "/api/v1/marketing/delivery-ops/dead-letters",
        "/api/v1/marketing/delivery-ops/dead-letters/{dead_letter_id}/requeue",
        "/api/v1/marketing/delivery-ops/dead-letters/{dead_letter_id}/resolve",
        "/api/v1/marketing/delivery-ops/message/preview",
        "/api/v1/marketing/delivery-ops/message/test-send",
        "/api/v1/marketing/delivery-ops/sla/capture",
        "/api/v1/marketing/delivery-ops/sla",
        "/api/v1/marketing/delivery-ops/audit",
    }

    assert expected.issubset(
        paths
    )