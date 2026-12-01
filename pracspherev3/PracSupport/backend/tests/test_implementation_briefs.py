"""End-to-end tests for the governed implementation-brief workflow.

Covers the full review route (Requester -> Agent -> BPM -> Developer ->
Scrum Master), version immutability, stage authorisation, rejection /
restart, clarifications, references and the audit feed.
"""

BRIEF_CONTENT = (
    "Redesign the About section using the attached desktop and mobile "
    "mockups. Keep the white background, navy typography, amber accents "
    "and responsive components. Preserve existing SEO content and use "
    "reusable React components."
)


def _headers_for(make_user, login, email, roles, persona):
    return login(make_user(email, roles, persona=persona))


def _create_change_ticket(client, headers, title="Redesign VR Filings About section"):
    response = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": title,
            "description": "Current behaviour:\nOld about page.\n\nRequested behaviour:\nNew about page.",
            "category": "Change Request",
            "request_type": "change",
            "impact": 3,
            "urgency": 3,
            "priority": 3,
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()["number"]


def _create_brief(client, headers, number, summary="Initial implementation brief"):
    response = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={
            "content": BRIEF_CONTENT,
            "summary": summary,
            "references": [
                {
                    "label": "Desktop mockup",
                    "url": "https://example.com/desktop.png",
                }
            ],
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_requester_creates_v1(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req1@example.com", ["employee"], "employee"
    )

    number = _create_change_ticket(client, requester)
    brief = _create_brief(client, requester, number)

    assert brief["status"] == "in_review"
    assert brief["active_stage"] == "agent"
    assert brief["current_version"] == 1
    assert brief["latest"]["version"] == 1
    assert brief["latest"]["status"] == "current"
    assert brief["latest"]["content"] == BRIEF_CONTENT
    assert brief["viewer"]["is_requester"] is True
    assert brief["viewer"]["can_create_version"] is False

    stages = {item["key"]: item for item in brief["stages"]}
    assert stages["requester"]["status"] == "done"
    assert stages["requester"]["status_label"] == "Submitted"
    assert stages["agent"]["status"] == "active"
    assert stages["agent"]["status_label"] == "Pending suggestions"
    assert stages["scrum_master"]["status_label"] == "Pending planning"

    # Double submission is refused: versions are additive, briefs are not.
    retry = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={"content": BRIEF_CONTENT},
        headers=requester,
    )
    assert retry.status_code == 409


def test_brief_requires_change_ticket_and_ownership(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req2@example.com", ["employee"], "employee"
    )
    stranger = _headers_for(
        make_user, login, "brief.other@example.com", ["employee"], "employee"
    )

    # Not a change request -> no brief.
    incident = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": "Laptop will not boot today",
            "description": "It stopped working.",
            "category": "Hardware",
            "request_type": "incident",
        },
        headers=requester,
    )
    assert incident.status_code == 201

    refused = client.post(
        f"/api/v1/implementation-briefs/{incident.json()['number']}",
        json={"content": BRIEF_CONTENT},
        headers=requester,
    )
    assert refused.status_code == 404

    number = _create_change_ticket(client, requester)

    # Only the requester submits v1.
    refused = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={"content": BRIEF_CONTENT},
        headers=stranger,
    )
    assert refused.status_code == 403

    _create_brief(client, requester, number)

    # Another employee cannot even see the brief (404, not 403).
    hidden = client.get(
        f"/api/v1/implementation-briefs/{number}",
        headers=stranger,
    )
    assert hidden.status_code == 404


def test_full_review_route(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req3@example.com", ["employee"], "employee"
    )
    agent = _headers_for(
        make_user, login, "brief.agent@example.com", ["service_agent"], "agent"
    )
    bpm = _headers_for(
        make_user,
        login,
        "brief.bpm@example.com",
        ["business_process_manager"],
        "agent",
    )
    developer = _headers_for(
        make_user, login, "brief.dev@example.com", ["developer"], "developer"
    )
    scrum = _headers_for(
        make_user, login, "brief.sm@example.com", ["scrum_master"], "developer"
    )

    number = _create_change_ticket(client, requester)
    _create_brief(client, requester, number)

    base = f"/api/v1/implementation-briefs/{number}"

    # The agent can read via permission and comment.
    detail = client.get(base, headers=agent)
    assert detail.status_code == 200
    assert detail.json()["viewer"]["can_decide_stage"] is True

    comment = client.post(
        f"{base}/comments",
        json={"body": "Please confirm the amber accent hex values."},
        headers=agent,
    )
    assert comment.status_code == 201

    # A later-stage role cannot act while the agent stage is active.
    refused = client.post(
        f"{base}/stage-decision",
        json={"decision": "approve"},
        headers=developer,
    )
    assert refused.status_code == 403

    refused = client.post(
        f"{base}/versions",
        json={"content": BRIEF_CONTENT, "summary": "Too early"},
        headers=bpm,
    )
    assert refused.status_code == 403

    # Agent revision -> v2, route moves to BPM.
    revised = client.post(
        f"{base}/versions",
        json={
            "content": BRIEF_CONTENT + " Add a responsive image grid.",
            "summary": "Agent suggestions: responsive image grid",
        },
        headers=agent,
    )
    assert revised.status_code == 201
    assert revised.json()["current_version"] == 2
    assert revised.json()["active_stage"] == "bpm"

    stages = {item["key"]: item for item in revised.json()["stages"]}
    assert stages["agent"]["status_label"] == "Suggestions added"

    # BPM validates by approval (no content change needed).
    approved = client.post(
        f"{base}/stage-decision",
        json={"decision": "approve", "note": "Business rules unaffected."},
        headers=bpm,
    )
    assert approved.status_code == 200
    assert approved.json()["active_stage"] == "developer"
    stages = {item["key"]: item for item in approved.json()["stages"]}
    assert stages["bpm"]["status_label"] == "Approved"

    # Developer adds the technical solution as v3.
    estimated = client.post(
        f"{base}/versions",
        json={
            "content": BRIEF_CONTENT + " Estimate: 5 days, React + antd.",
            "summary": "Technical approach and 5 day estimate",
        },
        headers=developer,
    )
    assert estimated.status_code == 201
    assert estimated.json()["active_stage"] == "scrum_master"

    # A plain approval is not how planning closes.
    refused = client.post(
        f"{base}/stage-decision",
        json={"decision": "approve"},
        headers=scrum,
    )
    assert refused.status_code == 409

    # Since DB07, a ready decision needs a real Delivery project: the
    # planning transition creates the engineering work item.
    refused = client.post(
        f"{base}/plan-decision",
        json={"decision": "ready_for_sprint", "note": "Sprint 42"},
        headers=scrum,
    )
    assert refused.status_code == 400
    assert "project" in refused.json()["detail"].lower()

    project = client.post(
        "/api/v1/delivery/projects",
        headers=developer,
        json={"name": "Brief Route Project", "key": "BRP"},
    )
    assert project.status_code in (201, 409)

    planned = client.post(
        f"{base}/plan-decision",
        json={
            "decision": "ready_for_sprint",
            "note": "Sprint 42",
            "project_key": "BRP",
        },
        headers=scrum,
    )
    assert planned.status_code == 200
    body = planned.json()
    assert body["status"] == "planned"
    assert body["final_decision"] == "ready_for_sprint"
    assert body["active_stage"] is None
    assert body["work_item_key"], "planning must create engineering work"
    stages = {item["key"]: item for item in body["stages"]}
    assert stages["scrum_master"]["status_label"] == "Ready for sprint"

    # Version history is complete and immutable.
    versions = client.get(f"{base}/versions", headers=requester)
    assert versions.status_code == 200
    items = versions.json()["items"]
    assert [item["version"] for item in items] == [3, 2, 1]
    assert items[0]["status"] == "current"
    assert {item["status"] for item in items[1:]} == {"superseded"}
    assert items[2]["content"] == BRIEF_CONTENT
    assert items[0]["role"] == "developer"

    # Audit feed captured every transition.
    events = client.get(f"{base}/events", headers=agent)
    assert events.status_code == 200
    kinds = [item["kind"] for item in events.json()["items"]]
    assert kinds.count("version_created") == 3
    assert "stage_approved" in kinds
    assert "final_decision" in kinds
    assert "comment" in kinds


def test_rejection_then_requester_restart(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req4@example.com", ["employee"], "employee"
    )
    agent = _headers_for(
        make_user, login, "brief.agent2@example.com", ["service_agent"], "agent"
    )

    number = _create_change_ticket(client, requester)
    _create_brief(client, requester, number)

    base = f"/api/v1/implementation-briefs/{number}"

    rejected = client.post(
        f"{base}/stage-decision",
        json={"decision": "reject", "note": "Scope is far too broad."},
        headers=agent,
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["active_stage"] is None

    # While rejected, the requester (and only the requester) restarts
    # the review with a new version.
    refused = client.post(
        f"{base}/versions",
        json={"content": BRIEF_CONTENT, "summary": "Agent restart"},
        headers=agent,
    )
    assert refused.status_code == 403

    restarted = client.post(
        f"{base}/versions",
        json={
            "content": BRIEF_CONTENT + " Narrowed to the hero banner only.",
            "summary": "Narrowed scope after rejection",
        },
        headers=requester,
    )
    assert restarted.status_code == 201
    body = restarted.json()
    assert body["status"] == "in_review"
    assert body["active_stage"] == "agent"
    assert body["current_version"] == 2

    stages = {item["key"]: item for item in body["stages"]}
    assert stages["agent"]["status"] == "active"
    assert stages["developer"]["status"] == "pending"


def test_clarifications_and_references(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req5@example.com", ["employee"], "employee"
    )
    agent = _headers_for(
        make_user, login, "brief.agent3@example.com", ["service_agent"], "agent"
    )

    number = _create_change_ticket(client, requester)
    _create_brief(client, requester, number)

    base = f"/api/v1/implementation-briefs/{number}"

    # Clarifications flow from reviewers to the requester, not back.
    refused = client.post(
        f"{base}/comments",
        json={"body": "What does this mean?", "kind": "clarification"},
        headers=requester,
    )
    assert refused.status_code == 400

    asked = client.post(
        f"{base}/comments",
        json={
            "body": "Which pages must keep the current SEO copy?",
            "kind": "clarification",
        },
        headers=agent,
    )
    assert asked.status_code == 201

    answered = client.post(
        f"{base}/comments",
        json={"body": "Only /about and /about/team."},
        headers=requester,
    )
    assert answered.status_code == 201

    added = client.post(
        f"{base}/references",
        json={"label": "Mobile mockup", "url": "https://example.com/m.png"},
        headers=requester,
    )
    assert added.status_code == 201
    labels = [item["label"] for item in added.json()["references"]]
    assert "Mobile mockup" in labels

    events = client.get(f"{base}/events", headers=requester)
    kinds = [item["kind"] for item in events.json()["items"]]
    assert "clarification" in kinds
    assert "reference_added" in kinds


def test_request_attachments_follow_brief_access(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req7@example.com", ["employee"], "employee"
    )
    agent = _headers_for(
        make_user, login, "brief.agent5@example.com", ["service_agent"], "agent"
    )
    stranger = _headers_for(
        make_user, login, "brief.other2@example.com", ["employee"], "employee"
    )

    number = _create_change_ticket(client, requester)

    # The requester uploads a mockup on the change request itself.
    uploaded = client.post(
        f"/api/v1/support/employee/records/{number}/attachments",
        files={"file": ("mockup.png", b"\x89PNG mock bytes", "image/png")},
        headers=requester,
    )
    assert uploaded.status_code == 201, uploaded.text

    # An internal-note file exists on the same record; it must never
    # surface through the brief.
    internal = client.post(
        f"/api/v1/support/agent/requests/{number}/attachments",
        params={"visibility": "internal"},
        files={"file": ("triage-notes.txt", b"internal", "text/plain")},
        headers=agent,
    )
    assert internal.status_code == 201, internal.text

    _create_brief(client, requester, number)

    base = f"/api/v1/implementation-briefs/{number}"

    # Reviewers see the requester-visible uploads through the brief.
    listing = client.get(f"{base}/attachments", headers=agent)
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert [item["filename"] for item in items] == ["mockup.png"]
    assert items[0]["content_type"] == "image/png"

    download = client.get(
        f"{base}/attachments/{items[0]['id']}", headers=agent
    )
    assert download.status_code == 200
    assert download.content == b"\x89PNG mock bytes"
    assert download.headers["content-type"].startswith("image/png")

    # The requester reads through ownership, no reviewer permission.
    assert (
        client.get(f"{base}/attachments", headers=requester).status_code
        == 200
    )

    # No brief access -> 404 (numbers cannot be probed), and the
    # internal file 404s even for readers.
    assert (
        client.get(f"{base}/attachments", headers=stranger).status_code
        == 404
    )
    hidden = client.get(
        f"{base}/attachments/{internal.json()['id']}", headers=agent
    )
    assert hidden.status_code == 404


def test_brief_list_requires_review_permission(client, make_user, login):
    requester = _headers_for(
        make_user, login, "brief.req6@example.com", ["employee"], "employee"
    )
    agent = _headers_for(
        make_user, login, "brief.agent4@example.com", ["service_agent"], "agent"
    )

    number = _create_change_ticket(client, requester)
    _create_brief(client, requester, number)

    refused = client.get(
        "/api/v1/implementation-briefs",
        headers=requester,
    )
    assert refused.status_code == 403

    listing = client.get(
        "/api/v1/implementation-briefs?stage=agent",
        headers=agent,
    )
    assert listing.status_code == 200
    numbers = [item["number"] for item in listing.json()["items"]]
    assert number in numbers
