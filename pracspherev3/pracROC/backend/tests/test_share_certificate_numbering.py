"""Share certificate numbering, distinctive ranges, lifecycle events and the printable Form SH-1 (PR-028).
Runs the real routers on SQLite; names are synthetic."""

import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import Header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user, get_db
from app.main import app
from app.models.base import Base
from app.models.entity import Entity
from app.models.share_certificate import ShareCertificate
from app.models.share_certificate_counter import ShareCertificateCounter
from app.models.share_certificate_history import ShareCertificateHistory
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User
from app.services.share_certificates.numbering import Series


@pytest.fixture
def world():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    ids = {}
    with sessions() as db:
        tenant = Tenant(name="Firm", slug="firm")
        db.add(tenant)
        db.flush()
        admin = User(email="admin@example.test", full_name="Admin", password_hash="x")
        member = User(email="member@example.test", full_name="Member", password_hash="x")
        db.add_all([admin, member])
        db.flush()
        db.add(TenantMembership(tenant_id=tenant.id, user_id=admin.id, role="admin", is_active=True))
        db.add(TenantMembership(tenant_id=tenant.id, user_id=member.id, role="member", is_active=True))
        entity = Entity(tenant_id=tenant.id, entity_code="F02", legal_name="Example Activewear Private Limited", entity_type="COMPANY",
                        cin="U14101TS2026PTC000001", incorporation_date=date(2026, 9, 15))
        db.add(entity)
        db.flush()
        ids.update(tenant=tenant.id, admin=admin.id, member=member.id, entity=entity.id)
        db.commit()

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    def override_user(x_test_user: str = Header()):
        with sessions() as db:
            return db.get(User, uuid.UUID(x_test_user))

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    http = TestClient(app, raise_server_exceptions=True)

    def call(method, path, who="admin", **kwargs):
        headers = {"X-Test-User": str(ids[who]), "X-Tenant-ID": str(ids["tenant"])}
        return http.request(method, "/api/v1" + path, headers=headers, **kwargs)

    world = SimpleNamespace(ids=ids, sessions=sessions, call=call)
    profile = ok(call("POST", "/share-capital", json={"entity_id": str(ids["entity"]), "authorised_capital": "1000000", "issued_capital": "100000", "subscribed_capital": "100000", "paid_up_capital": "100000"}), 201)
    klass = ok(call("POST", f"/share-capital/{profile['id']}/classes", json={"class_code": "EQ", "class_name": "Equity Shares", "security_type": "EQUITY", "face_value": "10", "authorised_shares": "100000", "issued_shares": "10000", "paid_up_shares": "10000"}), 201)
    ids.update(profile=profile["id"], klass=klass["id"])
    try:
        yield world
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def ok(response, code=200):
    assert response.status_code == code, response.text
    return response.json()


def certificate(world, **overrides):
    payload = {
        "entity_id": str(world.ids["entity"]),
        "capital_profile_id": world.ids["profile"],
        "share_class_id": world.ids["klass"],
        "holder_name": "Anita <Rao>",
        "folio_number": "F02/001",
        "number_of_shares": "5100",
        "distinctive_from": "1",
        "distinctive_to": "5100",
        "status": "PENDING_SIGNATURE",
    }
    payload.update(overrides)
    return world.call("POST", "/share-certificates", json=payload)


def events(world, certificate_id):
    with world.sessions() as db:
        rows = db.execute(select(ShareCertificateHistory).where(ShareCertificateHistory.certificate_id == uuid.UUID(certificate_id))).scalars().all()
        return sorted(rows, key=lambda row: row.created_at)


def test_series_parse_and_format():
    series = Series("SC/", "/26", 1)
    assert series.format(7) == "SC/7/26"
    assert series.parse("SC/007/26") == 7 and series.parse("12") == 12 and series.parse("X-1") is None


def test_numbers_are_allocated_in_sequence_and_cancelled_numbers_stay_used(world):
    preview = ok(world.call("GET", f"/share-certificates/next-number?entity_id={world.ids['entity']}"))
    assert preview["certificate_number"] == "1"
    first = ok(certificate(world), 201)
    assert first["certificate_number"] == "1" and first["certificate_serial"] == 1
    ok(world.call("POST", f"/share-certificates/{first['id']}/cancel", json={"reason": "Issued in error"}))
    second = ok(certificate(world), 201)  # range free again: the first is cancelled
    assert second["certificate_number"] == "2"
    with world.sessions() as db:
        db.delete(db.get(ShareCertificate, uuid.UUID(second["id"])))
        db.commit()
    third = ok(certificate(world), 201)
    assert third["certificate_number"] == "3"  # a deleted row does not free its number
    with world.sessions() as db:
        assert db.execute(select(ShareCertificateCounter)).scalar_one().last_number == 3


def test_manual_number_moves_the_series_on(world):
    ok(certificate(world, certificate_number="10"), 201)
    nxt = ok(certificate(world, distinctive_from="5101", distinctive_to="5200", number_of_shares="100"), 201)
    assert nxt["certificate_number"] == "11"
    duplicate = certificate(world, certificate_number="11", distinctive_from=None, distinctive_to=None)
    assert duplicate.status_code == 409


def test_distinctive_range_checks(world):
    assert certificate(world, distinctive_to="5000").status_code == 400  # 5,000 numbers for 5,100 shares
    assert certificate(world, distinctive_from="ABC").status_code == 400
    assert certificate(world, distinctive_from="100", distinctive_to="1").status_code == 400
    assert certificate(world, distinctive_to=None).status_code == 400
    assert certificate(world, number_of_shares="0", distinctive_from=None, distinctive_to=None).status_code == 400
    ok(certificate(world), 201)
    overlap = certificate(world, distinctive_from="5000", distinctive_to="5199", number_of_shares="200")
    assert overlap.status_code == 409 and "overlap" in overlap.json()["detail"]


def test_issue_cancel_duplicate_events_and_print(world):
    row = ok(certificate(world), 201)
    issued = ok(world.call("POST", f"/share-certificates/{row['id']}/issue", json={"issue_date": "2026-10-01"}))
    assert issued["status"] == "ISSUED" and issued["issue_date"] == "2026-10-01"
    assert world.call("POST", f"/share-certificates/{row['id']}/issue", json={}).status_code == 409

    result = ok(world.call("POST", f"/share-certificates/{row['id']}/duplicate", json={"reason": "Original lost; indemnity received", "issue_date": "2026-10-20"}), 201)
    original, duplicate = result["original"], result["duplicate"]
    assert original["status"] == "CANCELLED" and original["cancellation_date"] == "2026-10-20"
    assert duplicate["certificate_number"] == "2" and duplicate["certificate_type"] == "DUPLICATE"
    assert duplicate["replaces_certificate_id"] == row["id"]
    assert (duplicate["distinctive_from"], duplicate["distinctive_to"]) == ("1", "5100")
    assert [event.event_type for event in events(world, row["id"])] == ["CERTIFICATE_CREATED", "CERTIFICATE_ISSUED", "REPLACED_BY_DUPLICATE"]
    dup_events = events(world, duplicate["id"])
    assert [event.event_type for event in dup_events] == ["DUPLICATE_ISSUED"]
    assert dup_events[0].actor_user_id == world.ids["admin"]
    assert world.call("POST", f"/share-certificates/{row['id']}/duplicate", json={"reason": "again"}).status_code == 409

    printed = ok(world.call("GET", f"/share-certificates/{duplicate['id']}/certificate", who="member"))
    html = printed["html"]
    assert "Form No. SH-1" in html and "EXAMPLE ACTIVEWEAR PRIVATE LIMITED" in html
    assert "U14101TS2026PTC000001" in html
    assert "Anita &lt;Rao&gt;" in html and "<Rao>" not in html
    assert "issued in lieu of Certificate No. 1" in html
    assert "1 to 5,100" in html
    assert printed["review_status"] == "PENDING_PROFESSIONAL_REVIEW" and "@page" in printed["css"]
    log = ok(world.call("POST", f"/share-certificates/{duplicate['id']}/printed"), 201)
    assert log["event_type"] == "CERTIFICATE_PRINTED" and log["actor_user_id"] == str(world.ids["admin"])


def test_writes_need_permission_and_patch_rejects_empty_status(world):
    row = ok(certificate(world), 201)
    assert certificate(world, distinctive_from=None, distinctive_to=None).status_code == 201
    assert world.call("POST", f"/share-certificates/{row['id']}/cancel", who="member", json={"reason": "no access"}).status_code == 403
    assert world.call("PATCH", f"/share-certificates/{row['id']}", json={"status": None}).status_code == 422
    assert world.call("POST", f"/share-certificates/{row['id']}/cancel", json={"reason": "x"}).status_code == 422  # reason too short


def test_paid_up_per_share_is_printed_and_carried_to_a_duplicate(world):
    row = ok(certificate(world, paid_up_per_share="7.5"), 201)
    assert row["paid_up_per_share"] in ("7.5", "7.5000")
    html = ok(world.call("GET", f"/share-certificates/{row['id']}/certificate"))["html"]
    assert "AMOUNT PAID-UP PER SHARE RUPEES 7.5" in html

    ok(world.call("POST", f"/share-certificates/{row['id']}/issue", json={"issue_date": "2026-10-01"}))
    duplicate = ok(world.call("POST", f"/share-certificates/{row['id']}/duplicate", json={"reason": "Lost", "issue_date": "2026-10-20"}), 201)["duplicate"]
    assert duplicate["paid_up_per_share"] in ("7.5", "7.5000")


def test_unrecorded_paid_up_amount_prints_a_line_to_fill_in(world):
    row = ok(certificate(world), 201)
    html = ok(world.call("GET", f"/share-certificates/{row['id']}/certificate"))["html"]
    assert "AMOUNT PAID-UP PER SHARE RUPEES ____________" in html


def test_numbering_keeps_the_master_next_number_ahead(world):
    import json

    from app.models.company_master_record import CompanyMasterRecord
    from app.models.security_audit_event import SecurityAuditEvent

    with world.sessions() as db:
        record = CompanyMasterRecord(tenant_id=world.ids["tenant"], entity_id=world.ids["entity"], master_key="certificate_numbering",
                                     data_json=json.dumps({"certificate_prefix": "EQ-", "next_certificate_number": 1}), position=0)
        db.add(record)
        db.commit()
        record_id = record.id

    first = ok(certificate(world), 201)
    second = ok(certificate(world, distinctive_from="5101", distinctive_to="10200"), 201)
    assert (first["certificate_number"], second["certificate_number"]) == ("EQ-1", "EQ-2")
    with world.sessions() as db:
        data = json.loads(db.get(CompanyMasterRecord, record_id).data_json)
        assert data["next_certificate_number"] == 3 and data["certificate_prefix"] == "EQ-"
        audits = db.execute(select(SecurityAuditEvent).where(SecurityAuditEvent.target_reference_id == str(record_id))).scalars().all()
        assert len(audits) == 2 and all("certificate numbering" in event.action for event in audits)
