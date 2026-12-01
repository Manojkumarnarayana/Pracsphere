"""Recording a resolution that appoints a professional keeps the professionals master current."""

import json
import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.document_templates import list_standard_resolutions
from app.api.v1.resolutions import create_resolution
from app.core.tenancy import TenantContext
from app.models.professional_entity_appointment import ProfessionalEntityAppointment
from app.models.resolution import Resolution
from app.models.security_audit_event import SecurityAuditEvent
from app.schemas.resolutions import ResolutionCreate, ResolutionRead
from app.services.documents.standard_resolutions import STANDARD_RESOLUTIONS


class FakeResult:
    def __init__(self, row):
        self._row = row

    def scalar_one_or_none(self):
        return self._row

    def first(self):
        return self._row


class FakeSession:
    def __init__(self, rows):
        self._rows = list(rows)
        self.added = []
        self.commits = 0

    def execute(self, statement):
        return FakeResult(self._rows.pop(0))

    def add(self, row):
        if getattr(row, "id", None) is None:
            row.id = uuid.uuid4()
        self.added.append(row)

    def flush(self):
        pass

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        pass

    def of(self, kind):
        return [row for row in self.added if isinstance(row, kind)]


def make_context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Asha", email="asha@example.com"),
    )


def make_payload(entity_id, professional_id, **overrides):
    values = {
        "entity_id": entity_id,
        "resolution_type": "BOARD",
        "subject": "Appointment of Statutory Auditor",
        "resolution_number": "BR/07",
        "passed_on": date(2026, 10, 4),
        "effective_from": date(2026, 10, 5),
        "result": "PASSED",
        "status": "PASSED",
        "filing_required": True,
        "form_code": "ADT-1",
        "appointment": {"professional_id": professional_id, "appointment_type": "statutory_auditor"},
    }
    values.update(overrides)
    return ResolutionCreate(**values)


def make_professional(status="ACTIVE"):
    return SimpleNamespace(id=uuid.uuid4(), name="Rao & Co", status=status)


def test_passed_resolution_adds_active_appointment_with_audit():
    entity = SimpleNamespace(id=uuid.uuid4())
    professional = make_professional()
    db = FakeSession([entity, professional, None])

    resolution = create_resolution(make_payload(entity.id, professional.id), db, make_context())

    [appointment] = db.of(ProfessionalEntityAppointment)
    assert appointment.professional_id == professional.id
    assert appointment.entity_id == entity.id
    assert appointment.appointment_type == "STATUTORY_AUDITOR"
    assert appointment.status == "ACTIVE"
    assert appointment.appointment_date == date(2026, 10, 4)
    assert appointment.term_start == date(2026, 10, 5)
    assert appointment.adt1_status == "PENDING"
    assert appointment.related_resolution_reference == "BR/07 · Appointment of Statutory Auditor"

    [event] = db.of(SecurityAuditEvent)
    assert event.event_type == "PROFESSIONAL_APPOINTED_BY_RESOLUTION"
    assert event.target_reference_id == str(appointment.id)
    assert json.loads(event.after_json)["resolution_id"] == str(resolution.id)
    assert db.commits == 1


def test_draft_resolution_only_proposes_the_appointment():
    entity = SimpleNamespace(id=uuid.uuid4())
    professional = make_professional()
    db = FakeSession([entity, professional, None])

    create_resolution(
        make_payload(entity.id, professional.id, passed_on=None, effective_from=None, result="PENDING", status="DRAFT"),
        db,
        make_context(),
    )

    [appointment] = db.of(ProfessionalEntityAppointment)
    assert appointment.status == "PROPOSED"
    assert appointment.term_start is None


def test_professional_from_another_tenant_is_rejected():
    entity = SimpleNamespace(id=uuid.uuid4())
    db = FakeSession([entity, None])

    with pytest.raises(HTTPException) as error:
        create_resolution(make_payload(entity.id, uuid.uuid4()), db, make_context())

    assert error.value.status_code == 400
    assert db.commits == 0


def test_inactive_professional_is_rejected():
    entity = SimpleNamespace(id=uuid.uuid4())
    professional = make_professional(status="INACTIVE")
    db = FakeSession([entity, professional])

    with pytest.raises(HTTPException) as error:
        create_resolution(make_payload(entity.id, professional.id), db, make_context())

    assert error.value.status_code == 422
    assert db.commits == 0


def test_existing_appointment_is_not_duplicated():
    entity = SimpleNamespace(id=uuid.uuid4())
    professional = make_professional()
    db = FakeSession([entity, professional, (uuid.uuid4(),)])

    with pytest.raises(HTTPException) as error:
        create_resolution(make_payload(entity.id, professional.id), db, make_context())

    assert error.value.status_code == 409
    assert db.commits == 0


def test_resolution_without_appointment_touches_no_master():
    entity = SimpleNamespace(id=uuid.uuid4())
    db = FakeSession([entity])

    create_resolution(make_payload(entity.id, uuid.uuid4(), appointment=None), db, make_context())

    assert db.of(Resolution)
    assert not db.of(ProfessionalEntityAppointment)


def test_appointment_is_not_part_of_the_resolution_read_model():
    assert "appointment" not in ResolutionRead.model_fields


def test_statutory_auditor_resolution_fills_inputs_from_the_master():
    item = next(row for row in list_standard_resolutions(make_context()) if row.code == "appointment-statutory-auditor")

    assert item.appointee is not None
    assert item.appointee.professional_type == "STATUTORY_AUDITOR"
    assert item.appointee.fields == {
        "auditor_name": ["firm_name", "name"],
        "auditor_frn": ["firm_registration_number"],
    }


def test_appointee_fields_are_declared_inputs():
    for item in STANDARD_RESOLUTIONS:
        if item.appointee:
            assert {key for key, _ in item.appointee.fields} <= set(item.inputs)


# --- settling proposed appointments when the resolution's result is recorded -------------------------------------


class SettleSession:
    """Returns the given appointments for the settle query and records what is added."""

    def __init__(self, appointments):
        self.appointments = appointments
        self.statements = []
        self.added = []

    def execute(self, statement):
        self.statements.append(statement)
        rows = self.appointments
        return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: rows))

    def add(self, row):
        self.added.append(row)


def _resolution(result, **values):
    base = dict(id=uuid.uuid4(), entity_id=uuid.uuid4(), result=result, resolution_number="BR/07",
                subject="Appointment of Statutory Auditor", passed_on=date(2026, 11, 2), effective_from=None)
    base.update(values)
    return SimpleNamespace(**base)


def _proposed():
    return ProfessionalEntityAppointment(id=uuid.uuid4(), status="PROPOSED", appointment_date=None, term_start=None, resolution_id=None)


def test_passing_the_resolution_makes_the_proposed_appointment_active():
    from app.api.v1.resolutions import settle_proposed_appointments

    appointment = _proposed()
    resolution = _resolution("PASSED")
    db = SettleSession([appointment])

    assert settle_proposed_appointments(db, make_context(), resolution) == 1
    assert appointment.status == "ACTIVE" and appointment.resolution_id == resolution.id
    assert appointment.appointment_date == appointment.term_start == date(2026, 11, 2)
    (event,) = [row for row in db.added if isinstance(row, SecurityAuditEvent)]
    assert json.loads(event.before_json)["status"] == "PROPOSED" and json.loads(event.after_json)["status"] == "ACTIVE"
    # Matches by the link, or by company + reference for appointments proposed before the link existed.
    sql = str(db.statements[0].compile(compile_kwargs={"literal_binds": False}))
    assert "resolution_id" in sql and "related_resolution_reference" in sql and "entity_id" in sql


def test_rejected_resolution_lapses_the_proposal_so_it_can_be_proposed_again():
    from app.api.v1.resolutions import settle_proposed_appointments

    appointment = _proposed()
    settle_proposed_appointments(SettleSession([appointment]), make_context(), _resolution("REJECTED"))
    assert appointment.status == "LAPSED" and appointment.vacancy_reason == "Resolution rejected"


def test_a_resolution_without_a_result_settles_nothing():
    from app.api.v1.resolutions import settle_proposed_appointments

    db = SettleSession([_proposed()])
    assert settle_proposed_appointments(db, make_context(), _resolution(None)) == 0
    assert db.statements == []


def test_new_appointments_carry_the_resolution_link():
    entity = SimpleNamespace(id=uuid.uuid4())
    professional = make_professional()
    db = FakeSession([entity, professional, None])

    create_resolution(make_payload(entity.id, professional.id, passed_on=None, effective_from=None, result="PENDING", status="DRAFT"), db, make_context())

    [appointment] = db.of(ProfessionalEntityAppointment)
    [resolution] = db.of(Resolution)
    assert appointment.status == "PROPOSED" and appointment.resolution_id == resolution.id
