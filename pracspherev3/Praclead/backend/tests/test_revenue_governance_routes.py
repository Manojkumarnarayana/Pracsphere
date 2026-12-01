from app.main import app


def test_revenue_governance_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/sales/revenue-governance/summary",
        "/api/v1/sales/revenue-governance/calendars",
        "/api/v1/sales/revenue-governance/cycles/generate",
        "/api/v1/sales/revenue-governance/cycles",
        "/api/v1/sales/revenue-governance/cycles/{cycle_id}/sync-exceptions",
        "/api/v1/sales/revenue-governance/cycles/{cycle_id}/period-status",
        "/api/v1/sales/revenue-governance/signoff-requirements/seed",
        "/api/v1/sales/revenue-governance/signoff-requirements",
        "/api/v1/sales/revenue-governance/certifications",
        "/api/v1/sales/revenue-governance/certifications/{certification_id}/submit",
        "/api/v1/sales/revenue-governance/certifications/{certification_id}/complete",
        "/api/v1/sales/revenue-governance/certifications/{certification_id}/signoffs",
        "/api/v1/sales/revenue-governance/signoffs/{signoff_id}/approve",
        "/api/v1/sales/revenue-governance/signoffs/{signoff_id}/reject",
        "/api/v1/sales/revenue-governance/certification-exceptions",
        "/api/v1/sales/revenue-governance/certification-exceptions/{exception_id}/resolve",
        "/api/v1/sales/revenue-governance/evidence-binders/build",
        "/api/v1/sales/revenue-governance/evidence-binders/{binder_id}/items",
        "/api/v1/sales/revenue-governance/leadership-reports",
        "/api/v1/sales/revenue-governance/period-status",
        "/api/v1/sales/revenue-governance/history",
        "/api/v1/sales/revenue-governance/audit",
    }

    assert expected.issubset(paths)