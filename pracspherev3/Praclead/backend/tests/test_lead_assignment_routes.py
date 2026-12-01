from app.main import app


def test_lead_assignment_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    expected = {
        "/api/v1/crm/lead-assignment/my-leads",
        "/api/v1/crm/lead-assignment/unassigned",
        "/api/v1/crm/lead-assignment/leads/{lead_id}/assign",
        "/api/v1/crm/lead-assignment/leads/{lead_id}/auto-assign",
        "/api/v1/crm/lead-assignment/leads/{lead_id}/history",
        "/api/v1/crm/lead-assignment/queues",
        "/api/v1/crm/lead-assignment/queues/{queue_id}/members",
        "/api/v1/crm/lead-assignment/rules",
        "/api/v1/crm/lead-assignment/availability/me",
        "/api/v1/crm/lead-assignment/teams",
        "/api/v1/crm/lead-assignment/territories",
        "/api/v1/crm/lead-assignment/dashboard",
    }

    assert expected.issubset(
        paths
    )