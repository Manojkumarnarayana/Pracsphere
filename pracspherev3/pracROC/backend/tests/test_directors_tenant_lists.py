import json
import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.directors_kmp import (
    list_all_appointments,
    list_all_compliance_statuses,
    list_all_disclosures,
    list_all_other_directorships,
    router,
    update_appointment,
)
from app.core.tenancy import TenantContext
from app.models.security_audit_event import SecurityAuditEvent
from app.schemas.directors_kmp import AppointmentUpdate


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return self._rows

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None


class FakeSession:
    def __init__(self, results):
        self._results = list(results)
        self.statements = []
        self.added = []
        self.committed = False

    def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self._results.pop(0))

    def add(self, row):
        self.added.append(row)

    def commit(self):
        self.committed = True

    def refresh(self, row):
        pass


def make_context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4()),
    )


def make_appointment(**overrides):
    values = dict(
        id=uuid.uuid4(),
        person_id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        designation="Director",
        category="Executive",
        appointment_date=date(2024, 4, 1),
        cessation_date=None,
        appointment_status="ACTIVE",
        related_form="DIR-12",
        related_srn=None,
        created_at=None,
        updated_at=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def compiled(statement):
    query = statement.compile()
    return str(query), query.params


def test_tenant_wide_routes_are_declared_before_the_person_id_route():
    paths = [route.path for route in router.routes if "GET" in route.methods]
    person_route = paths.index("/directors-kmp/{person_id}")

    for static in [
        "/directors-kmp/appointments",
        "/directors-kmp/compliance-statuses",
        "/directors-kmp/disclosures",
        "/directors-kmp/other-directorships",
    ]:
        assert paths.index(static) < person_route


def test_list_all_appointments_is_scoped_to_the_callers_tenant():
    context = make_context()
    rows = [make_appointment(), make_appointment()]
    db = FakeSession([rows])

    output = list_all_appointments(entity_id=None, appointment_status=None, db=db, context=context)

    assert output == rows
    assert len(db.statements) == 1
    sql, params = compiled(db.statements[0])
    assert "director_kmp_appointments.tenant_id" in sql
    assert context.tenant.id in params.values()


def test_list_all_appointments_applies_entity_and_status_filters():
    context = make_context()
    entity_id = uuid.uuid4()
    db = FakeSession([[]])

    list_all_appointments(entity_id=entity_id, appointment_status="ceased", db=db, context=context)

    sql, params = compiled(db.statements[0])
    assert "director_kmp_appointments.entity_id" in sql
    assert "director_kmp_appointments.appointment_status" in sql
    assert entity_id in params.values()
    assert "CEASED" in params.values()


@pytest.mark.parametrize(
    "handler, table",
    [
        (list_all_compliance_statuses, "director_kmp_compliance_status"),
        (list_all_other_directorships, "other_directorships"),
    ],
)
def test_tenant_wide_status_lists_are_scoped_to_the_callers_tenant(handler, table):
    context = make_context(role="member")
    db = FakeSession([[]])

    assert handler(db=db, context=context) == []

    sql, params = compiled(db.statements[0])
    assert f"{table}.tenant_id" in sql
    assert context.tenant.id in params.values()


def test_list_all_disclosures_filters_by_financial_year():
    context = make_context()
    db = FakeSession([[]])

    list_all_disclosures(financial_year="2025-26", db=db, context=context)

    sql, params = compiled(db.statements[0])
    assert "director_kmp_disclosures.tenant_id" in sql
    assert "2025-26" in params.values()


def test_update_appointment_requires_admin():
    db = FakeSession([])

    with pytest.raises(HTTPException) as denied:
        update_appointment(
            person_id=uuid.uuid4(),
            appointment_id=uuid.uuid4(),
            payload=AppointmentUpdate(appointment_status="CEASED"),
            db=db,
            context=make_context(role="member"),
        )

    assert denied.value.status_code == 403
    assert db.statements == []


def test_update_appointment_returns_404_for_another_tenants_appointment():
    person = SimpleNamespace(id=uuid.uuid4())
    db = FakeSession([[person], []])

    with pytest.raises(HTTPException) as missing:
        update_appointment(
            person_id=person.id,
            appointment_id=uuid.uuid4(),
            payload=AppointmentUpdate(appointment_status="CEASED"),
            db=db,
            context=make_context(),
        )

    assert missing.value.status_code == 404
    assert db.added == []
    assert db.committed is False


def test_update_appointment_records_cessation_and_audits_the_change():
    context = make_context()
    person = SimpleNamespace(id=uuid.uuid4())
    appointment = make_appointment(person_id=person.id)
    db = FakeSession([[person], [appointment]])

    output = update_appointment(
        person_id=person.id,
        appointment_id=appointment.id,
        payload=AppointmentUpdate(appointment_status="ceased", cessation_date=date(2026, 9, 30)),
        db=db,
        context=context,
    )

    assert output.appointment_status == "CEASED"
    assert output.cessation_date == date(2026, 9, 30)
    assert db.committed is True

    audits = [row for row in db.added if isinstance(row, SecurityAuditEvent)]
    assert len(audits) == 1
    audit = audits[0]
    assert audit.tenant_id == context.tenant.id
    assert audit.entity_id == appointment.entity_id
    assert audit.target_reference_id == str(appointment.id)
    assert audit.actor_reference == str(context.user.id)
    assert json.loads(audit.before_json)["appointment_status"] == "ACTIVE"
    assert json.loads(audit.after_json)["appointment_status"] == "CEASED"
    assert json.loads(audit.after_json)["cessation_date"] == "2026-09-30"


def test_update_appointment_without_a_real_change_is_not_audited():
    person = SimpleNamespace(id=uuid.uuid4())
    appointment = make_appointment(person_id=person.id)
    db = FakeSession([[person], [appointment]])

    update_appointment(
        person_id=person.id,
        appointment_id=appointment.id,
        # Null status must not blank a NOT NULL column; same designation is no change.
        payload=AppointmentUpdate(appointment_status=None, designation="Director"),
        db=db,
        context=make_context(),
    )

    assert appointment.appointment_status == "ACTIVE"
    assert db.added == []


# ---------------------------------------------------------------------------
# Adding a director with their first appointment
# ---------------------------------------------------------------------------


class CreateSession(FakeSession):
    def flush(self):
        for row in self.added:
            if getattr(row, "id", None) is None:
                row.id = uuid.uuid4()


def test_create_person_saves_the_first_appointment_in_the_same_commit():
    from app.api.v1.directors_kmp import create_person
    from app.models.director_kmp_appointment import DirectorKmpAppointment
    from app.models.director_kmp_person import DirectorKmpPerson
    from app.schemas.directors_kmp import DirectorKmpCreate

    entity_id = uuid.uuid4()
    # Queued: DIN check (no clash), entity validation.
    db = CreateSession([[], [SimpleNamespace(id=entity_id)]])
    payload = DirectorKmpCreate(
        name="Siram Sai Snehith",
        din="11304629",
        appointment={
            "entity_id": str(entity_id),
            "designation": " Director, Promoter ",
            "appointment_date": "2025-09-18",
            "related_form": "INC-32",
        },
    )

    create_person(payload=payload, db=db, context=make_context())

    person = next(row for row in db.added if isinstance(row, DirectorKmpPerson))
    appointment = next(row for row in db.added if isinstance(row, DirectorKmpAppointment))
    assert appointment.person_id == person.id
    assert appointment.entity_id == entity_id
    assert appointment.designation == "Director, Promoter"
    assert appointment.appointment_date == date(2025, 9, 18)
    assert appointment.appointment_status == "ACTIVE"
    assert db.committed


def test_create_person_rejects_an_appointment_in_another_tenants_entity():
    from app.api.v1.directors_kmp import create_person
    from app.schemas.directors_kmp import DirectorKmpCreate

    db = CreateSession([[], []])
    payload = DirectorKmpCreate(
        name="Someone Else",
        appointment={"entity_id": str(uuid.uuid4()), "designation": "Director"},
    )

    with pytest.raises(HTTPException) as error:
        create_person(payload=payload, db=db, context=make_context())

    assert error.value.status_code == 400
    assert db.added == []
    assert not db.committed


def test_create_person_refuses_a_din_already_on_record():
    from app.api.v1.directors_kmp import create_person
    from app.schemas.directors_kmp import DirectorKmpCreate

    existing = SimpleNamespace(id=uuid.uuid4(), name="SIRAM SAI SNEHITH")
    context = make_context()
    db = CreateSession([[existing]])

    with pytest.raises(HTTPException) as conflict:
        create_person(payload=DirectorKmpCreate(name="Sai Snehith", din=" 11304629 "), db=db, context=context)

    assert conflict.value.status_code == 409
    detail = conflict.value.detail
    assert detail["code"] == "DUPLICATE_DIN"
    assert detail["existing_person"] == {"id": str(existing.id), "name": "SIRAM SAI SNEHITH"}
    assert "11304629" in detail["message"]
    assert context.tenant.id in db.statements[0].compile().params.values()
    assert db.added == []


def test_update_person_cannot_take_another_directors_din():
    from app.api.v1.directors_kmp import update_person
    from app.schemas.directors_kmp import DirectorKmpUpdate

    person = SimpleNamespace(id=uuid.uuid4(), name="CHAITHANYA KUMAR KOLA", din="11304630")
    other = SimpleNamespace(id=uuid.uuid4(), name="SIRAM SAI SNEHITH")
    db = CreateSession([[person], [other]])

    with pytest.raises(HTTPException) as conflict:
        update_person(person_id=person.id, payload=DirectorKmpUpdate(din="11304629"), db=db, context=make_context())

    assert conflict.value.status_code == 409
    assert person.din == "11304630"
    assert not db.committed
