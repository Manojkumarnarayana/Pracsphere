"""PR-067 issue 11: overview summaries read the registers and report missing director data."""

import pytest

from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.shareholder_holding import ShareholderHolding
from app.models.shareholder_membership import ShareholderMembership
from app.models.shareholder_person import ShareholderPerson
from tests.pr067_world import close_world, make_world


@pytest.fixture
def world():
    w = make_world(authorised_capital="100000", paid_up_capital="100000")
    with w.sessions() as db:
        tenant, entity = w.ids["tenant"], w.ids["entity"]
        for name, shares in (("DEMO DIRECTOR ONE", "5100"), ("DEMO DIRECTOR TWO", "4900")):
            director = DirectorKmpPerson(tenant_id=tenant, name=name, person_type="DIRECTOR", din=None)
            db.add(director)
            db.flush()
            # Appointment recorded without a date, as on the dummy company.
            db.add(DirectorKmpAppointment(tenant_id=tenant, person_id=director.id, entity_id=entity, designation="DIRECTOR", appointment_status="ACTIVE"))
            holder = ShareholderPerson(tenant_id=tenant, name=name)
            db.add(holder)
            db.flush()
            membership = ShareholderMembership(tenant_id=tenant, shareholder_id=holder.id, entity_id=entity, membership_status="ACTIVE")
            db.add(membership)
            db.flush()
            db.add(ShareholderHolding(tenant_id=tenant, shareholder_id=holder.id, membership_id=membership.id, shares_held=shares))
        db.commit()
    try:
        yield w
    finally:
        close_world()


def test_overview_counts_registered_members_and_flags_director_gaps(world):
    response = world.call("GET", f"{world.entity_path}/overview")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["shareholder_count"] == 2
    assert body["director_count"] == 2
    kinds = sorted(issue["kind"] for issue in body["open_issues"])
    assert kinds.count("DIN_MISSING") == 2
    assert kinds.count("APPOINTMENT_DATE_MISSING") == 2


def _comparison_field(world, key):
    response = world.call("GET", f"{world.entity_path}/company-master-comparison")
    assert response.status_code == 200, response.text
    return next(f for f in response.json()["fields"] if f["field"] == key)


def test_capital_and_membership_members_come_from_the_register(world):
    """v2 item 5: the Capital & Membership section and the summary use the same register count."""
    members = _comparison_field(world, "number_of_members")
    assert members["internal_value"] == "2"
    assert "register of members" in members["source_note"]
    assert members["discrepancy"] is None
    assert members["can_accept"] is False
    overview = world.call("GET", f"{world.entity_path}/overview").json()
    assert overview["shareholder_count"] == int(members["internal_value"])


def test_profile_member_figure_that_disagrees_is_shown_with_an_action(world):
    from app.models.company_profile import CompanyProfile

    with world.sessions() as db:
        db.add(CompanyProfile(tenant_id=world.ids["tenant"], entity_id=world.ids["entity"], number_of_members="7"))
        db.commit()
    members = _comparison_field(world, "number_of_members")
    assert members["internal_value"] == "2"
    assert "profile says 7" in members["discrepancy"].lower() and "register" in members["discrepancy"]


def test_member_count_refreshes_after_a_register_change(world):
    with world.sessions() as db:
        membership = db.query(ShareholderMembership).filter_by(entity_id=world.ids["entity"]).first()
        membership.membership_status = "CEASED"
        db.commit()
    assert _comparison_field(world, "number_of_members")["internal_value"] == "1"
    assert world.call("GET", f"{world.entity_path}/overview").json()["shareholder_count"] == 1


def test_capital_register_and_master_disagreement_is_flagged(world):
    from app.models.share_capital_profile import ShareCapitalProfile

    with world.sessions() as db:
        db.add(ShareCapitalProfile(tenant_id=world.ids["tenant"], entity_id=world.ids["entity"], authorised_capital="200000", paid_up_capital="100000"))
        db.commit()
    authorised = _comparison_field(world, "authorised_capital")
    assert "Share capital register" in authorised["discrepancy"]
    assert _comparison_field(world, "paid_up_capital")["discrepancy"] is None
