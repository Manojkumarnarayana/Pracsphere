from app.main import app


def test_post_sale_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/post-sale/summary",
        "/api/v1/sales/post-sale/rebuild",
        "/api/v1/sales/post-sale/handoffs",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/accept",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/complete",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/checklist/seed",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/checklist",
        "/api/v1/sales/post-sale/checklist/{item_id}",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/onboarding",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/delivery",
        "/api/v1/sales/post-sale/billing-readiness",
        "/api/v1/sales/post-sale/billing-readiness/rebuild",
        "/api/v1/sales/post-sale/renewal-ownership",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/renewal-owner",
        "/api/v1/sales/post-sale/expansion-signals",
        "/api/v1/sales/post-sale/expansion-signals/rebuild",
        "/api/v1/sales/post-sale/expansion-signals/{signal_id}/resolve",
        "/api/v1/sales/post-sale/handoffs/{handoff_id}/health",
        "/api/v1/sales/post-sale/sla",
        "/api/v1/sales/post-sale/sla/rebuild",
        "/api/v1/sales/post-sale/audit",
    }

    assert expected.issubset(paths)