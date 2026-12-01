"""Staged attachment lifecycle for the portal request forms.

Files upload to a staging area while the form is being drafted, then
get claimed onto the record submit creates. Covers ownership, the
delete path, and that unclaimed/staged files never leak into record
attachment listings.
"""


def _headers_for(make_user, login, email):
    return login(make_user(email, ["employee"], persona="employee"))


def _stage_file(client, headers, name="mockup.png", content=b"fake-png-bytes"):
    response = client.post(
        "/api/v1/support/employee/attachments/staged",
        files={"file": (name, content, "image/png")},
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()


def _create_change_ticket(client, headers):
    response = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": "Redesign the About section",
            "description": "Current behaviour:\nOld page.\n\nRequested behaviour:\nNew page.",
            "category": "Change Request",
            "request_type": "change",
            "impact": 3,
            "urgency": 3,
            "priority": 4,
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text

    return response.json()["number"]


def test_stage_claim_and_list(client, make_user, login):
    requester = _headers_for(make_user, login, "staged.req1@example.com")

    staged = _stage_file(client, requester)
    assert staged["filename"] == "mockup.png"
    assert staged["size"] == len(b"fake-png-bytes")

    number = _create_change_ticket(client, requester)

    # Staged files are invisible on the record until claimed.
    listing = client.get(
        f"/api/v1/support/employee/records/{number}/attachments",
        headers=requester,
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 0

    claim = client.post(
        f"/api/v1/support/employee/records/{number}/attachments/claim",
        json={"staged_ids": [staged["id"]]},
        headers=requester,
    )
    assert claim.status_code == 200, claim.text
    assert claim.json()["total"] == 1
    assert claim.json()["items"][0]["record_number"] == number
    assert claim.json()["items"][0]["filename"] == "mockup.png"

    listing = client.get(
        f"/api/v1/support/employee/records/{number}/attachments",
        headers=requester,
    )
    assert listing.json()["total"] == 1

    # The claimed file downloads with its original bytes.
    download = client.get(
        f"/api/v1/support/employee/records/{number}/attachments/{staged['id']}",
        headers=requester,
    )
    assert download.status_code == 200
    assert download.content == b"fake-png-bytes"

    # A second claim of the same id is a no-op (no longer staged).
    again = client.post(
        f"/api/v1/support/employee/records/{number}/attachments/claim",
        json={"staged_ids": [staged["id"]]},
        headers=requester,
    )
    assert again.status_code == 200
    assert again.json()["total"] == 0


def test_staged_delete_and_ownership(client, make_user, login):
    owner = _headers_for(make_user, login, "staged.owner@example.com")
    stranger = _headers_for(make_user, login, "staged.other@example.com")

    staged = _stage_file(client, owner)

    # Someone else can neither delete nor claim another user's staged file.
    refused = client.delete(
        f"/api/v1/support/employee/attachments/staged/{staged['id']}",
        headers=stranger,
    )
    assert refused.status_code == 404

    number = _create_change_ticket(client, stranger)
    hijack = client.post(
        f"/api/v1/support/employee/records/{number}/attachments/claim",
        json={"staged_ids": [staged["id"]]},
        headers=stranger,
    )
    assert hijack.status_code == 200
    assert hijack.json()["total"] == 0

    # The owner removes it; a repeat delete 404s.
    deleted = client.delete(
        f"/api/v1/support/employee/attachments/staged/{staged['id']}",
        headers=owner,
    )
    assert deleted.status_code == 204

    repeat = client.delete(
        f"/api/v1/support/employee/attachments/staged/{staged['id']}",
        headers=owner,
    )
    assert repeat.status_code == 404


def test_staged_upload_limits(client, make_user, login):
    requester = _headers_for(make_user, login, "staged.limits@example.com")

    empty = client.post(
        "/api/v1/support/employee/attachments/staged",
        files={"file": ("empty.txt", b"", "text/plain")},
        headers=requester,
    )
    assert empty.status_code == 400

    oversized = client.post(
        "/api/v1/support/employee/attachments/staged",
        files={"file": ("big.bin", b"x" * (5 * 1024 * 1024 + 1), "application/octet-stream")},
        headers=requester,
    )
    assert oversized.status_code == 413

    # Bogus ids in a claim are skipped, not fatal.
    number = _create_change_ticket(client, requester)
    claim = client.post(
        f"/api/v1/support/employee/records/{number}/attachments/claim",
        json={"staged_ids": ["not-an-object-id"]},
        headers=requester,
    )
    assert claim.status_code == 200
    assert claim.json()["total"] == 0
