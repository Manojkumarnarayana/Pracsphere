"""Governed Edit / Create-revised-version workflow for portal requests.

Direct edit is allowed only to the original requester while the
request is still in intake (draft/new/open/awaiting requester/more
information required). Anything further along is a controlled version:
changes mint a linked revision numbered <original>-V<n> that copies
details, attachments and the brief, and the original is never
modified. The decision is made on workflow state and ownership alone -
request type, priority, assigned team, attachments and
implementation-brief status play no part.
"""

import pytest
from tests.conftest import records_pg_update, records_pg_get

from app.db import query as q
from app.db.tables.requests import catalog_items, service_requests
from tests.conftest import requests_pg_insert, requests_pg_run


# Editable: still in intake, the requester saves onto the same record.
EDITABLE_STATES = [
    "draft",
    "new",
    "open",
    "on_hold",  # portal convention: awaiting the requester
    "awaiting_requester",
    "more_information_required",
]

# Locked: a controlled version, changes become a linked revision.
LOCKED_STATES = [
    "assigned",
    "in_progress",
    "under_review",
    "resolved",
    "closed",
    "cancelled",
    "rejected",
    "ready_for_backlog",
    "ready_for_sprint",
    "deferred",
]

BRIEF_CONTENT = (
    "Redesign the About section using the attached desktop and mobile "
    "mockups. Keep the white background, navy typography and amber "
    "accents, and reuse the existing responsive React components."
)


def _headers_for(make_user, login, email):
    return login(make_user(email, ["employee"], persona="employee"))


def _create_ticket(client, headers, request_type="change", **overrides):
    payload = {
        "short_description": "Redesign the About section",
        "description": (
            "Product: PracSphere\n"
            "\n"
            "Current behaviour:\nOld about page.\n"
            "\n"
            "Requested behaviour:\nNew about page."
        ),
        "category": "Change Request",
        "request_type": request_type,
        "impact": 3,
        "urgency": 3,
    }

    # Change requests must carry the requester's explicit priority.
    if request_type == "change":
        payload["priority"] = 3

    payload.update(overrides)

    response = client.post(
        "/api/v1/support/employee/tickets",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def _set_state(pgdb, number, state):
    assert records_pg_update(number, {"state": state}) == 1


def _detail(client, headers, number):
    response = client.get(
        f"/api/v1/support/employee/tickets/{number}",
        headers=headers,
    )

    assert response.status_code == 200, response.text

    return response.json()


# ------------------------------------------------------------------
# Eligibility flag
# ------------------------------------------------------------------

@pytest.mark.parametrize("state", EDITABLE_STATES)
def test_edit_mode_unit_editable(state):
    from app.modules.customers.employee_portal.router import (
        requester_edit_mode,
    )

    assert requester_edit_mode({"state": state}) == "edit"


@pytest.mark.parametrize("state", LOCKED_STATES)
def test_edit_mode_unit_locked(state):
    from app.modules.customers.employee_portal.router import (
        requester_edit_mode,
    )

    assert requester_edit_mode({"state": state}) == "revision"


def test_edit_mode_flag(client, make_user, login, pgdb):
    requester = _headers_for(make_user, login, "edit.flag@example.com")

    fresh = _create_ticket(client, requester)["number"]
    started = _create_ticket(client, requester)["number"]
    briefed = _create_ticket(client, requester)["number"]

    _set_state(pgdb, started, "in_progress")

    brief = client.post(
        f"/api/v1/implementation-briefs/{briefed}",
        json={"content": BRIEF_CONTENT},
        headers=requester,
    )
    assert brief.status_code == 201, brief.text

    listing = client.get(
        "/api/v1/support/employee/tickets",
        headers=requester,
    )
    modes = {
        item["number"]: item["requester_edit_mode"]
        for item in listing.json()["items"]
    }

    # Intake -> direct edit; in progress -> controlled version. An
    # implementation brief does NOT lock a request still in intake.
    assert modes[fresh] == "edit"
    assert modes[started] == "revision"
    assert modes[briefed] == "edit"


@pytest.mark.parametrize(
    "state,expected",
    [(state, "edit") for state in EDITABLE_STATES]
    + [(state, "revision") for state in LOCKED_STATES],
)
def test_edit_mode_flag_per_state(
    client, make_user, login, pgdb, state, expected
):
    """The list and detail endpoints expose the flag per state."""
    requester = _headers_for(
        make_user, login, f"edit.state.{state}@example.com"
    )

    number = _create_ticket(client, requester)["number"]
    _set_state(pgdb, number, state)

    assert _detail(client, requester, number)[
        "requester_edit_mode"
    ] == expected

    listing = client.get(
        "/api/v1/support/employee/tickets",
        headers=requester,
    )
    modes = {
        item["number"]: item["requester_edit_mode"]
        for item in listing.json()["items"]
    }
    assert modes[number] == expected

    # The API enforces the same rule: direct edit saves in editable
    # states and is refused (409) once the request is controlled.
    edited = client.patch(
        f"/api/v1/support/employee/tickets/{number}",
        json={"short_description": f"Edited while {state}"},
        headers=requester,
    )
    assert edited.status_code == (
        200 if expected == "edit" else 409
    ), edited.text

    # And the inverse for revisions: a controlled request mints a
    # linked revision and the original is never modified, while an
    # editable request refuses the revision path.
    revised = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": f"Revision requested while {state}"},
        headers=requester,
    )

    if expected == "revision":
        assert revised.status_code == 201, revised.text
        assert revised.json()["number"] == f"{number}-V2"
        assert revised.json()["revision_of"] == number

        original = _detail(client, requester, number)
        assert original["state"] == state
        assert original["short_description"] == (
            "Redesign the About section"
        )
    else:
        assert revised.status_code == 409


# ------------------------------------------------------------------
# Direct edit
# ------------------------------------------------------------------

def test_direct_edit_updates_and_audits(client, make_user, login):
    requester = _headers_for(make_user, login, "edit.direct@example.com")

    number = _create_ticket(client, requester, request_type="bug")["number"]

    response = client.patch(
        f"/api/v1/support/employee/tickets/{number}",
        json={
            "short_description": "Invoice export renders a blank page",
            "description": "Product: PracSphere\n\nDescription:\nBlank page.",
            "impact": 2,
            "urgency": 2,
        },
        headers=requester,
    )

    assert response.status_code == 200, response.text

    body = response.json()
    assert body["short_description"] == "Invoice export renders a blank page"
    assert body["impact"] == 2
    assert body["urgency"] == 2
    # Priority is recalculated from the edited impact/urgency matrix.
    assert body["priority"] == 3
    assert body["requester_edit_mode"] == "edit"

    activity = client.get(
        f"/api/v1/support/employee/tickets/{number}/activity",
        headers=requester,
    )
    bodies = [
        item.get("body") or ""
        for item in activity.json()["items"]
    ]

    assert any(
        "edited by the requester" in text for text in bodies
    ), bodies


def test_direct_edit_refused_when_controlled(
    client, make_user, login, pgdb
):
    requester = _headers_for(make_user, login, "edit.locked@example.com")
    stranger = _headers_for(make_user, login, "edit.other@example.com")

    number = _create_ticket(client, requester)["number"]

    # Someone else's edit cannot even see the ticket.
    refused = client.patch(
        f"/api/v1/support/employee/tickets/{number}",
        json={"short_description": "Hijacked subject line"},
        headers=stranger,
    )
    assert refused.status_code == 404

    # In progress -> controlled version, direct edit is refused.
    _set_state(pgdb, number, "in_progress")

    locked = client.patch(
        f"/api/v1/support/employee/tickets/{number}",
        json={"short_description": "Still trying to edit this one"},
        headers=requester,
    )
    assert locked.status_code == 409

    # An implementation brief does not lock direct edit while the
    # request is still in the "new" state: only workflow state does.
    briefed = _create_ticket(client, requester)["number"]

    created = client.post(
        f"/api/v1/implementation-briefs/{briefed}",
        json={"content": BRIEF_CONTENT},
        headers=requester,
    )
    assert created.status_code == 201

    governed = client.patch(
        f"/api/v1/support/employee/tickets/{briefed}",
        json={"short_description": "Editable despite the brief"},
        headers=requester,
    )
    assert governed.status_code == 200, governed.text
    assert governed.json()["requester_edit_mode"] == "edit"


# ------------------------------------------------------------------
# Revisions
# ------------------------------------------------------------------

def test_revision_copies_and_links(client, make_user, login, pgdb):
    requester = _headers_for(make_user, login, "rev.owner@example.com")

    original = _create_ticket(client, requester)
    number = original["number"]

    # Brief + attachment on the original, then move it under way.
    created = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={
            "content": BRIEF_CONTENT,
            "references": [
                {
                    "label": "Desktop mockup",
                    "url": "https://example.com/desktop.png",
                }
            ],
        },
        headers=requester,
    )
    assert created.status_code == 201, created.text

    staged = client.post(
        "/api/v1/support/employee/attachments/staged",
        files={"file": ("mockup.png", b"png-bytes", "image/png")},
        headers=requester,
    )
    assert staged.status_code == 201

    claim = client.post(
        f"/api/v1/support/employee/records/{number}/attachments/claim",
        json={"staged_ids": [staged.json()["id"]]},
        headers=requester,
    )
    assert claim.json()["total"] == 1

    _set_state(pgdb, number, "in_progress")

    # A stranger cannot create revisions of someone else's request.
    stranger = _headers_for(make_user, login, "rev.other@example.com")

    hijack = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": "Trying to fork this request"},
        headers=stranger,
    )
    assert hijack.status_code == 404

    response = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": "Scope grew to include the pricing page"},
        headers=requester,
    )

    assert response.status_code == 201, response.text

    revision = response.json()
    assert revision["number"] == f"{number}-V2"
    assert revision["revision"] == 2
    assert revision["revision_of"] == number
    assert revision["revision_reason"] == (
        "Scope grew to include the pricing page"
    )
    assert revision["short_description"] == original["short_description"]
    assert revision["description"] == original["description"]
    assert revision["state"] == "new"
    # The revision starts back in intake, so it is directly editable
    # (the copied brief has no bearing on edit eligibility).
    assert revision["requester_edit_mode"] == "edit"

    # The original is untouched and lists its revised version.
    parent = _detail(client, requester, number)
    assert parent["state"] == "in_progress"
    assert parent["description"] == original["description"]
    assert [item["number"] for item in parent["revisions"]] == [
        f"{number}-V2"
    ]

    # Attachments were copied onto the revision.
    attachments = client.get(
        f"/api/v1/support/employee/records/{number}-V2/attachments",
        headers=requester,
    )
    assert attachments.json()["total"] == 1
    assert attachments.json()["items"][0]["filename"] == "mockup.png"

    # The brief restarted the governed route on the revision.
    brief = client.get(
        f"/api/v1/implementation-briefs/{number}-V2",
        headers=requester,
    )
    assert brief.status_code == 200, brief.text
    assert brief.json()["status"] == "in_review"
    assert brief.json()["active_stage"] == "agent"
    assert brief.json()["latest"]["content"] == BRIEF_CONTENT
    assert [
        item["label"] for item in brief.json()["latest"]["references"]
    ] == ["Desktop mockup"]

    # Only one open revision at a time.
    again = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": "One more revision on top"},
        headers=requester,
    )
    assert again.status_code == 409

    # Once v2 closes, v3 continues the same version series.
    _set_state(pgdb, f"{number}-V2", "cancelled")

    third = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": "Rework after v2 was cancelled"},
        headers=requester,
    )
    assert third.status_code == 201, third.text
    assert third.json()["number"] == f"{number}-V3"
    assert third.json()["revision"] == 3


def test_revision_refused_while_editable(client, make_user, login):
    requester = _headers_for(make_user, login, "rev.fresh@example.com")

    number = _create_ticket(client, requester)["number"]

    response = client.post(
        f"/api/v1/support/employee/tickets/{number}/revisions",
        json={"reason": "No need, it is still editable"},
        headers=requester,
    )

    assert response.status_code == 409


# ------------------------------------------------------------------
# Ownership
# ------------------------------------------------------------------

def test_only_the_requester_may_edit(client, make_user, login, pgdb):
    """Ownership decides who edits; state decides how.

    A non-requester (watcher or stranger) can never edit or revise,
    whatever the state; the requester follows the state rule.
    """
    watcher_email = "own.watcher@example.com"

    requester = _headers_for(make_user, login, "own.req@example.com")
    watcher = _headers_for(make_user, login, watcher_email)
    stranger = _headers_for(make_user, login, "own.none@example.com")

    number = _create_ticket(client, requester)["number"]

    added = client.post(
        f"/api/v1/support/employee/records/{number}/watchers",
        json={"email": watcher_email},
        headers=requester,
    )
    assert added.status_code in (200, 201), added.text

    # The requester sees the edit eligibility on the detail...
    mine = _detail(client, requester, number)
    assert mine["viewer_is_requester"] is True
    assert mine["requester_edit_mode"] == "edit"

    # ...a watcher sees the request read-only, with no edit mode...
    theirs = client.get(
        f"/api/v1/support/employee/tickets/{number}",
        headers=watcher,
    )
    assert theirs.status_code == 200, theirs.text
    assert theirs.json()["viewer_is_requester"] is False
    assert theirs.json()["requester_edit_mode"] is None

    # ...and cannot edit or revise it in any state.
    for state in ("new", "in_progress"):
        _set_state(pgdb, number, state)

        for headers in (watcher, stranger):
            edit = client.patch(
                f"/api/v1/support/employee/tickets/{number}",
                json={"short_description": "Not mine to change"},
                headers=headers,
            )
            assert edit.status_code == 404

            revise = client.post(
                f"/api/v1/support/employee/tickets/{number}/revisions",
                json={"reason": "Not mine to revise either"},
                headers=headers,
            )
            assert revise.status_code == 404


# ------------------------------------------------------------------
# Catalog requests (REQ family)
# ------------------------------------------------------------------

def _seed_catalog_item(pgdb, tenant_id):
    stored = requests_pg_insert(
        catalog_items,
        {
            "name": "Test Laptop",
            "key": "test-laptop",
            "short_description": "Request a laptop",
            "category": "Hardware",
            "audience": "employee",
            "active": True,
            "requires_approval": False,
            "fulfilment_group": "IT Support",
            "default_priority": 4,
            "form_schema": [],
            "tenant_id": tenant_id,
        },
        tenant_id,
    )

    return str(stored["_id"])


def _set_request_state(tenant_id, number, state):
    requests_pg_run(
        lambda pg: q.update_one(
            pg, service_requests, service_requests.c.number == number, set_={"state": state}
        ),
        tenant_id,
    )


def test_service_request_edit_and_revision(
    client, make_user, login, pgdb
):
    requester = _headers_for(make_user, login, "rev.req@example.com")

    # Reuse the tenant stamp API-created records carry.
    probe = _create_ticket(client, requester)["number"]
    tenant_id = records_pg_get(probe)["tenant_id"]

    item_id = _seed_catalog_item(pgdb, tenant_id)

    created = client.post(
        "/api/v1/portal/employee/requests",
        json={
            "catalog_item_id": item_id,
            "quantity": 1,
            "variables": {"model": "basic"},
        },
        headers=requester,
    )
    assert created.status_code == 201, created.text

    number = created.json()["number"]
    # No approval required -> straight to fulfilment: a controlled
    # version, so direct edit is refused.
    assert created.json()["state"] == "in_fulfilment"

    refused = client.patch(
        f"/api/v1/portal/employee/requests/{number}",
        json={"variables": {"model": "pro"}},
        headers=requester,
    )
    assert refused.status_code == 409

    # Waiting on the requester -> direct edit of the variables.
    _set_request_state(tenant_id, number, "pending_customer")

    edited = client.patch(
        f"/api/v1/portal/employee/requests/{number}",
        json={"variables": {"model": "pro"}, "quantity": 2},
        headers=requester,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["request_items"][0]["variables"] == {
        "model": "pro"
    }
    assert edited.json()["request_items"][0]["quantity"] == 2

    # Back under way -> changes become a linked revision.
    _set_request_state(tenant_id, number, "in_fulfilment")

    revised = client.post(
        f"/api/v1/portal/employee/requests/{number}/revisions",
        json={"reason": "Need the higher-spec model instead"},
        headers=requester,
    )
    assert revised.status_code == 201, revised.text
    assert revised.json()["number"] == f"{number}-V2"
    assert revised.json()["revision_of"] == number
    assert revised.json()["revision"] == 2
    assert revised.json()["request_items"][0]["variables"] == {
        "model": "pro"
    }

    # The original is untouched.
    parent = client.get(
        f"/api/v1/portal/employee/requests/{number}",
        headers=requester,
    )
    assert parent.json()["state"] == "in_fulfilment"

    # Only one open revision at a time.
    again = client.post(
        f"/api/v1/portal/employee/requests/{number}/revisions",
        json={"reason": "Another change of mind"},
        headers=requester,
    )
    assert again.status_code == 409
