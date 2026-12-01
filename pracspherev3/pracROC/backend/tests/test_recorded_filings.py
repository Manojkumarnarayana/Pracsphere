"""Recording forms already filed on the MCA portal (filing register + FILED form instance).

Router functions are called directly against a scripted fake session (no live database):
each ``execute`` returns the next scripted result.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.filings import archive_filing, record_filed_form, update_filing
from app.core.tenancy import TenantContext
from app.models.filing_record import FilingRecord
from app.models.filing_status_history import FilingStatusHistory
from app.models.mca_form_instance import McaFormInstance
from app.models.security_audit_event import SecurityAuditEvent
from app.schemas.filings import ArchiveRequest, FilingRecordCreate, FilingUpdate
from app.services.filings.recorded import (
    filing_timestamp,
    financial_year_label,
    sensitive_findings,
)

OLD_CIN = "U01110TG2017PTC115453"
NEW_CIN = "U74909TG2017PTC115453"


class Result:
    def __init__(self, value=None):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def first(self):
        return self.value

    def all(self):
        return self.value or []


class ScriptedSession:
    def __init__(self, results, objects=None):
        self.results = list(results)
        self.objects = objects or {}
        self.added = []
        self.committed = False

    def execute(self, statement):
        return Result(self.results.pop(0) if self.results else None)

    def get(self, model, key):
        return self.objects.get(key)

    def add(self, item):
        self.added.append(item)

    def flush(self):
        for item in self.added:
            if getattr(item, "id", None) is None and hasattr(item, "__table__"):
                item.id = uuid.uuid4()

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def refresh(self, item):
        pass

    def added_of(self, model):
        return [item for item in self.added if isinstance(item, model)]


def make_context():
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role="owner",
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Tester"),
    )


def make_entity():
    return SimpleNamespace(id=uuid.uuid4(), cin=NEW_CIN, legal_name="WILLFINE INNOVATIONS PRIVATE LIMITED")


def make_form(code="RUN", filing_type="EVENT"):
    version = SimpleNamespace(id=uuid.uuid4())
    form = SimpleNamespace(id=uuid.uuid4(), form_code=code, form_name=f"{code} form", filing_type=filing_type)
    return version, form


def payload(entity, version, **overrides):
    values = {
        "entity_id": entity.id,
        "form_version_id": version.id,
        "srn": " ac3100924 ",
        "filing_date": date(2026, 4, 21),
        "filing_status": "FILED_STATUS_TO_CONFIRM",
        "normal_fee": Decimal("1000"),
        "challan_number": "1-25265845970",
    }
    values.update(overrides)
    return FilingRecordCreate(**values)


# ---------- rules ----------


@pytest.mark.parametrize(
    ("value", "label"),
    [
        (date(2026, 4, 1), "FY 2026-27"),
        (date(2026, 3, 31), "FY 2025-26"),
        (date(2026, 8, 10), "FY 2026-27"),
        (None, None),
    ],
)
def test_financial_year_is_derived_from_the_filing_date(value, label):
    assert financial_year_label(value) == label


def test_filing_timestamp_keeps_the_calendar_day():
    stamp = filing_timestamp(date(2026, 5, 4))
    assert stamp == datetime(2026, 5, 4, 12, 0, tzinfo=timezone.utc)
    assert financial_year_label(stamp) == "FY 2026-27"


@pytest.mark.parametrize(
    "text",
    [
        "PAN ABCPK1234F on file",
        "GSTIN 36ABCPK1234F1Z5",
        "TAN HYDA12345B",
        "Aadhaar 2345 6789 0123",
        "Bank account no 123456789012",
        "portal password is secret",
    ],
)
def test_sensitive_identifiers_are_detected(text):
    assert sensitive_findings({"notes": text})


@pytest.mark.parametrize(
    "text",
    [
        f"CIN {OLD_CIN} changed to {NEW_CIN}",
        "SRN AC5421884; DIN 11761650 allotted",
        "BharatKosh 1-26954524852, challan AC5234703",
        "MGT-14 SRN 1-26192814257 for name change",
    ],
)
def test_filing_references_are_not_mistaken_for_sensitive_data(text):
    assert sensitive_findings({"notes": text}) == []


# ---------- record ----------


def test_recording_creates_a_filed_instance_and_register_row():
    context = make_context()
    entity = make_entity()
    version, form = make_form()
    db = ScriptedSession([entity, (version, form), None, None])

    result = record_filed_form(
        payload(entity, version, cin_used=OLD_CIN, company_name_used="VARIJA INNOVATIVE BUSINESS SOLUTIONS PRIVATE LIMITED"),
        db=db,
        context=context,
    )

    [instance] = db.added_of(McaFormInstance)
    [filing] = db.added_of(FilingRecord)
    assert instance.status == "FILED"
    assert instance.instance_reference == "AC3100924"
    assert filing.form_instance_id == instance.id
    assert (filing.form_code, filing.filing_category) == ("RUN", "EVENT")
    assert filing.filing_status == "FILED_STATUS_TO_CONFIRM"
    assert filing.srn == "AC3100924"
    assert filing.total_fee == Decimal("1000")
    assert filing.cin_used == OLD_CIN
    assert filing.record_source == "RECORDED"
    assert result.financial_year_label == "FY 2026-27"

    [history] = db.added_of(FilingStatusHistory)
    assert history.event_type == "FILING_RECORDED"
    assert db.added_of(SecurityAuditEvent)[0].event_type == "FILING_RECORDED"
    assert db.committed


def test_cin_and_name_default_to_the_entity_master():
    entity = make_entity()
    version, form = make_form()
    db = ScriptedSession([entity, (version, form), None, None])

    record_filed_form(payload(entity, version), db=db, context=make_context())

    [filing] = db.added_of(FilingRecord)
    assert filing.cin_used == NEW_CIN
    assert filing.company_name_used == entity.legal_name


def test_status_is_never_inferred_from_an_approval_date():
    entity = make_entity()
    version, form = make_form()
    db = ScriptedSession([entity, (version, form), None, None])

    record_filed_form(
        payload(entity, version, approval_date=date(2026, 5, 24), approval_reference="ROC CRC order"),
        db=db,
        context=make_context(),
    )

    [filing] = db.added_of(FilingRecord)
    assert filing.filing_status == "FILED_STATUS_TO_CONFIRM"


def test_unknown_status_is_rejected():
    entity = make_entity()
    version, _ = make_form()
    with pytest.raises(HTTPException) as error:
        record_filed_form(payload(entity, version, filing_status="FILED"), db=ScriptedSession([]), context=make_context())
    assert error.value.status_code == 422


def test_duplicate_srn_for_the_same_company_is_rejected():
    entity = make_entity()
    version, form = make_form()
    existing = SimpleNamespace(id=uuid.uuid4(), form_code="RUN", filing_status="APPROVED")
    db = ScriptedSession([entity, (version, form), existing])

    with pytest.raises(HTTPException) as error:
        record_filed_form(payload(entity, version), db=db, context=make_context())

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "DUPLICATE_SRN"
    assert error.value.detail["field"] == "srn"
    assert "AC3100924" in error.value.detail["message"]
    assert not db.committed


def test_existing_draft_with_the_same_srn_is_converted_not_duplicated():
    context = make_context()
    entity = make_entity()
    version, form = make_form()
    draft = McaFormInstance(
        id=uuid.uuid4(),
        tenant_id=context.tenant.id,
        form_version_id=version.id,
        entity_id=entity.id,
        instance_reference="AC3315152",
        status="DRAFT",
        data_json='{"run.purpose": "CHANGE_OF_NAME"}',
        notes="Loaded from client folder",
    )
    db = ScriptedSession([entity, (version, form), None, draft])

    record_filed_form(
        payload(entity, version, srn="AC3315152", filing_status="APPROVED", notes="Approved by ROC CRC"),
        db=db,
        context=context,
    )

    assert db.added_of(McaFormInstance) == []
    assert draft.status == "FILED"
    assert draft.data_json == '{"run.purpose": "CHANGE_OF_NAME"}'
    assert "Approved by ROC CRC" in draft.notes and "client folder" in draft.notes
    [filing] = db.added_of(FilingRecord)
    assert filing.form_instance_id == draft.id
    assert filing.filing_status == "APPROVED"
    [history] = db.added_of(FilingStatusHistory)
    assert history.event_type == "DRAFT_CONVERTED_TO_FILED"


def test_sensitive_text_is_rejected_before_anything_is_written():
    entity = make_entity()
    version, _ = make_form()
    db = ScriptedSession([])
    with pytest.raises(HTTPException) as error:
        record_filed_form(payload(entity, version, notes="Director PAN ABCPK1234F"), db=db, context=make_context())
    assert error.value.status_code == 422
    assert error.value.detail["code"] == "SENSITIVE_DATA"
    assert db.added == []


# ---------- edit and archive ----------


def make_recorded_filing(**overrides):
    values = dict(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        form_instance_id=uuid.uuid4(),
        filing_category="EVENT",
        form_code="DIR-12",
        filing_status="FILED_STATUS_TO_CONFIRM",
        srn="AC5583592",
        record_source="RECORDED",
        cin_used=OLD_CIN,
    )
    values.update(overrides)
    return FilingRecord(**values)


def test_editing_a_recorded_filing_is_logged_field_by_field():
    filing = make_recorded_filing()
    db = ScriptedSession([filing])

    result = update_filing(
        filing.id,
        FilingUpdate(filing_date=date(2026, 8, 18), event_date=date(2026, 8, 17), filing_status="approved"),
        db=db,
        context=make_context(),
    )

    assert result.filing_status == "APPROVED"
    assert result.financial_year_label == "FY 2026-27"
    [history] = db.added_of(FilingStatusHistory)
    assert history.event_type == "STATUS_CHANGED"
    assert "Filing date: - -> 2026-08-18" in history.notes
    assert "Event date: - -> 2026-08-17" in history.notes
    [audit] = db.added_of(SecurityAuditEvent)
    assert audit.event_type == "FILING_UPDATED"


def test_recorded_srn_stays_write_once():
    filing = make_recorded_filing()
    db = ScriptedSession([filing])
    with pytest.raises(HTTPException) as error:
        update_filing(filing.id, FilingUpdate(srn="AC0000001"), db=db, context=make_context())
    assert error.value.status_code == 409


def test_archive_hides_the_filing_and_its_instance_but_keeps_history():
    instance = SimpleNamespace(archived_at=None, archived_by_user_id=None, archive_reason=None)
    filing = make_recorded_filing()
    db = ScriptedSession([filing], objects={filing.form_instance_id: instance})

    archive_filing(filing.id, ArchiveRequest(reason="Recorded twice"), db=db, context=make_context())

    assert filing.archived_at is not None
    assert filing.srn == "AC5583592"
    assert instance.archived_at == filing.archived_at
    [history] = db.added_of(FilingStatusHistory)
    assert (history.event_type, history.notes) == ("ARCHIVED", "Recorded twice")

    again = ScriptedSession([filing])
    with pytest.raises(HTTPException) as error:
        archive_filing(filing.id, ArchiveRequest(), db=again, context=make_context())
    assert error.value.status_code == 409
