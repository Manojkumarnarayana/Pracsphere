"""PR-067 v2 items 2 and 4: stable agenda-resolution links; notice and shorter-notice consent are confirmed facts.

Same synthetic shape as test_meeting_truthfulness: two directors who are the two members (51% / 49%), plus a third
member who is not a director, and a director who is not a member.
"""

from datetime import timedelta

from sqlalchemy import select

from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.shareholder_holding import ShareholderHolding
from app.models.shareholder_membership import ShareholderMembership
from app.models.shareholder_person import ShareholderPerson
from tests.test_meeting_truthfulness import FUTURE, TODAY, meeting
from tests.test_meeting_truthfulness import world as world  # noqa: F401 - pytest fixture


def _holdings(w, shares: dict[str, str], extra_member: str | None = None):
    with w.sessions() as db:
        if extra_member:
            holder = ShareholderPerson(tenant_id=w.ids["tenant"], name=extra_member, holder_type="INDIVIDUAL")
            db.add(holder)
            db.flush()
            db.add(ShareholderMembership(tenant_id=w.ids["tenant"], shareholder_id=holder.id, entity_id=w.ids["entity"], membership_status="ACTIVE"))
            db.flush()
        rows = db.execute(
            select(ShareholderMembership, ShareholderPerson).join(ShareholderPerson, ShareholderPerson.id == ShareholderMembership.shareholder_id)
            .where(ShareholderMembership.entity_id == w.ids["entity"])
        ).all()
        for membership, person in rows:
            if person.name in shares:
                db.add(ShareholderHolding(tenant_id=w.ids["tenant"], shareholder_id=person.id, membership_id=membership.id,
                                          share_class="EQUITY", shares_held=shares[person.name], status="ACTIVE"))
        # A director who is not a member.
        director = DirectorKmpPerson(tenant_id=w.ids["tenant"], name="DEMO DIRECTOR THREE", person_type="DIRECTOR")
        db.add(director)
        db.flush()
        db.add(DirectorKmpAppointment(tenant_id=w.ids["tenant"], person_id=director.id, entity_id=w.ids["entity"], designation="Director", appointment_status="ACTIVE"))
        db.commit()


# ------------------------------------------------------------------ item 2: agenda item <-> resolution


def test_resolution_links_to_an_agenda_item_of_its_own_meeting_only(world):
    egm = meeting(world, "EGM", on=FUTURE)
    other = meeting(world, "EGM", on=FUTURE)
    item = world.call("POST", f"/meetings/{egm['id']}/agenda", json={"title": "Increase in authorised share capital"}).json()
    foreign = world.call("POST", f"/meetings/{other['id']}/agenda", json={"title": "Something else"}).json()
    base = {"entity_id": str(world.ids["entity"]), "meeting_id": egm["id"], "resolution_type": "MEMBERS", "resolution_class": "ORDINARY",
            "subject": "Increase of authorised share capital to Rs. 10,00,000", "resolution_text": "RESOLVED THAT ..."}
    bad = world.call("POST", "/resolutions", json={**base, "agenda_item_id": foreign["id"]})
    assert bad.status_code == 422 and "different meeting" in bad.text
    ok = world.call("POST", "/resolutions", json={**base, "agenda_item_id": item["id"]})
    assert ok.status_code == 201, ok.text
    assert ok.json()["agenda_item_id"] == item["id"]
    # Linking later by PATCH, and unlinking.
    second = world.call("POST", "/resolutions", json={**base, "subject": "Alteration of Articles"}).json()
    assert second["agenda_item_id"] is None
    assert world.call("PATCH", f"/resolutions/{second['id']}", json={"agenda_item_id": foreign["id"]}).status_code == 422
    assert world.call("PATCH", f"/resolutions/{second['id']}", json={"agenda_item_id": item["id"]}).json()["agenda_item_id"] == item["id"]
    assert world.call("PATCH", f"/resolutions/{second['id']}", json={"agenda_item_id": None}).json()["agenda_item_id"] is None


# ------------------------------------------------------------------ item 4: notice and consent facts


def test_notice_dispatch_needs_a_mode_and_does_not_become_the_issue_date(world):
    m = meeting(world, "EGM", on=TODAY + timedelta(days=5))
    no_mode = world.call("POST", f"/meetings/{m['id']}/transitions", json={"action": "CONFIRM_NOTICE_DISPATCH", "actual_date": TODAY.isoformat()})
    assert no_mode.status_code == 422 and "how the notice was sent" in no_mode.text
    ok = world.call("POST", f"/meetings/{m['id']}/transitions", json={"action": "CONFIRM_NOTICE_DISPATCH", "actual_date": TODAY.isoformat(), "mode": "REGISTERED_POST"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["notice_date"] is None  # the issue date is not invented from the dispatch


def test_notice_period_is_worked_out_only_from_confirmed_dispatch_and_mode(world):
    m = meeting(world, "EGM", on=TODAY + timedelta(days=5), notice_date=TODAY.isoformat())
    view = world.call("GET", f"/meetings/{m['id']}/notice-consents").json()
    assert view["notice"]["days_given"] is None and view["notice"]["shorter_notice"] is None
    assert len(view["notice"]["unconfirmed"]) == 2
    world.call("POST", f"/meetings/{m['id']}/transitions", json={"action": "CONFIRM_NOTICE_DISPATCH", "actual_date": TODAY.isoformat(), "mode": "SPEED_POST"})
    notice = world.call("GET", f"/meetings/{m['id']}/notice-consents").json()["notice"]
    # Posted: served 48 hours later; clear days exclude both ends; 21 required.
    assert notice["served_on"] == (TODAY + timedelta(days=2)).isoformat()
    assert notice["days_given"] == 2 and notice["required_days"] == 21 and notice["shorter_notice"] is True
    assert "clear days" in notice["explanation"] and "s.101" in notice["explanation"]


def test_consent_comes_only_from_members_with_evidence_and_meets_the_rule_threshold(world):
    _holdings(world, {"DEMO DIRECTOR ONE": "5100", "DEMO DIRECTOR TWO": "4800", "OUTSIDE MEMBER": "100"}, extra_member="OUTSIDE MEMBER")
    m = meeting(world, "EGM", on=TODAY + timedelta(days=5))
    view = world.call("GET", f"/meetings/{m['id']}/notice-consents").json()
    names = [row["name"] for row in view["members"]]
    assert names == ["DEMO DIRECTOR ONE", "DEMO DIRECTOR TWO", "OUTSIDE MEMBER"]  # not DEMO DIRECTOR THREE (director only)
    summary = view["summary"]
    assert summary["eligible_members"] == 3 and summary["eligible_voting_shares"] == "10000"
    assert summary["consenting_members"] == 0 and summary["threshold_met"] is False  # nothing is assumed
    ids = {row["name"]: row["membership_id"] for row in view["members"]}
    no_evidence = world.call("PUT", f"/meetings/{m['id']}/notice-consents/{ids['DEMO DIRECTOR ONE']}", json={"received_on": TODAY.isoformat()})
    assert no_evidence.status_code == 422 and "evidence" in no_evidence.text
    future = world.call("PUT", f"/meetings/{m['id']}/notice-consents/{ids['DEMO DIRECTOR ONE']}", json={"received_on": (TODAY + timedelta(days=1)).isoformat(), "evidence_note": "Signed consent on file"})
    assert future.status_code == 422
    one = world.call("PUT", f"/meetings/{m['id']}/notice-consents/{ids['DEMO DIRECTOR ONE']}", json={"received_on": TODAY.isoformat(), "evidence_note": "Signed consent on file"}).json()
    # 1 of 3 members (not a majority in number), 51% of the shares (< 95%).
    assert one["summary"]["consenting_members"] == 1 and one["summary"]["threshold_met"] is False
    assert len(one["summary"]["reasons"]) == 2
    two = world.call("PUT", f"/meetings/{m['id']}/notice-consents/{ids['DEMO DIRECTOR TWO']}", json={"received_on": TODAY.isoformat(), "evidence_note": "Signed consent on file"}).json()
    # 2 of 3 (majority) holding 99% (>= 95%).
    assert two["summary"]["consenting_share_percent"] == "99.00%" and two["summary"]["threshold_met"] is True
    removed = world.call("DELETE", f"/meetings/{m['id']}/notice-consents/{ids['DEMO DIRECTOR TWO']}").json()
    assert removed["summary"]["threshold_met"] is False


def test_board_meetings_take_no_member_consents_and_non_members_cannot_consent(world):
    _holdings(world, {"DEMO DIRECTOR ONE": "5100", "DEMO DIRECTOR TWO": "4900"})
    board = meeting(world, "BOARD", on=FUTURE)
    egm = meeting(world, "EGM", on=FUTURE)
    member_id = world.call("GET", f"/meetings/{egm['id']}/notice-consents").json()["members"][0]["membership_id"]
    payload = {"received_on": TODAY.isoformat(), "evidence_note": "x"}
    assert world.call("PUT", f"/meetings/{board['id']}/notice-consents/{member_id}", json=payload).status_code == 422
    import uuid as _uuid
    assert world.call("PUT", f"/meetings/{egm['id']}/notice-consents/{_uuid.uuid4()}", json=payload).status_code == 422
