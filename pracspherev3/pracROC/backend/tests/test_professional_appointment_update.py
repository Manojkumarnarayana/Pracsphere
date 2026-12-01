"""Professional appointments can be ceased or corrected without re-creating them."""

import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.professionals import update_professional_appointment
from app.core.tenancy import TenantContext
from app.schemas.professionals import ProfessionalAppointmentUpdate


class FakeResult:
    def __init__(self, row):
        self._row = row

    def scalar_one_or_none(self):
        return self._row


class FakeSession:
    def __init__(self, rows):
        self._rows = list(rows)
        self.commits = 0

    def execute(self, statement):
        return FakeResult(self._rows.pop(0))

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        pass


def make_context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Asha", email="asha@example.com"),
    )


def make_appointment():
    return SimpleNamespace(
        id=uuid.uuid4(),
        professional_id=uuid.uuid4(),
        status="ACTIVE",
        resignation_date=None,
        vacancy_reason=None,
        appointment_type="STATUTORY_AUDITOR",
    )


def test_ceasing_an_appointment_records_the_date_and_reason():
    appointment = make_appointment()
    db = FakeSession([SimpleNamespace(id=appointment.professional_id), appointment])

    result = update_professional_appointment(
        appointment.professional_id,
        appointment.id,
        ProfessionalAppointmentUpdate(status="ceased", resignation_date=date(2026, 9, 30), vacancy_reason="Resigned"),
        db,
        make_context(),
    )

    assert result.status == "CEASED"
    assert result.resignation_date == date(2026, 9, 30)
    assert result.vacancy_reason == "Resigned"
    assert db.commits == 1


def test_ceasing_without_a_date_is_rejected():
    appointment = make_appointment()
    db = FakeSession([SimpleNamespace(id=appointment.professional_id), appointment])

    with pytest.raises(HTTPException) as error:
        update_professional_appointment(
            appointment.professional_id, appointment.id, ProfessionalAppointmentUpdate(status="CEASED"), db, make_context()
        )

    assert error.value.status_code == 422
    assert db.commits == 0


def test_unknown_appointment_is_not_found():
    db = FakeSession([SimpleNamespace(id=uuid.uuid4()), None])

    with pytest.raises(HTTPException) as error:
        update_professional_appointment(uuid.uuid4(), uuid.uuid4(), ProfessionalAppointmentUpdate(adt1_srn="F12345"), db, make_context())

    assert error.value.status_code == 404


def test_members_cannot_change_appointments():
    with pytest.raises(HTTPException) as error:
        update_professional_appointment(uuid.uuid4(), uuid.uuid4(), ProfessionalAppointmentUpdate(), FakeSession([]), make_context("member"))

    assert error.value.status_code == 403
