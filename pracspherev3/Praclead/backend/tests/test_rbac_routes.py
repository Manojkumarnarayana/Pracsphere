from app.main import app


def test_rbac_routes_registered():
    paths = set(
        app.openapi()
        .get(
            "paths",
            {},
        )
        .keys()
    )

    assert "/api/v1/admin/users" in paths

    assert (
        "/api/v1/admin/users/{user_id}"
        in paths
    )

    assert (
        "/api/v1/admin/users/{user_id}/roles"
        in paths
    )

    assert "/api/v1/admin/roles" in paths

    assert (
        "/api/v1/admin/roles/{role_id}"
        in paths
    )

    assert (
        "/api/v1/admin/permissions"
        in paths
    )