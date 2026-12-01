"""gap1 P2-03: corporate transactions raise one checklist job, check consistency across records and update the
registers once. Runs against the real app on in-memory SQLite (fixture world from test_work_orders)."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models.company_charge import CompanyCharge
from app.models.company_office_history import CompanyOfficeHistory
from app.models.corporate_transaction import CorporateTransactionEvent
from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_compliance_status import DirectorKmpComplianceStatus
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.entity import Entity
from app.models.entity_address import EntityAddress
from app.models.share_capital_history import ShareCapitalHistory
from app.models.share_capital_profile import ShareCapitalProfile
from app.models.share_capital_transaction import ShareCapitalTransaction
from app.models.share_class import ShareClass
from app.models.shareholder_holding import ShareholderHolding
from app.models.shareholder_holding_history import ShareholderHoldingHistory
from app.models.shareholder_membership import ShareholderMembership
from app.models.shareholder_person import ShareholderPerson
from app.services.event_filing.playbooks import PLAYBOOK_BY_CODE
from app.services.transactions import catalogue as cat
from app.services.transactions import checks as tx_checks
from tests.test_work_orders import PDF, fetch, world  # noqa: F401  (fixture)

BOARD_NOTICE, BOARD, GM_NOTICE, GM, EVENT, FILED = "2026-09-01", "2026-09-10", "2026-09-12", "2026-10-05", "2026-10-06", "2026-10-20"
JOB_INPUTS = {
    "meeting_date": BOARD,
    "board_notice_date": BOARD_NOTICE,
    "meeting_time": "11:00 A.M.",
    "meeting_venue": "the registered office",
    "egm_notice_date": GM_NOTICE,
    "egm_time": "11:00 A.M.",
    "egm_venue": "the registered office",
    "place": "Hyderabad",
    "authorised_signatory_name": "UAT DIRECTOR ONE",
    "designation": "Director",
}

DETAILS = {
    cat.AUTHORISED_CAPITAL_INCREASE: {"new_authorised_capital": "2000000", "face_value": "10", "egm_date": GM, "planned_filing_date": FILED},
    cat.ALLOTMENT: {
        "allotment_kind": "RIGHTS",
        "allotment_date": EVENT,
        "face_value": "10",
        "issue_price": "10",
        "total_shares": "5000",
        "allottees": [{"name": "UAT MEMBER ONE", "shares": "3000"}, {"name": "UAT NEW ALLOTTEE", "shares": "2000"}],
        "planned_filing_date": FILED,
    },
    cat.SHARE_TRANSFER: {
        "transfer_kind": "TRANSFER",
        "transfer_date": EVENT,
        "instrument_date": BOARD,
        "transfers": [{"transferor": "UAT MEMBER ONE", "transferee": "UAT BUYER", "shares": "100", "consideration": "1000"}],
    },
    cat.DIRECTOR_APPOINTMENT: {
        "director_name": "UAT NEW DIRECTOR",
        "din": "10000003",
        "designation": "ADDITIONAL_DIRECTOR",
        "appointment_date": EVENT,
        "planned_filing_date": FILED,
    },
    cat.DIRECTOR_RESIGNATION: {
        "director_name": "UAT DIRECTOR TWO",
        "din": "10000002",
        "notice_received_date": EVENT,
        "effective_date": EVENT,
        "planned_filing_date": FILED,
    },
    cat.DIRECTOR_DESIGNATION_CHANGE: {
        "director_name": "UAT DIRECTOR ONE",
        "din": "10000001",
        "to_designation": "MANAGING_DIRECTOR",
        "effective_date": EVENT,
        "egm_date": GM,
        "planned_filing_date": FILED,
    },
    cat.CHARGE_CREATE: {"charge_holder": "UAT BANK", "amount_secured": "500000", "creation_date": EVENT, "planned_filing_date": FILED},
    cat.CHARGE_MODIFY: {"charge_code": "CHG-00001", "modification_date": EVENT, "particulars": "Limit raised", "new_amount_secured": "150000", "planned_filing_date": FILED},
    cat.CHARGE_SATISFY: {"charge_code": "CHG-00001", "satisfaction_date": EVENT, "planned_filing_date": FILED},
    cat.REGISTERED_OFFICE_SHIFT: {
        "route": "WITHIN_LOCAL_LIMITS",
        "line1": "UAT Plot 1",
        "city": "Hyderabad",
        "state": "Telangana",
        "postal_code": "500001",
        "effective_date": EVENT,
        "planned_filing_date": FILED,
    },
    cat.OBJECTS_CHANGE: {"new_nic_code": "62011", "egm_date": GM, "planned_filing_date": FILED},
}


@pytest.fixture
def txw(world):  # noqa: F811
    """The world's company with a capital register, two members, two directors and one open charge."""
    tenant, entity_id = world.ids["tenant"], world.ids["entity"]
    with world.sessions() as db:
        entity = db.get(Entity, entity_id)
        entity.authorised_capital, entity.paid_up_capital = "1000000", "100000"
        profile = ShareCapitalProfile(tenant_id=tenant, entity_id=entity_id, authorised_capital=Decimal(1000000),
                                      issued_capital=Decimal(100000), subscribed_capital=Decimal(100000), paid_up_capital=Decimal(100000))
        db.add(profile)
        db.flush()
        db.add(ShareClass(tenant_id=tenant, capital_profile_id=profile.id, class_code="EQ", class_name="Equity", security_type="EQUITY",
                          face_value=Decimal(10), authorised_shares=Decimal(100000), issued_shares=Decimal(10000),
                          subscribed_shares=Decimal(10000), paid_up_shares=Decimal(10000)))
        for name, shares in (("UAT MEMBER ONE", "5100"), ("UAT MEMBER TWO", "4900")):
            person = ShareholderPerson(tenant_id=tenant, name=name)
            db.add(person)
            db.flush()
            membership = ShareholderMembership(tenant_id=tenant, shareholder_id=person.id, entity_id=entity_id, membership_status="ACTIVE")
            db.add(membership)
            db.flush()
            db.add(ShareholderHolding(tenant_id=tenant, shareholder_id=person.id, membership_id=membership.id, share_class="EQUITY", shares_held=shares))
        for name, din, status, on_board in (
            ("UAT DIRECTOR ONE", "10000001", "ACTIVE", True),
            ("UAT DIRECTOR TWO", "10000002", "ACTIVE", True),
            ("UAT DEACTIVATED", "10000009", "DEACTIVATED", False),
        ):
            person = DirectorKmpPerson(tenant_id=tenant, name=name, din=din)
            db.add(person)
            db.flush()
            db.add(DirectorKmpComplianceStatus(tenant_id=tenant, person_id=person.id, din_status=status, dir3_kyc_status="ACTIVE"))
            if on_board:
                db.add(DirectorKmpAppointment(tenant_id=tenant, person_id=person.id, entity_id=entity_id, designation="Director",
                                              appointment_date=date(2024, 1, 1), appointment_status="ACTIVE"))
        db.add(CompanyCharge(tenant_id=tenant, entity_id=entity_id, charge_code="CHG-00001", charge_holder_name="UAT LENDER",
                             date_of_creation=date(2026, 1, 10), amount_secured=Decimal(100000), current_amount_secured=Decimal(100000),
                             status="OPEN"))
        db.commit()
    return world


def create(w, code, details=None, who="admin", **extra):
    body = {
        "entity_id": str(w.ids["entity"]),
        "transaction_type": code,
        "details": details if details is not None else DETAILS[code],
        "assigned_user_id": str(w.ids["user_preparer"]),
        "reviewer_user_id": str(w.ids["user_reviewer"]),
        **extra,
    }
    return w.call("POST", "/corporate-transactions", who=who, json=body)


def made(w, code, details=None):
    response = create(w, code, details)
    assert response.status_code == 201, response.text
    return response.json()


def check(tx, code_prefix):
    return next(item for item in tx["checks"] if item["code"].startswith(code_prefix))


def set_inputs(w, tx, inputs=None):
    response = w.call("PATCH", f"/event-filings/{tx['workspace_id']}/inputs", who="preparer", json={"inputs": inputs or JOB_INPUTS})
    assert response.status_code == 200, response.text
    return response.json()


def work_through(w, order):
    """Every pre-review item done as the preparer, in reverse playbook order (any order is allowed)."""
    review = w.step(order, "REVIEW")["sort_order"]
    for item in sorted(order["steps"], key=lambda step: -step["sort_order"]):
        if not item["enabled"] or item["sort_order"] >= review:
            continue
        base = f"/event-filings/{order['id']}/steps/{item['id']}"
        if item["step_type"] in ("GENERATE_DOCUMENT", "MEETING"):
            for code in item["template_codes"]:
                response = w.call("POST", base + "/generate", who="preparer", json={"template_code": code, "confirm_past_dates": True})
                assert response.status_code == 201, response.text
        if item["step_type"] == "UPLOAD_EVIDENCE":
            response = w.call("POST", base + "/evidence", who="preparer", files={"file": ("scan.pdf", PDF, "application/pdf")})
            assert response.status_code == 201, response.text
        response = w.call("POST", base + "/complete", who="preparer")
        assert response.status_code == 200, response.text
    return fetch(w, order["id"])


def approve(w, order):
    assert w.call("POST", f"/event-filings/{order['id']}/submit-review", who="preparer").status_code == 200
    response = w.call("POST", f"/event-filings/{order['id']}/review", who="reviewer", json={"decision": "APPROVE"})
    assert response.status_code == 200, response.text
    return response.json()


SRN_COUNTER = [10000000]


def finish_post_review(w, order):
    review = w.step(order, "REVIEW")["sort_order"]
    for item in order["steps"]:
        if not item["enabled"] or item["completed"] or item["sort_order"] <= review or item["step_code"] == "UPDATE_REGISTERS":
            continue
        base = f"/event-filings/{order['id']}/steps/{item['id']}"
        if item["step_type"] == "FILE_FORM":
            SRN_COUNTER[0] += 1
            srn = f"T{SRN_COUNTER[0]:08d}"
            response = w.call("POST", base + "/record-filing", who="preparer", json={"srn": srn, "filed_on": FILED})
        elif item["step_type"] == "UPLOAD_EVIDENCE":
            assert w.call("POST", base + "/evidence", who="preparer", files={"file": ("a.pdf", PDF, "application/pdf")}).status_code == 201
            response = w.call("POST", base + "/complete", who="preparer")
        elif item["step_type"] == "INFO":
            response = w.call("POST", base + "/acknowledge", who="preparer")
        else:
            response = w.call("POST", base + "/complete", who="preparer")
        assert response.status_code == 200, response.text
    return fetch(w, order["id"])


def run_to_completion(w, code, details=None, inputs=None):
    tx = made(w, code, details)
    order = set_inputs(w, tx, inputs)
    order = work_through(w, order)
    order = approve(w, order)
    finish_post_review(w, order)
    response = w.call("POST", f"/corporate-transactions/{tx['id']}/complete", who="preparer")
    assert response.status_code == 200, response.text
    return response.json()


# --- item lists ------------------------------------------------------------------------------------------------------

NEW_TYPES = [item.code for item in cat.TYPES if item.code not in (cat.AUTHORISED_CAPITAL_INCREASE, cat.OBJECTS_CHANGE)]


@pytest.mark.parametrize("code", NEW_TYPES)
def test_each_new_type_creates_the_full_item_list(txw, code):
    tx = made(txw, code)
    order = fetch(txw, tx["workspace_id"])
    steps = {step["step_code"]: step for step in order["steps"]}
    for needed in ("INPUTS", "BOARD_NOTICE", "BOARD_RESOLUTION", "FORM_DATA", "REGISTER_DRAFT", "STAMP_FEES", "UPLOAD_SIGNED", "REVIEW", "UPDATE_REGISTERS"):
        assert steps[needed]["enabled"], (code, needed)
    assert steps["BOARD_NOTICE"]["template_codes"] == ["txn-board-notice"]
    assert steps["BOARD_RESOLUTION"]["template_codes"] == ["txn-board-resolution", "txn-minutes-extract"]
    filed = {step["form_code"] for step in order["steps"] if step["step_type"] == "FILE_FORM" and step["enabled"]}
    assert filed == set(tx["forms"])
    route = cat.required_route(code, DETAILS[code])
    assert ("GM_PAPERS" in steps and steps["GM_PAPERS"]["enabled"]) == route.needs_general_meeting
    assert ("CERTIFICATES" in steps) == (code in (cat.ALLOTMENT, cat.SHARE_TRANSFER))
    assert ("INSTRUMENT" in steps) == (code == cat.SHARE_TRANSFER)
    assert order["inputs"]["transaction_reference"] == tx["reference"]
    assert tx["items_total"] == len([step for step in order["steps"] if step["enabled"]])


@pytest.mark.parametrize("code", [cat.AUTHORISED_CAPITAL_INCREASE, cat.OBJECTS_CHANGE])
def test_capital_and_objects_reuse_their_playbook_with_a_register_item(txw, code):
    tx = made(txw, code)
    order = fetch(txw, tx["workspace_id"])
    assert order["playbook_code"] == cat.TYPE_BY_CODE[code].playbook_code
    assert txw.step(order, "UPDATE_REGISTERS")["enabled"] is True
    assert {"FILE_MGT14"} <= {step["step_code"] for step in order["steps"]}


def test_jobs_not_raised_by_a_transaction_keep_the_register_item_switched_off(txw):
    response = txw.call("POST", "/event-filings/work-orders", json={
        "playbook_code": "ALTER_OBJECTS_CLAUSE", "entity_id": str(txw.ids["entity"]), "inputs": {},
    })
    assert response.status_code == 201, response.text
    assert txw.step(response.json(), "UPDATE_REGISTERS")["enabled"] is False


def test_every_playbook_template_exists_and_uses_known_fields():
    from app.services.documents.merge_fields import MERGE_FIELD_KEYS, extract_variables
    from app.services.event_filing.playbooks import template_body
    from app.services.event_filing.transaction_playbooks import TRANSACTION_PLAYBOOKS

    for playbook in TRANSACTION_PLAYBOOKS:
        for step in playbook.steps:
            for code in step.template_codes:
                body = template_body(code)
                assert body, code
                assert set(extract_variables(body)) <= MERGE_FIELD_KEYS, code
            for field in step.input_fields:
                assert field.key in MERGE_FIELD_KEYS


# --- consistency checks --------------------------------------------------------------------------------------------


def test_planted_general_meeting_after_filing_is_caught_and_blocks_generation(txw):
    details = {**DETAILS[cat.ALLOTMENT], "allotment_kind": "PREFERENTIAL", "egm_date": "2026-10-25", "allotment_date": "2026-10-26",
               "resolution_type": "SPECIAL", "planned_filing_date": FILED}
    tx = made(txw, cat.ALLOTMENT, details)
    order = set_inputs(txw, tx)
    failing = check(tx, "MEETING_BEFORE_FILING_PAS-3")
    assert failing["status"] == "fail" and "on or before the filing date" in failing["message"] and failing["verified"] is False
    step = txw.step(order, "BOARD_NOTICE")
    refused = txw.call("POST", f"/event-filings/{order['id']}/steps/{step['id']}/generate", who="preparer", json={"confirm_past_dates": True})
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "CONSISTENCY_CHECK_FAILED"
    assert "Section" in refused.json()["detail"]["message"]
    assert any(note["level"] == "error" for note in fetch(txw, order["id"])["checks"])
    # Fix the date: the check passes and the notice generates.
    fixed = txw.call("PATCH", f"/corporate-transactions/{tx['id']}", who="preparer", json={"details": {"egm_date": GM, "allotment_date": EVENT}}).json()
    assert check(fixed, "MEETING_BEFORE_FILING_PAS-3")["status"] == "pass"
    ok = txw.call("POST", f"/event-filings/{order['id']}/steps/{step['id']}/generate", who="preparer", json={"confirm_past_dates": True})
    assert ok.status_code == 201, ok.text


def test_capital_mismatch_and_authorised_ceiling_are_caught(txw):
    mismatch = {**DETAILS[cat.ALLOTMENT], "total_shares": "6000"}
    tx = made(txw, cat.ALLOTMENT, mismatch)
    assert check(tx, "CAPITAL_TOTALS")["status"] == "fail"
    assert "add up to 5,000 shares but the total allotted is 6,000" in check(tx, "CAPITAL_TOTALS")["message"]
    too_big = {**DETAILS[cat.ALLOTMENT], "total_shares": "100000", "allottees": [{"name": "UAT MEMBER ONE", "shares": "100000"}]}
    tx = made(txw, cat.ALLOTMENT, too_big)
    assert check(tx, "WITHIN_AUTHORISED")["status"] == "fail"
    discount = {**DETAILS[cat.ALLOTMENT], "issue_price": "5"}
    assert "discount" in check(made(txw, cat.ALLOTMENT, discount), "CAPITAL_TOTALS")["message"]


def test_wrong_resolution_type_is_caught_and_the_right_one_adds_members_and_mgt14(txw):
    wrong = {**DETAILS[cat.ALLOTMENT], "allotment_kind": "PREFERENTIAL", "resolution_type": "ORDINARY", "egm_date": GM}
    tx = made(txw, cat.ALLOTMENT, wrong)
    result = check(tx, "RESOLUTION_TYPE")
    assert result["status"] == "fail" and "special resolution" in result["message"] and "62(1)(c)" in result["section"]
    right = made(txw, cat.ALLOTMENT, {**wrong, "resolution_type": "SPECIAL"})
    assert check(right, "RESOLUTION_TYPE")["status"] == "pass"
    order = fetch(txw, right["workspace_id"])
    assert txw.step(order, "GM_PAPERS")["enabled"] and txw.step(order, "FILE_MGT14")["enabled"]
    office = made(txw, cat.REGISTERED_OFFICE_SHIFT, {**DETAILS[cat.REGISTERED_OFFICE_SHIFT], "route": "OUTSIDE_LOCAL_LIMITS_SAME_ROC", "resolution_type": "BOARD"})
    assert check(office, "RESOLUTION_TYPE")["status"] == "fail"


def test_board_after_general_meeting_and_notice_periods(txw):
    tx = made(txw, cat.DIRECTOR_DESIGNATION_CHANGE)
    set_inputs(txw, tx, {**JOB_INPUTS, "meeting_date": "2026-10-10", "board_notice_date": "2026-10-08"})
    read = txw.call("GET", f"/corporate-transactions/{tx['id']}").json()
    assert check(read, "BOARD_BEFORE_GM")["status"] == "fail"
    assert check(read, "BOARD_NOTICE_PERIOD")["status"] == "warn"  # a warning never blocks


def test_director_checks_din_kyc_and_board_membership(txw):
    deactivated = made(txw, cat.DIRECTOR_APPOINTMENT, {**DETAILS[cat.DIRECTOR_APPOINTMENT], "director_name": "UAT DEACTIVATED", "din": "10000009"})
    assert check(deactivated, "DIN_KYC")["status"] == "fail"
    bad_din = made(txw, cat.DIRECTOR_APPOINTMENT, {**DETAILS[cat.DIRECTOR_APPOINTMENT], "din": "1234"})
    assert check(bad_din, "DIN_FORMAT")["status"] == "fail"
    already = made(txw, cat.DIRECTOR_APPOINTMENT, {**DETAILS[cat.DIRECTOR_APPOINTMENT], "director_name": "UAT DIRECTOR ONE", "din": "10000001"})
    assert check(already, "NOT_ALREADY_DIRECTOR")["status"] == "fail"
    stranger = made(txw, cat.DIRECTOR_RESIGNATION, {**DETAILS[cat.DIRECTOR_RESIGNATION], "director_name": "UAT NOBODY", "din": "10000007"})
    assert check(stranger, "IS_DIRECTOR")["status"] == "fail"
    resign = made(txw, cat.DIRECTOR_RESIGNATION)
    assert check(resign, "BOARD_STRENGTH")["status"] == "warn"  # one director left, a private company needs two


def test_transfer_and_charge_and_office_checks(txw):
    oversold = {**DETAILS[cat.SHARE_TRANSFER], "transfers": [{"transferor": "UAT MEMBER TWO", "transferee": "UAT BUYER", "shares": "9999"}]}
    assert check(made(txw, cat.SHARE_TRANSFER, oversold), "TRANSFEROR_HOLDS")["status"] == "fail"
    missing = {**DETAILS[cat.CHARGE_SATISFY], "charge_code": "CHG-09999"}
    assert check(made(txw, cat.CHARGE_SATISFY, missing), "CHARGE_EXISTS")["status"] == "fail"
    other_state = {**DETAILS[cat.REGISTERED_OFFICE_SHIFT], "state": "Karnataka"}
    assert check(made(txw, cat.REGISTERED_OFFICE_SHIFT, other_state), "OFFICE_SAME_STATE")["status"] == "fail"


def test_quorum_and_notice_rules_as_pure_functions():
    facts = tx_checks.Facts(today=date(2026, 11, 4), entity_type="PRIVATE_LIMITED",
                            directors=[tx_checks.Director(f"D{n}", f"1000000{n}") for n in range(1, 7)])
    out = tx_checks.run_checks(cat.DIRECTOR_RESIGNATION, DETAILS[cat.DIRECTOR_RESIGNATION], {"board_directors_present": "D1"}, facts)
    quorum = next(item for item in out if item.code == "BOARD_QUORUM")
    assert quorum.status == "fail" and "Section 174(1)" in quorum.section
    ok = tx_checks.run_checks(cat.DIRECTOR_RESIGNATION, DETAILS[cat.DIRECTOR_RESIGNATION], {"board_directors_present": "D1\nD2"}, facts)
    assert next(item for item in ok if item.code == "BOARD_QUORUM").status == "pass"


# --- maker-checker, access ---------------------------------------------------------------------------------------


def test_completion_waits_for_review_and_the_preparer_cannot_approve(txw):
    tx = made(txw, cat.CHARGE_CREATE)
    order = work_through(txw, set_inputs(txw, tx))
    early = txw.call("POST", f"/corporate-transactions/{tx['id']}/complete", who="preparer")
    assert early.status_code == 409 and "reviewer's approval" in early.json()["detail"]["message"]
    assert txw.call("POST", f"/event-filings/{order['id']}/submit-review", who="preparer").status_code == 200
    self_approval = txw.call("POST", f"/event-filings/{order['id']}/review", who="preparer", json={"decision": "APPROVE"})
    assert self_approval.status_code == 403
    register_step = txw.step(fetch(txw, order["id"]), "UPDATE_REGISTERS")
    ticked = txw.call("POST", f"/event-filings/{order['id']}/steps/{register_step['id']}/complete", who="admin")
    assert ticked.status_code == 409


def test_access_other_tenant_missing_grant_and_bad_input(txw):
    tx = made(txw, cat.CHARGE_CREATE)
    assert txw.call("GET", f"/corporate-transactions/{tx['id']}", who="outsider", tenant=txw.ids["other_tenant"]).status_code == 404
    assert create(txw, cat.CHARGE_CREATE, who="bystander").status_code == 403
    assert txw.call("POST", f"/corporate-transactions/{tx['id']}/complete", who="bystander").status_code == 403
    assert create(txw, "NOT_A_TYPE", {}).status_code == 400
    assert create(txw, cat.CHARGE_CREATE, {"charge_holder": "X", "password": "y"}).status_code == 400
    listing = txw.call("GET", f"/corporate-transactions?entity_id={txw.ids['entity']}").json()
    assert [row["reference"] for row in listing] == [tx["reference"]]


# --- registers update once ------------------------------------------------------------------------------------------


def test_allotment_updates_the_registers_once(txw):
    done = run_to_completion(txw, cat.ALLOTMENT)
    assert done["status"] == "COMPLETED" and done["applied_at"]
    assert any("paid-up capital 100000 -> 150000" in line for line in done["register_changes"])
    with txw.sessions() as db:
        profile = db.execute(select(ShareCapitalProfile)).scalar_one()
        assert profile.paid_up_capital == Decimal(150000)
        assert db.execute(select(ShareClass)).scalar_one().paid_up_shares == Decimal(15000)
        holdings = {person.name: (holding.shares_held, holding.percentage_holding) for holding, person in db.execute(
            select(ShareholderHolding, ShareholderPerson).join(ShareholderPerson, ShareholderPerson.id == ShareholderHolding.shareholder_id)
            .where(ShareholderHolding.status == "ACTIVE"))}
        assert holdings["UAT MEMBER ONE"][0] == "8100" and holdings["UAT NEW ALLOTTEE"][0] == "2000"
        assert sum(Decimal(str(pct)) for _, pct in holdings.values()) == pytest.approx(Decimal(100))
        assert db.get(Entity, txw.ids["entity"]).paid_up_capital == "150000"
        assert db.execute(select(func.count(ShareholderHoldingHistory.id))).scalar_one() == 2
        ledger = db.execute(select(ShareCapitalTransaction)).scalar_one()
        assert ledger.transaction_type == "RIGHTS_ISSUE" and ledger.share_count == Decimal(5000)
    again = txw.call("POST", f"/corporate-transactions/{done['id']}/complete", who="preparer")
    assert again.status_code == 409
    assert txw.call("POST", f"/corporate-transactions/{done['id']}/complete", who="bystander").status_code == 403
    order = fetch(txw, done["workspace_id"])
    assert txw.step(order, "UPDATE_REGISTERS")["completed"] is True
    with txw.sessions() as db:
        assert db.execute(select(func.count(ShareCapitalTransaction.id))).scalar_one() == 1
        assert db.execute(select(func.count(CorporateTransactionEvent.id)).where(CorporateTransactionEvent.event_type == "REGISTERS_UPDATED")).scalar_one() == 1


def test_transfer_with_no_form_updates_members_and_the_job_can_close(txw):
    done = run_to_completion(txw, cat.SHARE_TRANSFER)
    order = fetch(txw, done["workspace_id"])
    assert order["workspace_status"] == "FILED"
    assert txw.call("POST", f"/event-filings/{order['id']}/close", who="preparer").status_code == 200
    with txw.sessions() as db:
        shares = {person.name: holding.shares_held for holding, person in db.execute(
            select(ShareholderHolding, ShareholderPerson).join(ShareholderPerson, ShareholderPerson.id == ShareholderHolding.shareholder_id))}
        assert shares["UAT MEMBER ONE"] == "5000" and shares["UAT BUYER"] == "100"


def test_director_changes_update_the_register_of_directors(txw):
    run_to_completion(txw, cat.DIRECTOR_APPOINTMENT)
    run_to_completion(txw, cat.DIRECTOR_RESIGNATION)
    with txw.sessions() as db:
        rows = {(person.name, row.appointment_status, row.related_srn is not None) for row, person in db.execute(
            select(DirectorKmpAppointment, DirectorKmpPerson).join(DirectorKmpPerson, DirectorKmpPerson.id == DirectorKmpAppointment.person_id))}
    assert ("UAT NEW DIRECTOR", "ACTIVE", True) in rows
    assert ("UAT DIRECTOR TWO", "CEASED", True) in rows


def test_charge_and_office_transactions_update_their_registers(txw):
    run_to_completion(txw, cat.CHARGE_CREATE)
    run_to_completion(txw, cat.CHARGE_SATISFY)
    run_to_completion(txw, cat.REGISTERED_OFFICE_SHIFT)
    with txw.sessions() as db:
        charges = {row.charge_code: (row.status, row.charge_holder_name) for row in db.execute(select(CompanyCharge)).scalars()}
        assert charges["CHG-00001"][0] == "SATISFIED"
        assert ("OPEN", "UAT BANK") in charges.values()
        office = db.execute(select(EntityAddress).where(EntityAddress.address_type == "REGISTERED")).scalar_one()
        assert office.line1 == "UAT Plot 1"
        history = db.execute(select(CompanyOfficeHistory)).scalars().all()
        assert any(row.related_form == "INC-22" and row.related_srn for row in history)


def test_capital_increase_transaction_after_sh7_updates_authorised_capital_once(txw):
    capital_inputs = {
        **JOB_INPUTS,
        "authorised_capital": "1000000", "aoa_has_power": "Yes", "capital_clause_ref": "V", "aoa_capital_article": "35",
        "director_name": "UAT DIRECTOR ONE", "director_din": "10000001", "second_director_name": "UAT DIRECTOR TWO",
        "second_director_din": "10000002", "egm_date": GM, "notice_dispatch_mode": "By hand", "egm_notice_dispatched_on": GM_NOTICE,
        "board_meeting_held": "Yes", "board_directors_present": "UAT DIRECTOR ONE (DIN 10000001)\nUAT DIRECTOR TWO (DIN 10000002)",
        "board_chairperson": "UAT DIRECTOR ONE", "board_quorum_confirmed": "Yes", "board_voting_result": "Unanimously by all directors present",
        "meeting_end_time": "11:30 A.M.", "egm_meeting_held": "Yes", "egm_members_present": "UAT MEMBER ONE\nUAT MEMBER TWO",
        "egm_directors_present": "UAT DIRECTOR ONE\nUAT DIRECTOR TWO", "egm_chairperson": "UAT DIRECTOR ONE", "egm_quorum_confirmed": "Yes",
        "egm_voting_method": "Show of hands", "egm_votes_for": "2", "egm_votes_against": "0", "egm_end_time": "11:30 A.M.",
    }
    done = run_to_completion(txw, cat.AUTHORISED_CAPITAL_INCREASE, inputs=capital_inputs)
    assert done["status"] == "COMPLETED"
    with txw.sessions() as db:
        assert db.execute(select(ShareCapitalProfile)).scalar_one().authorised_capital == Decimal(2000000)
        assert db.get(Entity, txw.ids["entity"]).authorised_capital == "2000000"
        increased = db.execute(select(func.count(ShareCapitalHistory.id)).where(ShareCapitalHistory.event_type == "AUTHORISED_CAPITAL_INCREASED")).scalar_one()
        assert increased == 1  # written by the SH-7 filing; the transaction does not write it twice
    assert any("already" in line for line in done["register_changes"])


def test_catalogue_lists_every_type_with_its_playbook():
    from app.services.event_filing.transaction_playbooks import TRANSACTION_PLAYBOOKS

    assert {item.playbook_code for item in cat.TYPES} <= set(PLAYBOOK_BY_CODE)
    assert len(TRANSACTION_PLAYBOOKS) == 9
