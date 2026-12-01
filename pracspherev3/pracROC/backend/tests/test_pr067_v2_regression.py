"""PR-067 v2 item 6A-C: regression checks through the real API (dummy company figures only).

A. capital hierarchy on create / edit with field-level problems; a valid save survives a reload
B. shareholding quantities, face value, totals and percentages; directors are not members; no silent classification
C. director DIN format (format only, never "verified"); incomplete director data in filing readiness
"""

from datetime import date
from decimal import Decimal

import pytest

from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.event_filing_workspace import EventFilingWorkspace
from app.models.share_capital_profile import ShareCapitalProfile
from app.models.share_class import ShareClass
from tests.pr067_world import close_world, make_world


@pytest.fixture
def world():
    w = make_world(authorised_capital="100000", paid_up_capital="100000")
    with w.sessions() as db:
        profile = ShareCapitalProfile(tenant_id=w.ids["tenant"], entity_id=w.ids["entity"], authorised_capital=Decimal(100000), issued_capital=Decimal(100000),
                                      subscribed_capital=Decimal(100000), paid_up_capital=Decimal(100000), currency="INR", status="ACTIVE")
        db.add(profile)
        db.flush()
        db.add(ShareClass(tenant_id=w.ids["tenant"], capital_profile_id=profile.id, class_code="EQ", class_name="Equity", security_type="EQUITY",
                          face_value=Decimal(10), authorised_shares=Decimal(10000), issued_shares=Decimal(10000), subscribed_shares=Decimal(10000), paid_up_shares=Decimal(10000)))
        db.commit()
    try:
        yield w
    finally:
        close_world()


def problems(response) -> set[str]:
    detail = response.json()["detail"]
    if isinstance(detail, dict) and "fields" in detail:
        return {f["field"] for f in detail["fields"]}
    if isinstance(detail, dict) and "field" in detail:
        return {detail["field"]}
    return set()


# ---------- A. capital ----------

@pytest.mark.parametrize("figures, bad", [
    ({"authorised_capital": "100000", "issued_capital": "200000"}, "issued_capital"),
    ({"authorised_capital": "100000", "issued_capital": "100000", "subscribed_capital": "150000"}, "subscribed_capital"),
    ({"authorised_capital": "100000", "subscribed_capital": "100000", "paid_up_capital": "120000"}, "paid_up_capital"),
    ({"authorised_capital": "-5"}, "authorised_capital"),
])
def test_share_capital_hierarchy_is_enforced_with_the_field_named(figures, bad):
    w = make_world()
    try:
        response = w.call("POST", "/share-capital", json={"entity_id": str(w.ids["entity"]), **figures})
        assert response.status_code == 422, response.text
        assert bad in problems(response)
    finally:
        close_world()


def test_valid_company_capital_saves_and_survives_a_reload(world):
    saved = world.call("PATCH", world.entity_path, json={"authorised_capital": "1,00,000", "paid_up_capital": "1,00,000"})
    assert saved.status_code == 200, saved.text
    again = world.call("GET", world.entity_path).json()
    assert again["authorised_capital"] == "100000" and again["paid_up_capital"] == "100000"
    refused = world.call("PATCH", world.entity_path, json={"paid_up_capital": "2,00,000"})
    assert refused.status_code == 422 and problems(refused) == {"paid_up_capital"}
    assert world.call("GET", world.entity_path).json()["paid_up_capital"] == "100000"


# ---------- B. shareholding ----------

def _member(world, name):
    person = world.call("POST", "/shareholders", json={"holder_type": "INDIVIDUAL", "name": name})
    assert person.status_code == 201, person.text
    membership = world.call("POST", f"/shareholders/{person.json()['id']}/memberships", json={"entity_id": str(world.ids["entity"]), "membership_status": "ACTIVE"})
    assert membership.status_code == 201, membership.text
    return person.json(), membership.json()


@pytest.mark.parametrize("shares, message", [("0", "more than zero"), ("-10", "more than zero"), ("10.5", "Fractional"), ("abc", "whole number")])
def test_holding_rejects_zero_negative_fractional_and_junk(world, shares, message):
    person, membership = _member(world, "DEMO MEMBER ONE")
    response = world.call("POST", f"/shareholders/{person['id']}/holdings", json={"membership_id": membership["id"], "share_class": "EQ", "shares_held": shares})
    assert response.status_code == 422, response.text
    assert problems(response) == {"shares_held"} and message in response.json()["detail"]["message"]


def test_holdings_total_cannot_exceed_subscribed_shares_and_face_value_must_match(world):
    one, m1 = _member(world, "DEMO DIRECTOR ONE")
    two, m2 = _member(world, "DEMO DIRECTOR TWO")
    ok = world.call("POST", f"/shareholders/{one['id']}/holdings", json={"membership_id": m1["id"], "share_class": "EQ", "shares_held": "5,100", "face_value": 10})
    assert ok.status_code == 201, ok.text
    assert ok.json()["shares_held"] == "5100"
    too_many = world.call("POST", f"/shareholders/{two['id']}/holdings", json={"membership_id": m2["id"], "share_class": "EQ", "shares_held": "5000"})
    assert too_many.status_code == 422 and "10,000" in too_many.json()["detail"]["message"]
    wrong_face = world.call("POST", f"/shareholders/{two['id']}/holdings", json={"membership_id": m2["id"], "share_class": "EQ", "shares_held": "4900", "face_value": 100})
    assert wrong_face.status_code == 422 and problems(wrong_face) == {"face_value"}
    assert world.call("POST", f"/shareholders/{two['id']}/holdings", json={"membership_id": m2["id"], "share_class": "EQ", "shares_held": "4900"}).status_code == 201

    overview = world.call("GET", f"{world.entity_path}/overview").json()
    assert overview["shareholder_count"] == 2
    roles = " | ".join(card["role"] for card in overview["key_people"])
    assert "51%" in roles and "49%" in roles


def test_classification_is_not_assigned_silently_and_directors_are_not_members(world):
    person, membership = _member(world, "DEMO MEMBER UNCLASSIFIED")
    assert membership["promoter_status"] is None
    director = world.call("POST", "/directors-kmp", json={"name": "DEMO DIRECTOR THREE", "din": "01234567",
                                                           "appointment": {"entity_id": str(world.ids["entity"]), "designation": "Director", "appointment_date": "2026-04-01"}})
    assert director.status_code == 201, director.text
    overview = world.call("GET", f"{world.entity_path}/overview").json()
    assert overview["shareholder_count"] == 1 and overview["director_count"] == 1
    register = world.call("GET", "/shareholders/register", params={"entity_id": str(world.ids["entity"])})
    if register.status_code == 200:
        assert all(row.get("promoter_status") in (None, "") for row in register.json())


# ---------- C. directors ----------

@pytest.mark.parametrize("din", ["1234", "ABCDEFGH", "123456789", "0123 4567"])
def test_din_format_is_checked_on_create_and_edit(world, din):
    created = world.call("POST", "/directors-kmp", json={"name": "DEMO DIRECTOR BAD DIN", "din": din})
    assert created.status_code == 422, created.text
    assert created.json()["detail"]["field"] == "din" and "not verified with MCA" in created.json()["detail"]["message"]
    good = world.call("POST", "/directors-kmp", json={"name": "DEMO DIRECTOR GOOD DIN", "din": "07654321"})
    assert good.status_code == 201
    edited = world.call("PATCH", f"/directors-kmp/{good.json()['id']}", json={"din": din})
    assert edited.status_code == 422 and edited.json()["detail"]["field"] == "din"


def test_a_well_formed_din_is_never_recorded_as_verified(world):
    created = world.call("POST", "/directors-kmp", json={"name": "DEMO DIRECTOR SYNTHETIC", "din": "00000001"})
    assert created.status_code == 201
    statuses = world.call("GET", "/directors-kmp/compliance-statuses").json()
    row = next(s for s in statuses if s["person_id"] == created.json()["id"])
    assert row["din_status"] is None


def test_filing_readiness_names_incomplete_director_data(world):
    with world.sessions() as db:
        tenant, entity = world.ids["tenant"], world.ids["entity"]
        no_din = DirectorKmpPerson(tenant_id=tenant, name="DEMO DIRECTOR ONE", person_type="DIRECTOR", din=None)
        bad_din = DirectorKmpPerson(tenant_id=tenant, name="DEMO DIRECTOR TWO", person_type="DIRECTOR", din="12AB")  # legacy row
        db.add_all([no_din, bad_din])
        db.flush()
        db.add(DirectorKmpAppointment(tenant_id=tenant, person_id=no_din.id, entity_id=entity, designation="Director", appointment_status="ACTIVE"))
        db.add(DirectorKmpAppointment(tenant_id=tenant, person_id=bad_din.id, entity_id=entity, designation="Director", appointment_status="ACTIVE", appointment_date=date(2026, 4, 1)))
        ws = EventFilingWorkspace(tenant_id=tenant, entity_id=entity, event_type="AUTHORISED_CAPITAL_INCREASE", event_category="SHARE_CAPITAL",
                                  event_date=date(2026, 11, 20), form_code="SH-7", workspace_status="OPEN", readiness_status="NOT_READY")
        db.add(ws)
        db.commit()
        ws_id = ws.id
    body = world.call("GET", f"/event-filings/{ws_id}/forms/SH-7/readiness").json()
    by_code = {b["code"]: b for b in body["blockers"]}
    assert "DEMO DIRECTOR ONE (DIN, appointment date)" in by_code["DIRECTOR_DATA_INCOMPLETE"]["message"]
    assert "DEMO DIRECTOR TWO" in by_code["DIN_FORMAT_INVALID"]["message"]
    assert body["ready"] is False
