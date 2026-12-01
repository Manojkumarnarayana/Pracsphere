"""Increase in authorised capital: playbook, figures-and-words values and the download pack."""

import io
import re
import uuid
import zipfile

import pytest
from sqlalchemy import select

from app.services.documents.capital_increase_pack import (
    CAPITAL_INCREASE_DOCUMENTS,
    capital_values,
    end_time,
    indian_grouping,
    number_in_words,
    parse_amount,
)
from app.services.documents.merge_fields import (
    MERGE_FIELD_KEYS,
    extract_variables,
    render_body,
)
from app.services.event_filing.playbooks import (
    PLAYBOOK_BY_CODE,
    pack_template_codes,
    template_body,
)
from tests.test_work_orders import world  # noqa: F401  (fixture)

CAPITAL_INPUTS = {
    "authorised_capital": "100000",
    "new_authorised_capital": "1000000",
    "face_value": "10",
    "aoa_has_power": "Yes",
    "capital_clause_ref": "5(iii)",
    "aoa_capital_article": "35",
    "aoa_quorum_article": "44",
    "director_name": "YERUVA SRUTHI KALPANA",
    "director_din": "11832261",
    "director_shares": "5,100",
    "second_director_name": "ANNAPUREDDY MOUNIKA REDDY",
    "second_director_din": "11832262",
    "second_director_shares": "4,900",
    "place": "Gandipet, Telangana",
    "meeting_number": "2ND (SECOND)",
    "meeting_date": "24 October 2026",
    "meeting_time": "12:00 P.M.",
    "meeting_end_time": "12:30 P.M.",
    "meeting_venue": "Plot No. 6, Gandipet, Rajendra Nagar - 500075",
    "egm_date": "2026-11-16",
    "egm_time": "12:00 P.M.",
    "egm_end_time": "12:30 P.M.",
    "egm_venue": "the registered office of the Company",
    "inspection_start_date": "26 October 2026",
    "inspection_end_date": "13 November 2026",
}

# Facts recorded on the job (PR-067 v2): notice issue / dispatch and what happened at the meetings. Nothing of this is
# derived any more, so a pack with no open fields needs it recorded.
NOTICE_FACTS = {
    "board_notice_date": "17 October 2026",
    "egm_notice_date": "24 October 2026",
    "egm_notice_dispatched_on": "24 October 2026",
    "notice_dispatch_mode": "By hand",
}
PROCEEDINGS = {
    "board_meeting_held": "Yes",
    "board_directors_present": "YERUVA SRUTHI KALPANA (DIN 11832261)\nANNAPUREDDY MOUNIKA REDDY (DIN 11832262)",
    "board_chairperson": "YERUVA SRUTHI KALPANA",
    "board_quorum_confirmed": "Yes",
    "board_voting_result": "Unanimously by all directors present",
    "egm_meeting_held": "Yes",
    "egm_members_present": "YERUVA SRUTHI KALPANA\nANNAPUREDDY MOUNIKA REDDY",
    "egm_directors_present": "YERUVA SRUTHI KALPANA\nANNAPUREDDY MOUNIKA REDDY",
    "egm_chairperson": "YERUVA SRUTHI KALPANA",
    "egm_quorum_confirmed": "Yes",
    "egm_voting_method": "Show of hands",
    "egm_votes_for": "2",
    "egm_votes_against": "0",
}
RECORDED_INPUTS = {**CAPITAL_INPUTS, **NOTICE_FACTS, **PROCEEDINGS}
MEMBERS = (("YERUVA SRUTHI KALPANA", "5100"), ("ANNAPUREDDY MOUNIKA REDDY", "4900"))


@pytest.fixture
def after_the_egm(monkeypatch):
    """Today after the EGM (16 November 2026), so a meeting recorded as held is not in the future."""
    from datetime import date

    from app.services.meetings import lifecycle

    monkeypatch.setattr(lifecycle, "today", lambda: date(2026, 11, 30))


def ensure_register(world):  # noqa: F811
    """The two directors are also the two members (51% / 49%) on the register of members."""
    from app.models.shareholder_holding import ShareholderHolding
    from app.models.shareholder_membership import ShareholderMembership
    from app.models.shareholder_person import ShareholderPerson

    with world.sessions() as db:
        if db.query(ShareholderMembership).filter(ShareholderMembership.entity_id == world.ids["entity"]).count():
            return
        tenant = world.ids["tenant"]
        for name, shares in MEMBERS:
            person = ShareholderPerson(tenant_id=tenant, name=name, holder_type="INDIVIDUAL")
            db.add(person)
            db.flush()
            membership = ShareholderMembership(tenant_id=tenant, shareholder_id=person.id, entity_id=world.ids["entity"], membership_status="ACTIVE")
            db.add(membership)
            db.flush()
            db.add(ShareholderHolding(tenant_id=tenant, shareholder_id=person.id, membership_id=membership.id, share_class="EQUITY", shares_held=shares, status="ACTIVE"))
        db.commit()


@pytest.mark.parametrize(
    ("number", "words"),
    [
        (10, "Ten"),
        (4900, "Four Thousand Nine Hundred"),
        (90000, "Ninety Thousand"),
        (100000, "One Lakh"),
        (1000000, "Ten Lakh"),
        (25000000, "Two Crore Fifty Lakh"),
    ],
)
def test_indian_number_words(number, words):
    assert number_in_words(number) == words


def test_indian_grouping_and_amount_parsing():
    assert indian_grouping(1000000) == "10,00,000"
    assert indian_grouping(999) == "999"
    assert indian_grouping(125000000) == "12,50,00,000"
    assert parse_amount("Rs. 10,00,000/-") == 1000000
    assert parse_amount("100000.00") == 100000
    assert parse_amount("ten lakh") is None


def test_capital_values_write_out_figures_words_and_weekdays():
    values = capital_values(CAPITAL_INPUTS)
    assert values["authorised_capital_text"] == "Rs. 1,00,000/- (Rupees One Lakh Only)"
    assert (
        values["new_authorised_capital_text"]
        == "Rs. 10,00,000/- (Rupees Ten Lakh Only)"
    )
    assert values["existing_shares_text"] == "10,000 (Ten Thousand)"
    assert values["new_shares_text"] == "1,00,000 (One Lakh)"
    assert values["additional_shares_text"] == "90,000 (Ninety Thousand)"
    assert values["face_value_text"] == "Rs. 10/- (Rupees Ten Only)"
    assert values["meeting_weekday"] == "Saturday"
    assert values["egm_weekday"] == "Monday"


def test_playbook_uses_every_pack_document_and_known_fields():
    playbook = PLAYBOOK_BY_CODE["INCREASE_AUTHORISED_CAPITAL"]
    codes = pack_template_codes(playbook)
    assert set(codes) == {item.code for item in CAPITAL_INCREASE_DOCUMENTS}
    step_codes = {step.code for step in playbook.steps}
    for step in playbook.steps:
        assert step.depends_on_code is None or step.depends_on_code in step_codes
        for field in step.input_fields:
            assert field.key in MERGE_FIELD_KEYS
    for item in CAPITAL_INCREASE_DOCUMENTS:
        assert template_body(item.code) == item.body
        assert not [
            key for key in extract_variables(item.body) if key not in MERGE_FIELD_KEYS
        ], item.code
        text, missing = render_body(item.body, {key: "X" for key in MERGE_FIELD_KEYS})
        assert not missing and "{{" not in text, item.code


def raise_capital_order(world, inputs=None):  # noqa: F811
    # Only one capital-increase job may be open per company (PR-067 issue 7). Tests that raise several in a row
    # to compare scenarios cancel the earlier one first.
    from app.models.event_filing_workspace import EventFilingWorkspace

    ensure_register(world)
    with world.sessions() as db:
        for row in db.query(EventFilingWorkspace).filter(
            EventFilingWorkspace.entity_id == world.ids["entity"],
            EventFilingWorkspace.playbook_code == "INCREASE_AUTHORISED_CAPITAL",
            EventFilingWorkspace.workspace_status.not_in(("CLOSED", "CANCELLED")),
        ):
            row.workspace_status = "CANCELLED"
        db.commit()
    body = {
        "playbook_code": "INCREASE_AUTHORISED_CAPITAL",
        "entity_id": str(world.ids["entity"]),
        "assigned_user_id": str(world.ids["user_preparer"]),
        "reviewer_user_id": str(world.ids["user_reviewer"]),
        "inputs": dict(RECORDED_INPUTS) if inputs is None else inputs,
    }
    response = world.call("POST", "/event-filings/work-orders", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def pack_xml(response) -> str:
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert archive.testzip() is None
    assert {
        "word/document.xml",
        "word/styles.xml",
        "word/_rels/document.xml.rels",
    } <= set(archive.namelist())
    return archive.read("word/document.xml").decode("utf-8")


def test_pack_downloads_every_document_in_one_word_file(world, after_the_egm):  # noqa: F811
    order = raise_capital_order(world)
    assert order["event_type"] == "AUTHORISED_CAPITAL_INCREASE"
    response = world.call("GET", f"/event-filings/{order['id']}/pack", who="bystander")
    assert response.status_code == 200, response.text
    assert response.headers["x-unfilled-fields"] == ""
    assert (
        "Increase%20in%20authorised%20share%20capital%20pack.docx"
        in response.headers["content-disposition"]
    )
    xml = pack_xml(response)
    # One Word section (new page) per document. Left out: the Articles resolution (the power exists) and the
    # shorter-notice consent (the EGM notice, dispatched by hand on the Board meeting day, gives 22 clear days).
    assert xml.count('<w:type w:val="nextPage"/>') == len(CAPITAL_INCREASE_DOCUMENTS) - 2
    text = re.sub(r"<[^>]+>", "", xml)
    assert "Rs. 10,00,000/- (Rupees Ten Lakh Only)" in text
    assert "90,000 (Ninety Thousand) additional Equity Shares" in text
    assert "Monday, 16 November 2026" in text
    assert "MINUTES OF THE 2ND (SECOND) MEETING" in text
    assert "Clause 5(iii)" in text
    assert "PRE-SIGNING AND MCA FILING VERIFICATION" in text
    assert "{{" not in text
    assert "PROPOSED MINUTES" not in text
    # One chairperson throughout, and the result comes from the recorded votes.
    assert "Chairperson: YERUVA SRUTHI KALPANA chaired the meeting." in text
    assert "no Chairperson elected" not in text
    assert "Votes in favour: 2; votes against: 0" in text


def test_pack_prefers_the_current_generated_draft_and_reports_unfilled_fields(world, after_the_egm):  # noqa: F811
    inputs = dict(RECORDED_INPUTS)
    inputs.pop("meeting_end_time")
    order = raise_capital_order(world, inputs)
    oid = order["id"]
    step = world.step(order, "INPUTS")
    assert (
        world.call(
            "POST", f"/event-filings/{oid}/steps/{step['id']}/complete", who="preparer"
        ).status_code
        == 200
    )
    board = world.step(order, "BOARD_PAPERS")
    generated = world.call(
        "POST",
        f"/event-filings/{oid}/steps/{board['id']}/generate",
        who="preparer",
        json={
            "template_code": "capital-board-minutes",
            "values": {"meeting_end_time": "1:15 P.M."},
            "confirm_past_dates": True,
        },
    )
    assert generated.status_code == 201, generated.text

    plain = world.call("GET", f"/event-filings/{oid}/pack?format=txt")
    assert plain.status_code == 200
    assert "Meeting concluded at: 1:15 P.M." in plain.text
    # The EGM papers are merged fresh and still miss nothing; the end time only appears in the minutes.
    assert plain.headers["x-unfilled-fields"] == ""

    world.call(
        "PATCH",
        f"/event-filings/{oid}/inputs",
        who="preparer",
        json={"inputs": {"egm_end_time": ""}},
    )
    missing = world.call("GET", f"/event-filings/{oid}/pack")
    # Without a recorded end time nothing is worked out from the start time: the field stays open.
    assert missing.headers["x-unfilled-fields"] == "egm_end_time"
    default = world.call("GET", f"/event-filings/{oid}/pack?format=txt").text
    assert "the meeting concluded at {{egm_end_time}}." in default
    assert not re.search(r"(?<!1)2:00 P\.M\.", default)
    assert world.call("GET", f"/event-filings/{oid}/pack?format=pdf").status_code == 400


def test_change_of_name_pack_also_downloads(world):  # noqa: F811
    order = world.raise_order()
    response = world.call("GET", f"/event-filings/{order['id']}/pack")
    assert response.status_code == 200
    assert "Willfine Labs Private Limited" in pack_xml(response)


def test_notice_dates_are_confirmed_facts_never_defaults(world, after_the_egm):  # noqa: F811
    inputs = {key: value for key, value in RECORDED_INPUTS.items() if key not in NOTICE_FACTS}
    order = raise_capital_order(world, inputs)
    oid = order["id"]
    board = world.step(order, "BOARD_PAPERS")
    assert {"board_signing_date", "board_directors_present", "board_chairperson", "meeting_end_time"} <= {field["key"] for field in board["input_fields"]}
    inputs_step = world.step(order, "INPUTS")
    assert {"board_notice_number", "board_notice_date", "egm_notice_date"} <= {f["key"] for f in inputs_step["input_fields"]}
    assert "board_notice_date" not in order.get("defaults", {}) and "egm_notice_date" not in order.get("defaults", {})
    before = world.call("GET", f"/event-filings/{oid}/pack?format=txt")
    # Nothing is derived from the Board meeting: no notice date, no hand delivery, and the notice period is not
    # worked out, so the consent stays in the pack until the facts show it is not needed.
    assert "Notice No.: 02/2026-27\nDate of issue: {{board_notice_date}}" in before.text
    assert "Notice date: {{egm_notice_date}}" in before.text
    assert "by hand" not in before.text
    assert "CONSENT OF MEMBERS" in before.text
    assert {"board_notice_date", "egm_notice_date", "egm_notice_dispatched_on", "notice_dispatch_mode_text"} <= set(before.headers["x-unfilled-fields"].split(","))
    checks = {c["title"]: c for c in order["checks"]}
    assert "Not worked out yet" in checks["Notice period"]["message"]

    response = world.call(
        "PATCH",
        f"/event-filings/{oid}/inputs",
        who="preparer",
        json={
            "inputs": {
                "board_notice_number": "BM/02/2026",
                "board_notice_date": "2026-10-17",
                "board_signing_date": "24 October 2026",
                "egm_notice_date": "26 October 2026",
                "egm_notice_dispatched_on": "26 October 2026",
                "notice_dispatch_mode": "By e-mail",
                "consenting_members": "YERUVA SRUTHI KALPANA\nANNAPUREDDY MOUNIKA REDDY",
                "consent_received_on": "27 October 2026",
                "consent_evidence": "Signed consents scanned to the job documents",
                "consent_date": "27 October 2026",
                "egm_signing_date": "16 November 2026",
            }
        },
    )
    assert response.status_code == 200, response.text
    after = world.call("GET", f"/event-filings/{oid}/pack?format=txt")
    text = after.text
    assert "Notice No.: BM/02/2026\nDate of issue: 17 October 2026" in text
    assert "Notice date: 26 October 2026" in text
    assert "dispatched on 26 October 2026" in text and "by electronic mail" in text
    # 26 October to 16 November leaves 20 clear days: the consent joins the pack and the minutes say so,
    # with the consenting members' holding from the register of members.
    assert "had been issued at a notice shorter than twenty-one clear days" in text
    assert "holding in the aggregate 100.00% (being not less than ninety-five per cent)" in text
    assert "YERUVA SRUTHI KALPANA - 5,100 equity shares (51.00% of the paid-up voting capital)" in text
    assert "Date: 27 October 2026\nPlace: Gandipet, Telangana" in text
    assert after.headers["x-unfilled-fields"] == ""


def test_pack_picks_up_dates_chosen_after_a_draft_was_generated(world):  # noqa: F811
    order = raise_capital_order(world)
    oid = order["id"]
    step = world.step(order, "INPUTS")
    world.call(
        "POST", f"/event-filings/{oid}/steps/{step['id']}/complete", who="preparer"
    )
    board = world.step(order, "BOARD_PAPERS")
    world.call(
        "POST",
        f"/event-filings/{oid}/steps/{board['id']}/generate",
        who="preparer",
        json={"template_code": "capital-board-notice", "confirm_past_dates": True},
    )
    world.call(
        "PATCH",
        f"/event-filings/{oid}/inputs",
        who="preparer",
        json={"inputs": {"board_notice_date": "17 October 2026"}},
    )
    text = world.call("GET", f"/event-filings/{oid}/pack?format=txt").text
    assert "Date of issue: 17 October 2026" in text


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("12:00 P.M.", "2:00 P.M."),
        ("11:30 am", "1:30 P.M."),
        ("23:15", "1:15 A.M."),
        ("half past ten", None),
    ],
)
def test_conclusion_time_is_never_worked_out_from_the_start(start, end):
    # The helper still reads times, but the papers never use it: the conclusion time is what is recorded.
    assert end_time(start) == end
    values = capital_values({"meeting_time": start, "egm_time": start})
    assert values.get("meeting_end_time") is None
    assert values.get("egm_end_time") is None


# --- the legal logic: enabling power, cost, notice, filing ----------------------


def test_articles_without_the_power_add_a_special_resolution_and_mgt14(world, after_the_egm):  # noqa: F811
    order = raise_capital_order(world, {**RECORDED_INPUTS, "aoa_has_power": "No", "egm_articles_votes_for": "2", "egm_articles_votes_against": "0"})
    oid = order["id"]
    assert world.step(order, "FILE_MGT14")["enabled"] is True
    assert "capital-articles-special-resolution" in world.step(order, "EGM_HELD")["template_codes"]
    text = world.call("GET", f"/event-filings/{oid}/pack?format=txt").text
    # The special resolution altering the Articles comes before the capital resolution.
    assert text.index("SPECIAL RESOLUTION") < text.index("ORDINARY RESOLUTION")
    assert "Section 14" in text
    assert "ITEM NO. 2" in text
    xml = pack_xml(world.call("GET", f"/event-filings/{oid}/pack"))
    # The Articles resolution joins the pack; the shorter-notice consent stays out (22 clear days).
    assert xml.count('<w:type w:val="nextPage"/>') == len(CAPITAL_INCREASE_DOCUMENTS) - 1
    titles = {check["title"] for check in order["checks"]}
    assert "Articles to be altered first" in titles


def test_articles_with_the_power_need_no_mgt14_or_special_resolution(world):  # noqa: F811
    order = raise_capital_order(world)
    assert world.step(order, "FILE_MGT14")["enabled"] is False
    assert "capital-articles-special-resolution" not in world.step(order, "EGM_HELD")["template_codes"]
    egm = world.step(order, "EGM_HELD")
    refused = world.call(
        "POST",
        f"/event-filings/{order['id']}/steps/{egm['id']}/generate",
        who="preparer",
        json={"template_code": "capital-articles-special-resolution"},
    )
    assert refused.status_code == 400
    text = world.call("GET", f"/event-filings/{order['id']}/pack?format=txt").text
    assert "SPECIAL RESOLUTION" not in text
    assert "ITEM NO. 1" in text


def test_cost_estimate_and_authority_appear_in_the_board_papers(world):  # noqa: F811
    order = raise_capital_order(
        world,
        {
            **CAPITAL_INPUTS,
            "authorised_signatory_name": "Ravi Kumar",
            "designation": "Company Secretary",
            "signatory_membership_number": "A12345",
        },
    )
    checks = {check["title"]: check for check in order["checks"]}
    cost = checks["Estimated cost"]["message"]
    # Rs.1 lakh -> Rs.10 lakh, not a small company, Telangana (0.15%, minimum Rs.1,000).
    assert "ROC fee Rs. 31,000/-" in cost
    assert "stamp duty Rs. 1,350/-" in cost
    text = world.call("GET", f"/event-filings/{order['id']}/pack?format=txt").text
    assert "Ravi Kumar" in text and "A12345" in text


def test_short_notice_is_flagged_until_enough_members_consent(world):  # noqa: F811
    inputs = {**RECORDED_INPUTS, "egm_notice_date": "2026-11-06", "egm_notice_dispatched_on": "2026-11-06"}
    order = raise_capital_order(world, inputs)
    short = next(check for check in order["checks"] if check["title"] == "Shorter notice")
    assert short["level"] == "warning" and "No consent is recorded yet" in short["message"]
    # Director status or shareholding is never consent: one member (51%) is a majority in number of two? No - 1 of 2.
    partial = world.call(
        "PATCH", f"/event-filings/{order['id']}/inputs", who="preparer",
        json={"inputs": {"consenting_members": "YERUVA SRUTHI KALPANA", "consent_received_on": "2026-11-07", "consent_evidence": "Signed consent on file"}},
    ).json()
    short = next(check for check in partial["checks"] if check["title"] == "Shorter notice")
    assert short["level"] == "warning" and "1 of 2 members" in short["message"] and "51.00%" in short["message"]
    unknown = world.call(
        "PATCH", f"/event-filings/{order['id']}/inputs", who="preparer",
        json={"inputs": {"consenting_members": "YERUVA SRUTHI KALPANA\nSOMEONE ELSE"}},
    ).json()
    short = next(check for check in unknown["checks"] if check["title"] == "Shorter notice")
    assert "Not on the register of members: SOMEONE ELSE" in short["message"]
    response = world.call(
        "PATCH", f"/event-filings/{order['id']}/inputs", who="preparer",
        json={"inputs": {"consenting_members": "YERUVA SRUTHI KALPANA\nANNAPUREDDY MOUNIKA REDDY"}},
    )
    short = next(check for check in response.json()["checks"] if check["title"] == "Shorter notice")
    assert short["level"] == "info" and "100.00%" in short["message"]


def test_notice_with_21_clear_days_passes(world):  # noqa: F811
    order = raise_capital_order(world, {**RECORDED_INPUTS, "egm_notice_date": "2026-10-25", "egm_notice_dispatched_on": "2026-10-25"})
    notice = next(check for check in order["checks"] if check["title"] == "Notice period")
    assert notice["level"] == "info" and "21 clear days" in notice["message"] and "neither day counts" in notice["message"]


def test_sh7_falls_due_30_days_after_the_egm_and_follows_it(world):  # noqa: F811
    order = raise_capital_order(world)
    assert order["filing_due_date"] == "2026-12-16"
    moved = world.call(
        "PATCH", f"/event-filings/{order['id']}/inputs", who="preparer", json={"inputs": {"egm_date": "2026-11-20"}}
    ).json()
    assert moved["filing_due_date"] == "2026-12-20"


def test_filing_sh7_updates_the_authorised_capital_on_the_master(world, after_the_egm):  # noqa: F811
    from app.models.company_master_history import CompanyMasterHistory
    from app.models.entity import Entity
    from tests.test_work_orders import work_through_review

    order = raise_capital_order(world)
    oid = order["id"]
    work_through_review(world, order)
    world.call("POST", f"/event-filings/{oid}/submit-review", who="preparer")
    body = world.call("POST", f"/event-filings/{oid}/review", who="reviewer", json={"decision": "APPROVE"}).json()
    sh7 = world.step(body, "FILE_SH7")
    recorded = world.call(
        "POST", f"/event-filings/{oid}/steps/{sh7['id']}/record-filing", who="preparer", json={"srn": "T44444444"}
    )
    assert recorded.status_code == 200, recorded.text
    with world.sessions() as db:
        assert db.get(Entity, world.ids["entity"]).authorised_capital == "1000000"
        history = db.execute(
            select(CompanyMasterHistory).where(CompanyMasterHistory.field_name == "authorised_capital")
        ).scalar_one()
        assert "T44444444" in history.notes


def test_work_order_from_an_older_playbook_gains_the_new_steps(world):  # noqa: F811
    from app.models.event_filing_checklist_item import EventFilingChecklistItem
    from app.models.event_filing_workspace import EventFilingWorkspace

    order = raise_capital_order(world)
    with world.sessions() as db:
        for item in db.execute(
            select(EventFilingChecklistItem).where(
                EventFilingChecklistItem.step_code.in_(["FILE_MGT14", "NEXT_ALLOTMENT"])
            )
        ).scalars():
            db.delete(item)
        db.get(EventFilingWorkspace, uuid.UUID(order["id"])).playbook_version = 1
        db.get(EventFilingWorkspace, uuid.UUID(order["id"])).filing_due_date = None
        db.commit()
    fresh = world.call("GET", f"/event-filings/{order['id']}/work-order").json()
    codes = [step["step_code"] for step in fresh["steps"]]
    assert "FILE_MGT14" in codes and "NEXT_ALLOTMENT" in codes
    assert codes.index("FILE_MGT14") < codes.index("FILE_SH7")
    assert fresh["filing_due_date"] == "2026-12-16"



def test_short_board_notice_is_flagged_and_an_unrecorded_egm_notice_is_not_assumed(world):  # noqa: F811
    inputs = {key: value for key, value in RECORDED_INPUTS.items() if key not in ("egm_notice_date", "egm_notice_dispatched_on", "notice_dispatch_mode")}
    order = raise_capital_order(world, {**inputs, "board_notice_date": "2026-10-20", "egm_date": "2026-11-10"})
    checks = {check["title"]: check for check in order["checks"]}
    assert checks["Board notice"]["level"] == "warning" and "Section 173(3)" in checks["Board notice"]["message"]
    # No EGM notice facts: the period is not worked out and is not assumed from the Board meeting.
    assert "Shorter notice" not in checks
    assert "Not worked out yet" in checks["Notice period"]["message"]
    assert "on or after 24 October 2026" in checks["Notice period"]["message"]
    text = world.call("GET", f"/event-filings/{order['id']}/pack?format=txt").text
    assert "CONSENT OF MEMBERS FOR HOLDING THE EXTRAORDINARY GENERAL MEETING AT SHORTER NOTICE" in text


def test_papers_follow_the_accepted_roc_model_for_shorter_notice(world, after_the_egm):  # noqa: F811
    """Modelled on an MGT-14 set ROC accepted on resubmission: consent with particulars and holdings, proof of
    dispatch, attendance sheet, and minutes recording the chairperson, quorum, notice, documents and voting - all from
    the recorded facts and the register of members."""
    order = raise_capital_order(world, {
        **RECORDED_INPUTS, "egm_date": "2026-10-30",
        "consenting_members": "YERUVA SRUTHI KALPANA\nANNAPUREDDY MOUNIKA REDDY", "consent_received_on": "2026-10-25",
        "consent_evidence": "Signed consents on file", "consent_date": "2026-10-25",
    })
    text = world.call("GET", f"/event-filings/{order['id']}/pack?format=txt").text
    # The notice dispatched by hand on 24 October leaves 5 clear days before 30 October: shorter notice.
    assert "NOTICE OF EXTRAORDINARY GENERAL MEETING\n(CONVENED AT SHORTER NOTICE)" in text
    assert "Copies of the consents are annexed to this Notice." in text
    assert "RESOLVED FURTHER THAT the said meeting be convened at a notice shorter than twenty-one clear days" in text
    assert "Date of the Notice: 24 October 2026" in text
    assert "YERUVA SRUTHI KALPANA - 5,100 equity shares (51.00% of the paid-up voting capital)" in text
    assert "2 members holding 10,000 voting equity shares" in text
    assert "CERTIFICATE OF DISPATCH OF NOTICE OF THE EXTRAORDINARY GENERAL MEETING" in text
    assert "dispatched on 24 October 2026" in text and "sent to the members by hand delivery" in text
    assert "ATTENDANCE SHEET OF THE EXTRAORDINARY GENERAL MEETING" in text and "Section 103" in text
    assert "1. CHAIRPERSON\n\nYERUVA SRUTHI KALPANA took the Chair" in text
    assert "had been issued at a notice shorter than twenty-one clear days" in text
    assert "declared the resolution duly passed unanimously as an ORDINARY RESOLUTION" in text
    shorter = next(c for c in order["checks"] if c["title"] == "Shorter notice")
    assert shorter["level"] == "info" and "100.00%" in shorter["message"]


def test_future_meeting_minutes_are_a_proposed_template_with_nothing_asserted(world):  # noqa: F811
    # Today is before the EGM: even with "held" ticked, a future meeting is not treated as held.
    inputs = {key: value for key, value in RECORDED_INPUTS.items() if key not in PROCEEDINGS}
    order = raise_capital_order(world, {**inputs, "egm_meeting_held": "Yes", "egm_date": "2099-01-15"})
    text = world.call("GET", f"/event-filings/{order['id']}/pack?format=txt").text
    for heading in ("MINUTES OF THE 2ND (SECOND) MEETING", "MINUTES OF THE EXTRAORDINARY GENERAL MEETING"):
        start = text.index(heading)
        assert "PROPOSED MINUTES - DRAFT TEMPLATE" in text[max(0, start - 600):start]
    assert "unanimous" not in text.lower()
    assert "personally present" not in text.split("MINUTES OF THE 2ND")[1].split("NOTICE OF EXTRAORDINARY")[0]
    for open_field in ("board_attendance", "board_chairperson", "board_quorum_statement", "board_decision", "egm_attendance_rows",
                       "egm_chairperson", "egm_quorum_statement", "egm_voting_statement"):
        assert "{{" + open_field + "}}" in text, open_field
    assert not re.search(r"(?<!1)2:00 P\.M\.", text)


def test_notice_sent_by_post_counts_two_days_later():
    from app.services.documents.capital_increase_pack import egm_clear_days

    base = {"meeting_date": "2026-10-01", "egm_date": "2026-10-24", "egm_notice_dispatched_on": "2026-10-01"}
    # The period is worked out only from a confirmed dispatch date and mode.
    assert egm_clear_days(base) is None
    assert egm_clear_days({"meeting_date": "2026-10-01", "egm_date": "2026-10-24", "notice_dispatch_mode": "By hand"}) is None
    assert egm_clear_days({**base, "notice_dispatch_mode": "By hand"}) == 22
    assert egm_clear_days({**base, "notice_dispatch_mode": "By speed post"}) == 20
