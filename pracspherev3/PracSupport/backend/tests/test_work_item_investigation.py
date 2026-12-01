"""Bug investigation workspace (DB06): structured investigation /
technical-analysis fields, activity diffs, engineering attachments,
tenant and permission safety."""

import io
from datetime import UTC, datetime

import pytest
from tests.conftest import records_pg_insert


TENANT_KEY = "TEST"


@pytest.fixture(scope="module")
def developer_headers(client, make_user, login):
    email = make_user(
        "dev.inv@example.com", ["developer"], persona="developer"
    )
    return login(email)


@pytest.fixture(scope="module")
def readonly_headers(client, make_user, login):
    # scrum_master holds delivery.read but not delivery.write.
    email = make_user(
        "readonly.inv@example.com", ["scrum_master"], persona="developer"
    )
    return login(email)


@pytest.fixture(scope="module")
def employee_headers(client, make_user, login):
    email = make_user(
        "employee.inv@example.com", ["employee"], persona="employee"
    )
    return login(email)


@pytest.fixture(scope="module")
def project(client, developer_headers):
    response = client.post(
        "/api/v1/delivery/projects",
        headers=developer_headers,
        json={"name": "Investigation Project", "key": "INV"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_item(client, headers, **overrides):
    payload = {
        "project_key": "INV",
        "item_type": "bug",
        "summary": "Investigation test bug",
        **overrides,
    }
    response = client.post(
        "/api/v1/delivery/items", headers=headers, json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, headers, key, filename="log.txt", data=b"evidence"):
    return client.post(
        f"/api/v1/delivery/items/{key}/attachments",
        headers=headers,
        files={"file": (filename, io.BytesIO(data), "text/plain")},
    )


# ------------------------------------------------------------------
# Structured fields (DB06.5-14, DB06.33-37)
# ------------------------------------------------------------------


def test_legacy_item_without_new_fields_loads(
    client, pgdb, developer_headers, project
):
    tenant = pgdb.tenants.find_one({"key": TENANT_KEY})
    now = datetime.now(UTC)

    # A pre-DB06 document: none of the investigation fields exist.
    pgdb.delivery_items.insert_one(
        {
            "tenant_id": str(tenant["_id"]),
            "key": "INV-9001",
            "project_key": "INV",
            "sequence": 9001,
            "item_type": "bug",
            "summary": "Legacy pre-DB06 item",
            "description": None,
            "status": "todo",
            "priority": "medium",
            "parent_key": None,
            "epic_key": None,
            "assignee_user_id": None,
            "reporter_user_id": None,
            "labels": [],
            "story_points": None,
            "due_date": None,
            "custom_fields": {},
            "created_by": "legacy",
            "created_at": now,
            "updated_at": now,
        }
    )

    response = client.get(
        "/api/v1/delivery/items/INV-9001", headers=developer_headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["repro_steps"] is None
    assert body["fix_approach"] is None


def test_investigation_fields_persist(
    client, developer_headers, project
):
    item = make_item(client, developer_headers)

    payload = {
        "repro_steps": (
            "1. Login as agent\n2. Leave session idle\n"
            "3. Refresh access token\n4. Open ticket detail\n"
            "5. API returns 401"
        ),
        "expected_behaviour": (
            "Access token refresh should occur transparently."
        ),
        "actual_behaviour": (
            "Request is sent without Authorization and returns 401."
        ),
        "environment": "staging",
    }

    response = client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer_headers,
        json=payload,
    )
    assert response.status_code == 200, response.text

    fetched = client.get(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer_headers,
    ).json()

    for field, value in payload.items():
        assert fetched[field] == value, field


def test_analysis_fields_persist_and_write_activity(
    client, developer_headers, project, pgdb
):
    item = make_item(client, developer_headers)

    payload = {
        "suspected_component": "Delivery API client",
        "root_cause_notes": (
            "deliveryApi.ts uses an isolated axios instance and "
            "bypasses the shared token interceptor."
        ),
        "workaround_notes": "Reload the workspace to restore requests.",
        "fix_approach": (
            "Replace the private axios client with the shared "
            "authenticated API client."
        ),
    }

    response = client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer_headers,
        json=payload,
    )
    assert response.status_code == 200, response.text

    fetched = client.get(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer_headers,
    ).json()
    for field, value in payload.items():
        assert fetched[field] == value, field

    # Every structured-field change lands in the activity diff.
    activity = client.get(
        f"/api/v1/delivery/items/{item['key']}/activity",
        headers=developer_headers,
    ).json()["items"]

    updates = [
        entry
        for entry in activity
        if entry["action"] == "work_item.updated"
    ]
    assert updates, "update activity missing"
    changes = updates[0]["changes"]
    for field in payload:
        assert field in changes, field
        assert changes[field]["old"] is None
        assert changes[field]["new"] == payload[field]


def test_readonly_delivery_user_cannot_edit_investigation(
    client, developer_headers, readonly_headers, project
):
    item = make_item(client, developer_headers)

    response = client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=readonly_headers,
        json={"root_cause_notes": "not allowed"},
    )
    assert response.status_code == 403

    # Reading stays allowed.
    response = client.get(
        f"/api/v1/delivery/items/{item['key']}",
        headers=readonly_headers,
    )
    assert response.status_code == 200


# ------------------------------------------------------------------
# Attachments (DB06.18-23, DB06.30, DB06.38)
# ------------------------------------------------------------------


def test_attachment_upload_list_download_delete(
    client, pgdb, developer_headers, project
):
    item = make_item(client, developer_headers)
    key = item["key"]

    created = upload(
        client, developer_headers, key,
        filename="trace.log", data=b"401 at /delivery/items",
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["filename"] == "trace.log"
    assert body["visibility"] == "internal"
    attachment_id = body["id"]

    listed = client.get(
        f"/api/v1/delivery/items/{key}/attachments",
        headers=developer_headers,
    ).json()
    assert listed["total"] == 1
    assert "data" not in listed["items"][0]

    downloaded = client.get(
        f"/api/v1/delivery/items/{key}/attachments/{attachment_id}",
        headers=developer_headers,
    )
    assert downloaded.status_code == 200
    assert downloaded.content == b"401 at /delivery/items"

    # Activity recorded safe metadata only.
    added = pgdb.delivery_activity.find_one(
        {"work_item_key": key, "action": "attachment.added"}
    )
    assert added is not None
    assert added["metadata"]["filename"] == "trace.log"

    removed = client.delete(
        f"/api/v1/delivery/items/{key}/attachments/{attachment_id}",
        headers=developer_headers,
    )
    assert removed.status_code == 204

    assert (
        client.get(
            f"/api/v1/delivery/items/{key}/attachments/{attachment_id}",
            headers=developer_headers,
        ).status_code
        == 404
    )
    assert (
        pgdb.delivery_activity.find_one(
            {"work_item_key": key, "action": "attachment.removed"}
        )
        is not None
    )


def test_attachment_guardrails(
    client, developer_headers, readonly_headers, employee_headers, project
):
    item = make_item(client, developer_headers)
    key = item["key"]

    # Missing work item.
    response = upload(client, developer_headers, "INV-404404")
    assert response.status_code == 404

    # Oversized file (cap is the platform-wide 5 MB).
    response = upload(
        client, developer_headers, key,
        data=b"x" * (5 * 1024 * 1024 + 1),
    )
    assert response.status_code == 413

    # Empty file.
    response = upload(client, developer_headers, key, data=b"")
    assert response.status_code == 400

    # Path-traversal-shaped filename is stored as its basename.
    created = upload(
        client, developer_headers, key,
        filename="..\\..\\evil.txt", data=b"safe",
    )
    assert created.status_code == 201
    assert created.json()["filename"] == "evil.txt"

    # Read-only delivery user cannot write or delete…
    response = upload(client, readonly_headers, key)
    assert response.status_code == 403

    # …but can list (delivery.read).
    response = client.get(
        f"/api/v1/delivery/items/{key}/attachments",
        headers=readonly_headers,
    )
    assert response.status_code == 200

    # Employee has no delivery access at all.
    response = client.get(
        f"/api/v1/delivery/items/{key}/attachments",
        headers=employee_headers,
    )
    assert response.status_code == 403


def test_attachment_ownership_scoping(
    client, developer_headers, project
):
    first = make_item(client, developer_headers)
    second = make_item(client, developer_headers)

    created = upload(client, developer_headers, first["key"])
    attachment_id = created.json()["id"]

    # The id must be useless under a different work item.
    response = client.get(
        f"/api/v1/delivery/items/{second['key']}/attachments/{attachment_id}",
        headers=developer_headers,
    )
    assert response.status_code == 404


def test_cross_tenant_attachment_is_unreachable(
    client, pgdb, make_user, login, developer_headers, project
):
    item = make_item(client, developer_headers)
    created = upload(client, developer_headers, item["key"])
    attachment_id = created.json()["id"]

    email = make_user(
        "outsider.inv@example.com", ["developer"], persona="developer"
    )
    now = datetime.now(UTC)
    other = pgdb.tenants.find_one({"key": "OTHER"})
    other_id = (
        str(other["_id"])
        if other
        else str(
            pgdb.tenants.insert_one(
                {
                    "key": "OTHER",
                    "slug": "other",
                    "name": "Other Tenant",
                    "active": True,
                    "created_at": now,
                }
            ).inserted_id
        )
    )
    user = pgdb.users.find_one({"email": email})
    pgdb.tenant_memberships.update_one(
        {"user_id": str(user["_id"])},
        {"$set": {"tenant_id": other_id, "tenant_key": "OTHER"}},
    )
    headers = login(email)

    response = client.get(
        f"/api/v1/delivery/items/{item['key']}/attachments/{attachment_id}",
        headers=headers,
    )
    assert response.status_code == 404


# ------------------------------------------------------------------
# Linked support record: public attachments only (DB06.24)
# ------------------------------------------------------------------


def test_developer_sees_only_public_support_attachments(
    client, pgdb, developer_headers, employee_headers, project
):
    tenant = pgdb.tenants.find_one({"key": TENANT_KEY})
    now = datetime.now(UTC)
    number = "BUG6100001"

    records_pg_insert(
        {
            "tenant_id": str(tenant["_id"]),
            "number": number,
            "record_type": "incident",
            "request_type": "bug",
            "short_description": "Attachment visibility test",
            "state": "in_progress",
            "priority": 3,
            "active": True,
            "created_by": "system",
            "updated_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )

    # portal_attachments is tenant-scoped since DB11 — raw seeds must
    # stamp the tenant or the scoped API correctly refuses to see them.
    public_id = pgdb.portal_attachments.insert_one(
        {
            "tenant_id": str(tenant["_id"]),
            "record_number": number,
            "filename": "requester-screenshot.png",
            "content_type": "image/png",
            "size": 4,
            "data": b"PNG!",
            "visibility": "public",
            "uploaded_by": "requester",
            "uploaded_at": now,
        }
    ).inserted_id

    internal_id = pgdb.portal_attachments.insert_one(
        {
            "tenant_id": str(tenant["_id"]),
            "record_number": number,
            "filename": "agent-notes.txt",
            "content_type": "text/plain",
            "size": 6,
            "data": b"secret",
            "visibility": "internal",
            "uploaded_by": "agent",
            "uploaded_at": now,
        }
    ).inserted_id

    item = make_item(client, developer_headers)
    response = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json={
            "work_item_key": item["key"],
            "itsm_record_type": "bug",
            "itsm_record_number": number,
            "link_type": "fixes",
        },
    )
    assert response.status_code == 201, response.text

    rows = client.get(
        f"/api/v1/delivery/items/{item['key']}/support-records",
        headers=developer_headers,
    ).json()["items"]

    files = rows[0]["public_attachments"]
    assert [f["filename"] for f in files] == ["requester-screenshot.png"]

    # Public file downloads through the safe projection…
    response = client.get(
        f"/api/v1/delivery/items/{item['key']}/support-attachments/{public_id}",
        headers=developer_headers,
    )
    assert response.status_code == 200
    assert response.content == b"PNG!"

    # …internal agent evidence stays 404 even with a known id…
    response = client.get(
        f"/api/v1/delivery/items/{item['key']}/support-attachments/{internal_id}",
        headers=developer_headers,
    )
    assert response.status_code == 404

    # …and employees cannot use the developer projection at all.
    response = client.get(
        f"/api/v1/delivery/items/{item['key']}/support-attachments/{public_id}",
        headers=employee_headers,
    )
    assert response.status_code == 403
