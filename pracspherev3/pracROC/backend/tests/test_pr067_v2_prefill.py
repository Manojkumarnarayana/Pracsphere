"""PR-067 v2 item 3: one source of company facts for documents, work orders and SH-7 prefill.

Dummy company: authorised / issued / subscribed / paid-up Rs.1,00,000 in 10,000 equity shares of Rs.10; proposal
Rs.10,00,000 on the capital-increase work order (increase Rs.9,00,000, 1,00,000 shares, 90,000 additional).
"""

from decimal import Decimal

import pytest

from app.models.entity_address import EntityAddress
from app.models.share_capital_profile import ShareCapitalProfile
from app.models.share_class import ShareClass
from tests.pr067_world import close_world, make_world

CIN = "U62099TS2026PTC123456"


def _seed(w, *, with_cin=True, with_office=True):
    with w.sessions() as db:
        profile = ShareCapitalProfile(tenant_id=w.ids["tenant"], entity_id=w.ids["entity"], authorised_capital=Decimal(100000), issued_capital=Decimal(100000),
                                      subscribed_capital=Decimal(100000), paid_up_capital=Decimal(100000), currency="INR", status="ACTIVE")
        db.add(profile)
        db.flush()
        db.add(ShareClass(tenant_id=w.ids["tenant"], capital_profile_id=profile.id, class_code="EQ", class_name="Equity", security_type="EQUITY",
                          face_value=Decimal(10), authorised_shares=Decimal(10000), issued_shares=Decimal(10000), subscribed_shares=Decimal(10000), paid_up_shares=Decimal(10000)))
        if with_office:
            db.add(EntityAddress(tenant_id=w.ids["tenant"], entity_id=w.ids["entity"], address_type="REGISTERED", line1="1-2-3 Demo Street", city="Hyderabad",
                                 state="Telangana", postal_code="500001", country="India", is_primary=True))
        db.commit()
        w.ids["profile"] = profile.id


@pytest.fixture
def world():
    w = make_world(authorised_capital="100000", paid_up_capital="100000", cin=CIN, email="demo@example.test")
    _seed(w)
    try:
        yield w
    finally:
        close_world()


def facts_of(w, **params):
    response = w.call("GET", f"{w.entity_path}/document-facts", params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    return body, {f["key"]: f for f in body["facts"]}


def test_facts_without_a_work_order_show_current_capital_and_no_proposal(world):
    body, facts = facts_of(world)
    assert facts["company_name"]["value"].startswith("ZZZ DEMO QA")
    assert facts["cin"]["value"] == CIN and facts["cin"]["source"] == "Company Master"
    assert "Hyderabad" in facts["registered_office"]["value"]
    assert facts["current_authorised_capital"] == {**facts["current_authorised_capital"], "value": "100000", "source": "Share capital register", "status": "KNOWN"}
    assert facts["face_value"]["value"] == "10"
    assert facts["current_authorised_shares"]["value"] == "10000"
    assert facts["current_paid_up_shares"]["value"] == "10000" and "Calculated" in facts["current_paid_up_shares"]["source"]
    assert facts["new_authorised_capital"]["status"] == "MISSING"
    assert "work order" in facts["new_authorised_capital"]["action"]


def test_proposal_figures_come_only_from_the_work_order_and_are_labelled_proposed(world):
    order = world.call("POST", f"{world.entity_path}/capital-increase", json={"new_authorised_capital": "1000000", "aoa_has_power": "Yes"}).json()
    body, facts = facts_of(world, workspace_id=order["id"])
    assert facts["new_authorised_capital"]["value"] == "1000000"
    assert facts["new_authorised_capital"]["status"] == "PROPOSED"
    assert "proposed, not yet approved" in facts["new_authorised_capital"]["source"]
    assert facts["increase_amount"]["value"] == "900000"
    assert facts["new_authorised_shares"]["value"] == "100000"
    assert facts["additional_shares"]["value"] == "90000"
    # Current capital is still the register's; nothing was written.
    assert facts["current_authorised_capital"]["value"] == "100000"
    with world.sessions() as db:
        assert db.get(ShareCapitalProfile, world.ids["profile"]).authorised_capital == Decimal(100000)
    # The resolution date is not taken from a planned date.
    assert facts["resolution_date"]["status"] == "MISSING"


def test_master_and_register_disagreement_is_reported(world):
    from app.models.entity import Entity

    with world.sessions() as db:
        db.get(Entity, world.ids["entity"]).authorised_capital = "500000"
        db.commit()
    body, facts = facts_of(world)
    assert facts["current_authorised_capital"]["value"] == "100000"
    assert any("Company Master says 500000" in c["message"] for c in body["conflicts"])


def test_missing_cin_and_office_are_named_with_a_task_and_never_invented():
    w = make_world(authorised_capital="100000", paid_up_capital="100000")
    try:
        _seed(w, with_office=False)
        body, facts = facts_of(w)
        assert facts["cin"]["value"] is None and facts["cin"]["status"] == "MISSING"
        assert "Certificate of Incorporation" in facts["cin"]["action"]
        assert facts["registered_office"]["status"] == "MISSING"
        assert {"cin", "company_email", "registered_office"} <= {m["key"] for m in body["missing"]}
    finally:
        close_world()


def _prepared_sh7(world):
    order = world.call("POST", f"{world.entity_path}/capital-increase", json={"new_authorised_capital": "1000000", "aoa_has_power": "Yes"}).json()
    prepared = world.call("POST", f"/event-filings/{order['id']}/forms/SH-7/prepare")
    assert prepared.status_code == 200, prepared.text
    return order, prepared.json()["instance_id"]


def test_sh7_fill_from_company_records_fills_known_values_with_sources(world):
    _, instance_id = _prepared_sh7(world)
    proposal = world.call("POST", f"/mca/form-instances/{instance_id}/prefill", json={})
    assert proposal.status_code == 200, proposal.text
    fields = {f["field_key"]: f for f in proposal.json()["fields"]}
    expect = {
        "company.cin": CIN,
        "company.email": "demo@example.test",
        "capital.existing_authorised": 100000,
        "capital.revised_authorised": 1000000,
        "capital.difference": 900000,
        "additional.equity_shares": 90000,
        "additional.equity_nominal": 10,
        "revised.authorised.equity.shares": 100000,
        "revised.paid_up.equity.amount": 100000,
        "revised.paid_up.equity.shares": 10000,
    }
    for key, value in expect.items():
        assert fields[key]["status"] == "PROPOSED", (key, fields[key])
        assert fields[key]["proposed_value"] == value, (key, fields[key])
    assert fields["company.name"]["proposed_value"].startswith("ZZZ DEMO QA")
    assert "Hyderabad" in fields["company.registered_office"]["proposed_value"]
    assert fields["capital.existing_authorised"]["source_label"] == "Share capital register"
    assert fields["capital.revised_authorised"]["proposed_only"] is True
    assert fields["company.cin"]["source_label"] == "Company Master"
    assert fields["resolution.date"]["status"] == "UNRESOLVED" and fields["resolution.date"]["action"]

    applied = world.call("POST", f"/mca/form-instances/{instance_id}/prefill/apply", json={})
    assert applied.status_code == 200, applied.text
    assert len(applied.json()["applied"]) >= len(expect)
    with world.sessions() as db:
        assert db.get(ShareCapitalProfile, world.ids["profile"]).authorised_capital == Decimal(100000)


def test_prefill_keeps_a_value_the_preparer_typed(world):
    import json

    _, instance_id = _prepared_sh7(world)
    assert world.call("PATCH", f"/mca/form-instances/{instance_id}", json={"data_json": json.dumps({"company.email": "typed@example.test"})}).status_code == 200
    fields = {f["field_key"]: f for f in world.call("POST", f"/mca/form-instances/{instance_id}/prefill", json={}).json()["fields"]}
    assert fields["company.email"]["status"] == "HAS_VALUE"
    world.call("POST", f"/mca/form-instances/{instance_id}/prefill/apply", json={})
    data = json.loads(world.call("GET", f"/mca/form-instances/{instance_id}").json()["data_json"])
    assert data["company.email"] == "typed@example.test"
    assert data["company.cin"] == CIN


def test_tenant_on_an_older_sh7_version_picks_up_the_current_one(world):
    from sqlalchemy import select

    from app.forms.loader import import_document, load_documents
    from app.models.mca_form_definition import McaFormDefinition
    from app.models.mca_form_version import McaFormVersion

    doc = load_documents(form_codes={"SH-7"})[0]
    old = {**doc, "versions": [{**doc["versions"][0], "is_current": True}]}
    with world.sessions() as db:
        import_document(db, world.ids["tenant"], old)
        db.commit()
    _, instance_id = _prepared_sh7(world)
    with world.sessions() as db:
        current = db.execute(select(McaFormVersion).join(McaFormDefinition, McaFormDefinition.id == McaFormVersion.form_definition_id)
                             .where(McaFormDefinition.form_code == "SH-7", McaFormVersion.is_current.is_(True))).scalar_one()
        assert current.version_code == next(v["version_code"] for v in doc["versions"] if v.get("is_current"))
